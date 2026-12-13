# Backend (FastAPI)

Runs on the EC2 workspace; the UI runs on a laptop and reaches it through the SSH tunnel.

```sh
# on EC2, from the repository root
~/.venvs/odc-hackathon/bin/python -m pip install -r backend/requirements.txt
~/.venvs/odc-hackathon/bin/python -m tests.fixtures.dev_mock      # dev tables in data/mock (until task S4 lands)
DATA_MODE=mock ~/.venvs/odc-hackathon/bin/python -m backend      # http://127.0.0.1:8000/api/health

# on the laptop
ssh -L 8000:localhost:8000 odc-hackathon
```

## Environment (`.env` at the repository root, never committed)

| Variable | Default | Meaning |
|---|---|---|
| `DATA_MODE` | `mock` | `real` reads `data/marts/`, `mock` reads `data/mock/` |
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
