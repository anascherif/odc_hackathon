# NetVision · Orange AI Hackathon 2026 (CX Pulse)

Team "we are back". This README reproduces the three submissions (T1 churn, T2 typology, T3 QoE score)
from the organisers' files. The web app (T4) has its own section at the end.

What we tried and what it showed, including the dead ends, is in [`docs/findings.md`](docs/findings.md).
The T3 formula, parameter by parameter, is in [`docs/qoe_formula.md`](docs/qoe_formula.md).

## Rules we follow

- Data stays on the workspace. The repository holds code, configuration and aggregate figures only.
- T1: for test customers, nothing dated after 30 September is used.
- T2: only information dated before the contact is used. No later contact, no label of the customer's own
  contacts, no BSS row of the contact's own month.
- T3: a formula with fixed thresholds and weights. No model is trained.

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

```bash
$PY -m models.features.site_month
$PY -m models.features.customer_month                  # one row per customer and month, that month and earlier only
$PY -m models.churn.train                              # writes $NV_DATA_DIR/submissions/t1_churn.csv
```

Method: one LightGBM model per product line on a customer-month panel; the label of a row is the churn flag
of the following month. Backtests are strictly forward in time (train to August, test September; train to
September, test October). Test customers are scored from their September row.

## 3. T2 · Typology of a contact

```bash
$PY -m models.features.site_day
$PY -m models.features.contact_context                 # what is known just before each contact
$PY -m models.typology.train --seeds 3                 # writes $NV_DATA_DIR/submissions/t2_typology.csv
```

Method: a LightGBM model over the contact's context, then a forward filter over the same customer's earlier
contacts (a transition table "previous code to code" by time gap, applied to the model's own predictions,
backwards only). Validation is by folds of customers. Class scores are rescaled on out-of-fold predictions
to maximise weighted F1.

## 4. T3 · QoE score

```bash
$PY -m models.qoe_formula.params                       # QoS / QoE parameters per customer
$PY -m models.qoe_formula.score                        # writes $NV_DATA_DIR/submissions/t3_qoe_score.csv
```

The formula is entirely in [`config/qoe_formula.yaml`](config/qoe_formula.yaml): eight parameters, each with
a "good" value, a "bad" value, a weight and the reason for it.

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
