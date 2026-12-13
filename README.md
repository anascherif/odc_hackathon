# NetVision — CX Pulse

Orange AI Hackathon 2026, team INSAT-we-are-back.

NetVision scores every customer's experience out of 100, from three parts: behaviour (0.4), network quality on the cells they really use (0.2) and measured experience per usage (0.4). It shows where experience is degraded, says whether the cause is probably the network, the device or the customer side, and sends each case to its owner. It also ranks what to fix first, by value at stake, and tests a network fix in a digital twin before anyone touches the network.

Every figure can be traced back to its table, its filters and its formula. Customers are shown by reference only (`C-000183`), never by phone number or hash.

## Screens

| Screen | What it answers |
|---|---|
| **Executive** | National scores, the year week by week with dated events and a 4-week forecast, QoE per usage and product line, who owns the problem, the action plan |
| **Zones** | The map of Tunisia, from governorate to delegation to site, with eight colourings: below 65, score, QoE, QoS, churn, contacts, silent sufferers, forecast and 5G coverage. Also the side panel, compare, and saved views |
| **Customers** | The scorecard: score and its parts, QoE per usage, triage verdict and evidence, churn reasons, segment, journey, contacts. Also ready-made target lists with a confirmed export |
| **Priorities** | Sites and customers ranked by the displayed rules, the digital twin, and the action workflow (to validate → in progress → done) |
| **Irritants** | Contacts by family, "was the customer right?", silent sufferers, repeat callers, unresolved complaints, bad starts and usage trajectories |
| **Trust** | Data quality, formulas and thresholds, network KPI rules, model cards with held-out scores, and the audit log |
| **Ask** (every screen) | An assistant that answers from tools on the data, moves the map and filters, and prepares exports or actions that a person approves |

## Run it

Backend: Python 3.12, FastAPI. Frontend: Next.js 15. PostgreSQL stores what users create (actions, saved views, export records).

```bash
# backend
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
docker compose up -d db                               # Postgres on localhost:5434
python scripts/make_mock.py                           # mock tables in the real schema
uvicorn backend.main:app --port 8000

# frontend
cd frontend && npm install && npm run dev             # http://localhost:3001
```

**Real data.** The analytics tables are built on the `odc-data` workspace. `scripts/fetch_marts.sh` copies what the app reads into `data/marts`, which Git ignores. Then start the API with `DATA_MODE=real`. Details, including how the assistant reaches its language model from a laptop, are in [`backend/README.md`](backend/README.md).

**Tests.** `python -m pytest -q tests`

## Where things are

| Folder | Content |
|---|---|
| `pipeline/`, `models/` | Data engine and model training: scores, triage, priority, churn, contact reason, segmentation, transfer model, forecast, trajectories. On the `ai` branch, merged into `main` |
| `backend/` | API over the tables (DuckDB on Parquet, read-only) and Postgres. Writes take two steps: a preview, then a confirm with a single-use token |
| `backend/agent/` | The assistant's tools, guard, language-model client and recorded demo answers |
| `simulation/` | Digital twin: the per-cell engine (fix → KPIs → network score → QoE through the transfer model → customers) |
| `frontend/` | The screens above |
| `config/` | Every threshold and weight. `config/ai/` holds the files the pipeline used on the full data |
| `docs/` | Plan, architecture, tasks, user workflows, data tables |

## Rules the product keeps

- **Not evaluated means never averaged.** A customer without measured QoE is never averaged in and never shown green.
- **The twin never shows churn avoided.** Network history did not improve churn prediction (Gate A failed), so the twin shows the value of the customers brought back above 65 instead.
- **Associated, not caused.** Gaps around events are described as associated with the event. Simulations are labelled as hypotheses, with ranges.
- **Nothing leaves without approval.** Every export and every action needs a preview and a confirmation, and each one is written to the audit log.
- **Complaint text stays out.** It is read only by the contact-reason model and is never shown or sent to a language model.

## Map boundaries

Every level of the 2024 census comes from
[Map Tunisia](https://github.com/Alaa-Taieb/map-tunisia) by Alaa Taieb.
Map data © OpenStreetMap contributors, ODbL 1.0. The map shows this credit.

- **Rebuild the files:** clone that repository, then run `python scripts/build_boundaries.py <its folder>`.
The levels:
- 7 economic regions
- 5 districts (2023)
- 24 governorates
- 279 delegations
- 2,083 imadas, one file per governorate, loaded when that governorate is opened

**How sites are placed:** at startup the backend puts each site in the imada drawn around it (`backend/services/geo_assign.py`).
The imada gives the site's delegation, governorate, region and district.
This also covers the 15 delegations created since 2014, which the 2014 codes in the marts lack.
