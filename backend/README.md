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

Without Postgres the read endpoints still work; actions, exports and views answer with an error.

## Rules the API keeps

- **Two steps for anything that changes state or leaves the app.** `…/preview` returns a single-use token valid for 10 minutes, and `…/confirm` redeems it. Actions, exports and saved views are written only on confirm.
- **Actions only move forward:** `to_validate → in_progress → done`, or `to_validate → rejected`. A move is applied only if nobody moved the action in between; otherwise it returns 409.
- **Customers appear as `customer_ref` only.** No msisdn appears in any response or export.
- **Not evaluated means never averaged.** Customers without QoE count in `customers` but not in any mean or share.
- **Digital twin answers are simulations.** Each one carries that label.

## Tests

```bash
python -m pytest -q tests
```

The read tests need only the mock Parquet tables, which are generated if missing. The write tests run when `TEST_DATABASE_URL` is reachable and skip otherwise.
