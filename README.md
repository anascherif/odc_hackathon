# NetVision · Orange AI Hackathon 2026 (CX Pulse)

Team "we are back". This README reproduces the three submissions (T1 churn, T2 typology, T3 QoE score)
from the organisers' files. The web app (T4) has its own section at the end.

What we tried and what it showed, including the dead ends, is in [`docs/findings.md`](docs/findings.md).
The T3 formula, parameter by parameter, is in [`docs/qoe_formula.md`](docs/qoe_formula.md).

## Rules we follow

- Data stays on the workspace. The repository holds code, configuration and aggregate figures only.
- Every task has a file that follows the original rules (T1: nothing after 30 September for test customers; T2: only
  information dated before the contact; T3: a formula with fixed thresholds and weights, no trained model).
- After the organisers' message of 14 December ("everything is allowed, the objective is to get the best score") we
  also built variants that use later-dated data and trained models. They are separate commands and separate files,
  and each says in its header what it uses.

## Setup

On an organisers' workspace (Ubuntu 24.04, Python environment `~/.venvs/odc-hackathon`):

```bash
sudo apt-get install -y libgomp1                       # needed by LightGBM
source ~/.venvs/odc-hackathon/bin/activate
pip install -r requirements.txt
export NV_DATA_DIR=/home/ubuntu/nv_data                # where local copies and outputs go (about 40 GB)
export PY=python
```

Sizing: 8 vCPU and 64 GB of memory were used. The whole chain below runs in about one hour.

## 1. Copy and extract the organisers' files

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

## 2. T1 · Churn in October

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

## 3. T2 · Typology of a contact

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

## 4. T3 · QoE score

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

## 5. Checks

```bash
$PY -m models.common.audit                             # can a model tell train rows from test rows? (should be near 0.5)
```

Every trainer writes a model card under `$NV_DATA_DIR/models/cards/` with its validation figures, and every
submission file is checked against the organisers' sample (same ids, no missing value) before it is written.

## T4 · Web app and agent

The score engine, the agent tools and the digital twin are in `pipeline/`, `backend/agent/` and `simulation/`.
See [`docs/architecture.md`](docs/architecture.md) and [`docs/user_workflow.md`](docs/user_workflow.md).
Start instructions for the app are added with the final merge.

## Repository map

| Folder | Content |
|---|---|
| `config/` | Thresholds, the T3 formula, fix catalogue, table schemas |
| `pipeline/` | Extraction, joins, scores, insights, aggregates |
| `models/` | Feature tables and the task models (`churn/`, `typology/`, `qoe_formula/`) |
| `backend/agent/` | Agent tools and loop (Amazon Bedrock) |
| `simulation/` | Digital twin of a network fix |
| `docs/` | Plan, architecture, findings log, T3 method note |
| `reference/` | Reference code, read-only |
