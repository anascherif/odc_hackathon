# Backend (FastAPI)

Runs on the EC2 workspace; the UI runs on a laptop and reaches it through the SSH tunnel.

```sh
# on EC2, from the repository root
~/.venvs/odc-hackathon/bin/python -m pip install -r backend/requirements.txt
~/.venvs/odc-hackathon/bin/python -m pipeline.run_all            # builds data/marts from the raw extracts
DATA_MODE=real ~/.venvs/odc-hackathon/bin/python -m backend      # http://127.0.0.1:8000/api/health

# optional: a small data/mock (one governorate of the real marts) for DATA_MODE=mock
~/.venvs/odc-hackathon/bin/python -m tests.fixtures.sample_marts TN61

# on the laptop
ssh -L 8000:localhost:8000 odc-hackathon
```

## Endpoints (all under `/api`)

Common filters on list and map endpoints: `period_type`, `period`, `product`, `offer`, `segment`, `usage`, `gov`.

| Group | Endpoints | Service |
|---|---|---|
| Meta, health | `GET /meta`, `GET /health` | `services/meta.py` |
| Map (B2) | `GET /zones?level=&parent=&layer=`, `GET /zones/{level}/{id}` (side panel), `GET /zones/{level}/{id}/history`, `GET /sites/{code}`, `GET /sites/{code}/customers` | `services/zones.py` |
| Customers (B3) | `GET /customers?sort=&state=&verdict=&below_65=&silent=&site=&deleg=`, `GET /customers/{ref}` | `services/customers.py` |
| Dashboard (B4) | `GET /dashboard`, `GET /timeline`, `GET /quadrant`, `GET /insights/{silent-sufferers,customer-was-right,bad-starts,complaints}`, `GET /compare?a=level:id&b=level:id` | `services/dashboard.py` |
| Priorities (B5) | `GET /priorities/sites?sort=p|p_tnd`, `GET /priorities/customers`, `GET /fixes` | `services/priorities.py` |
| Write, two-step (B7) | `POST /actions/preview` → `POST /actions/confirm`, `GET /actions`, `PATCH /actions/{id}`; `POST /exports/preview` → `POST /exports/confirm` (CSV); `POST /views/preview` → `POST /views/confirm`, `GET /views`; `GET /audit` | `store.py`, `routers/actions.py` |
| Trust (B8, B11) | `GET /quality`, `GET /formulas`, `GET /models`, `GET /proof?metric=&level=&zone_id=`, `GET /drift` | `services/trust.py` |

Customer-facing responses carry the pseudonymous `customer_ref` only, never an msisdn; complaint text is never read.
The customer layers are aggregated live from `customer_scores` (about 110k rows), so every filter combination is exact.

## Environment (`.env` at the repository root, never committed)

| Variable | Default | Meaning |
|---|---|---|
| `DATA_MODE` | `mock` (set `real` in `.env`) | `real` reads `data/marts/`, `mock` reads `data/mock/` |
| `DATA_ROOT` | `<repo>/data` | Folder holding `marts/`, `mock/`, `audit/` |
| `DATABASE_URL` | — | PostgreSQL for actions, saved views, exports (`postgresql://netvision:…@localhost:5432/netvision`) |
| `TEST_DATABASE_URL` | — | Separate database used by `pytest` |
| `DUCKDB_MEMORY_LIMIT` | `256MB` | Cap for the read-only DuckDB connection |
| `DUCKDB_THREADS` | `1` | |
| `LLM_PROVIDER` | — | Read by the agent (AI track) |
| `API_HOST`, `API_PORT` | `127.0.0.1`, `8000` | Bind address; keep it on localhost |

## Postgres on the workspace (one-time, done on 2026-12-13)

PostgreSQL 16 from apt, `listen_addresses = 'localhost'`, small memory settings in
`/etc/postgresql/16/main/conf.d/netvision.conf`. Role `netvision`, databases `netvision` and `netvision_test`.

## Tests

```sh
~/.venvs/odc-hackathon/bin/python -m pytest -q
```
