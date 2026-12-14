# NetVision API

FastAPI over two stores:

- **Parquet, read with DuckDB.** The analytics tables (`data/mock` or `data/marts`), never modified by the API.
- **PostgreSQL.** What users create: actions, export records, saved views. Every confirmed change also appends one line to `data/audit/audit.jsonl`.

## Run

```bash 
python -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt
docker compose up -d db            # Postgres 16 on localhost:5434, or point DATABASE_URL at your own
python scripts/make_mock.py        # mock tables with the real schema, if data/marts is not built
uvicorn backend.main:app --port 8000
```

Settings come from the environment or `.env` (never committed):

| Variable | Default | Meaning |
|---|---|---|
| `DATA_MODE` | `mock` | `mock` reads `data/mock`, `real` reads `data/marts` |
| `DATABASE_URL` | `postgresql://netvision:netvision@localhost:5434/netvision` | Postgres for actions, exports, views |
| `TEST_DATABASE_URL` | unset | Postgres for the tests (they use their own `nv_test` schema) |
| `NV_BEDROCK_RELAY` | unset | URL of `scripts/agent_relay.py` (through an SSH tunnel) when this machine may not call Bedrock |
| `NV_LLM` | `bedrock` | Agent model provider: `bedrock` or `gemini` (needs `GEMINI_API_KEY`) |

Without Postgres the read endpoints still work; actions, exports and views answer with an error.

## Real data

The real tables are built by the `ai` branch on the `odc-data` workspace (schemas: `docs/data_tables.md` on `main`).
`scripts/fetch_marts.sh` copies what the app reads into `data/marts` and the model cards and M7 transfer models into
`data/models` (all git-ignored); two small per-site and per-cell KPI tables are built on the workspace first (see the
notes at the end of the script). Then start with `DATA_MODE=real`.

In real mode `backend/deps.py` builds the views the API reads (`customer_scores`, `dim_site`, `complaints`,
`kpi_site`, `timeline_national`) from the real tables, so every endpoint keeps the same shape as on mock data.
Priorities, the quadrant and silent sufferers read the real D14/D15 tables; the digital twin runs the per-cell
engine of the `ai` branch (`simulation/twin_cells.py`, with the M7 transfer models). Gate A failed, so the twin
never shows churn avoided.

## Agent

`POST /api/agent/chat` runs the agent of the `ai` branch (`backend/agent/`). Laptops cannot call Bedrock; EC2
workspaces can. To answer live from a laptop:

```bash
# on a workspace (once): python scripts/agent_relay.py      # listens on 127.0.0.1:8765 only
# on the laptop, keep it open; EC2 Instance Connect closes sessions after a while, so reconnect in a loop:
while true; do ssh -N -o ServerAliveInterval=30 -L 8765:127.0.0.1:8765 odc-hackathon-big; sleep 3; done
NV_BEDROCK_RELAY=http://127.0.0.1:8765 DATA_MODE=real uvicorn backend.main:app --port 8000
```

Without a model the agent replays its recorded demo answers, tagged `recorded`, and says it cannot answer others.

## Rules the API keeps

- **Two steps for anything that changes state or leaves the app.** `…/preview` returns a single-use token valid for 10 minutes, and `…/confirm` redeems it. Actions, exports and saved views are written only on confirm.
- **Actions only move forward:** `to_validate → in_progress → done`, or `to_validate → rejected`. A move is applied only if nobody moved the action in between; otherwise it returns 409.
- **Customers appear as `customer_ref`, plus the lot's pseudonymous token.** The organisers' T4 brief asks to show the `MSI_…` token and to open a customer from it, so `/customers/{ref}` returns it as `token`. Lists and exports carry `customer_ref` only.
- **Not evaluated means never averaged.** Customers without QoE count in `customers` but not in any mean or share.
- **Digital twin answers are simulations.** Each one carries that label.
- **The agent never acts alone.** Its exports and actions come back as `pending_action`; the screen opens the same preview → confirm as a click.

## Tests

```bash
python -m pytest -q tests
```

The read tests need only the mock Parquet tables, which are generated if missing. The write tests run when `TEST_DATABASE_URL` is reachable and skip otherwise.

## Input limits (security review, Dec 2026)

Found with the attack classes of Cloudflare's security-audit skill; each one has a test in `tests/test_security.py`.

| Input | Limit | Before |
|---|---|---|
| `limit`, `offset` on lists | `customers` 1–500 and ≥ 0, `priorities/sites` 1–500, `audit` 1–1000 | negative values gave a 500, or the whole audit log |
| `q` | 80 characters | unbounded |
| Export filters | typed (`FiltersIn`), unknown keys ignored | a list or `"abc"` gave a 500 |
| Export name | `[\w .-]{1,80}` | went raw into `Content-Disposition`; a line break dropped the download after the audit line was written |
| Export size | 50 000 rows, the preview says when it is capped | the whole base |
| Actions | `kind` customer, site or zone; target 64, title 200; `detail` 4 KB; known statuses only | any string, any size |
| Saved views | name 80, state 16 KB | any size |
| Pending previews | 1000, oldest dropped | grew without end |
| Twin cost | 0 to 1e9 | negative or infinite |
| Writes | must send `Content-Type: application/json` (else 415) | a cross-site `fetch` with a Blob body and no type was read as JSON |
| `/customers/{ref}` | `customer_ref` or the lot's `MSI_…` token (T4) | any other msisdn form |

Every response carries `X-Content-Type-Options: nosniff` and `Cache-Control: no-store`; the Next app adds `X-Frame-Options: DENY`, a referrer policy and a permissions policy.

**Not done, by choice:** the API has no login. It listens on 127.0.0.1 and is reached through the Next proxy, so anyone who can open the Next app can create actions and export target lists. Put it behind the team's SSO or a VPN before it leaves the demo machine.
