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

## Models: T1 churn, T2 contact typology, T3 QoE

The tables the app reads in real mode (`DATA_MODE=real`) come out of `pipeline/`; the task files come out of `models/`. Reproduction, by Mindctrll (origin/ai):

### Setup

On an organisers' workspace (Ubuntu 24.04, Python environment `~/.venvs/odc-hackathon`):

```bash
sudo apt-get install -y libgomp1                       # needed by LightGBM
source ~/.venvs/odc-hackathon/bin/activate
pip install -r requirements.txt
export NV_DATA_DIR=/home/ubuntu/nv_data                # where local copies and outputs go (about 40 GB)
export PY=python
```

Sizing: 8 vCPU and 64 GB of memory were used. The whole chain below runs in about one hour.

### 1. Copy and extract the organisers' files

Reads `s3://odc-hackathon-tn-2026-assets/Data/lot_teams/` and `Data/competition/` once, then works on local
Parquet extracts.

```bash
$PY -m pipeline.extract.fetch_raw all                  # about 22 GB
$PY -m pipeline.extract.small_tables                   # BSS, complaints, incidents, inventory, task files
$PY -m pipeline.extract.voice
$PY -m pipeline.extract.kpi daily
$PY -m pipeline.extract.kpi hourly --workers 4
$PY -m pipeline.extract.userplane mobile --workers 4
$PY -m pipeline.extract.userplane maxbox --workers 7
```

### 2. T1 · Churn in October

Two kinds of file exist. The first follows the original fair-play rule (data up to 30 September for test customers).
The second also uses SmartCare data sessions of late November and December, after the organisers' message of
14 December that every source may be used.

```bash
$PY -m models.features.site_month
$PY -m models.features.customer_month                  # one row per customer and month, that month and earlier only
# data up to September only
$PY -m models.churn.train                              # panel model, one per product line -> t1_churn_panel.csv
$PY -m models.churn.direct                             # direct October model, blended with the panel -> t1_churn.csv
# with the later data sessions
$PY -m models.churn.later_data                         # one model -> t1_churn_later_data.csv
$PY -m models.churn.later_ensemble                     # seven variants blended on validation -> t1_churn_later_ensemble.csv
```

Method: a customer-month panel (label = churn flag of the following month), every BSS measure with lags and
trends, recency and stability of the customer's history, churn history of the point of sale. Backtests strictly
forward in time. The later-data models add how the line or box shows up in the session files (seen or not, on which
days, hours that deliver nothing, near-empty sessions), validated by folds of train customers.

| File | Validation (average precision) | Public |
|---|---|---|
| `t1_churn.csv` (to September) | 0.518 | 0.5557 |
| `t1_churn_later_ensemble.csv` | 0.615 | 0.6430 |
| `t1_blend_50_50.csv` (chosen as final) | not measured | 0.6542 |

The final file is the rank average, half and half, of `t1_churn_later_ensemble.csv` and of the second team model
(`t1_v13_unified_1seed.csv`, built on the teammates' branch, public 0.6496). The two rankings agree at 0.94.

### 3. T2 · Typology of a contact

```bash
$PY -m models.features.site_day
$PY -m models.features.contact_context                 # what is known about each contact
$PY -m models.typology.train --seeds 3                 # only information dated before the contact -> t2_typology.csv
$PY -m models.typology.train --max2 --seeds 3          # every source, including after the contact -> t2_typology_max2.csv
# final file
$PY -m models.typology.customer_qoe                    # the customer's own measured connection (SmartCare sessions and calls)
$PY -m models.typology.sequence                        # place in the customer's sequence of contacts, site mentions on the other contacts
$PY -m models.typology.train --max2 --cqoe --seq --seeds 3
$PY -m models.typology.train --max --extra-trees --seeds 3      # second model type, offered to the file builder
$PY -m models.typology.blend --a _max2_cq_sq --b _max_xt --name t2_typology_all_final   # -> t2_typology_all_final.csv
$PY -m models.common.audit                             # train-versus-test audit, to run before trusting any new input
```

Method: a LightGBM model over the contact's context (timing, the customer's other contacts, BSS months around the
contact, incidents and network days on the home site), then a filter over the same customer's contacts that carries
the model's own predictions through a transition table "previous code to code" by time gap. Never a label of the
customer's own contacts. Validation by folds of customers; class scores rescaled on out-of-fold predictions to
maximise weighted F1.

| File | Validation (weighted F1, rescaling tuned on other folds) | Public |
|---|---|---|
| `t2_typology.csv` (before the contact only) | 0.374 | 0.3724 |
| `t2_typology_max2.csv` | 0.414 | 0.4204 |
| `t2_typology_all_final.csv` (chosen as final) | 0.428 | 0.4348 |

The final model adds three groups of inputs to the previous one, none built from a label: the customer's own
connection as SmartCare measures it (speed, response time, technology, hours that deliver nothing, device), the place
of the contact in the customer's sequence of contacts (time to the next and previous contact, contacts around it),
and site mentions on the customer's other contacts. The last two came out of an independent review of the pipeline.
Train-versus-test audit of each group: 0.508, 0.487, 0.500.

Two inputs looked good in validation and were wrong; both are documented in `docs/findings.md` and switched off:
counts of the customer's own typed contacts, and a whole-year site window of other customers' codes.

### 4. T3 · QoE score

```bash
$PY -m models.qoe_formula.params                       # parameters per customer (SmartCare, home-site network, October BSS state)
$PY -m models.churn.predict                            # T1 panel model on the October row: risk of churning in November
$PY -m models.qoe_formula.signature                    # SmartCare signature of the inactive state, learnt on known October states
$PY -m models.qoe_formula.joint                        # one model on both sources, trained on a labelled rehearsal one month earlier
$PY -m models.qoe_formula.score --name t3_final        # config/qoe_formula.yaml -> identical to t3_avg50.csv, the file chosen as final
```

Four levels, each containing the one before, so the jury can take the one that fits the brief:

| Level | Configuration | What it contains | Public linear |
|---|---|---|---|
| SmartCare formula, fixed weights, no model | `qoe_formula_f5.yaml` | completion, timing of use | 0.3038 |
| + BSS terms, still fixed weights, no model | `qoe_formula_h12.yaml` | October state of the customer, weights from a labelled rehearsal | 0.6327 |
| + two trained models | `qoe_formula_h30.yaml` | T1 churn model on October, SmartCare signature of the inactive state | 0.6875 |
| Final: averaged with the joint model | `qoe_formula.yaml` | half the level above, half one model trained on BSS and SmartCare together | 0.6962 |

[`docs/qoe_formula.md`](docs/qoe_formula.md) describes every term, the checks and the limits; `docs/findings.md` has
every step, including the ones that failed. `qoe_formula_v2.yaml` is the first formula (public 0.1458).

### 5. Checks

```bash
$PY -m models.common.audit                             # can a model tell train rows from test rows? (should be near 0.5)
```

Every trainer writes a model card under `$NV_DATA_DIR/models/cards/` with its validation figures, and every
submission file is checked against the organisers' sample (same ids, no missing value) before it is written.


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
