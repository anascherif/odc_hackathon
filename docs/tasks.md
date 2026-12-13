# Tasks

The work, split into six areas. Each task lists what it reads, the context to open before starting, the files it creates, what it depends on and how to tell it is done.

| Area | Prefix | Folder it owns | Track |
|---|---|---|---|
| 1. Setup and shared contracts | S | repository root, `config/`, `scripts/`, `pipeline/common/` | AI and data |
| 2. Data engine | D | `pipeline/` | AI and data |
| 3. Models and AI training | M | `models/` | AI and data |
| 4. Backend and twin | B1 to B8, B11 | `backend/`, `simulation/` | App |
| 4b. Agent | B9, B10 | `backend/agent/` | AI and data |
| 5. Frontend | F | `frontend/` | App |
| 6. Delivery | X | `notebooks/`, `README.md` | X1 to X3: AI and data. X4, X5: App |

## Who does what

Three people, two tracks.

| Track | Who | Branch | Tasks |
|---|---|---|---|
| AI and data | Ali, working with Claude | `ai` | S1 to S4, D1 to D18, M1 to M11, B9, B10, X1 to X3 |
| App | Anas | `anas` | B1 to B8, B11, F1 to F12, X4, X5 |
| App | Yassine | `yassine` | The same tasks as Anas, built independently |

- **The AI and data track produces what the app reads:** the tables, the model scores, the mock tables and the shared contracts. It also owns the agent's core (loop, LLM providers, guard, recorded answers), because that is AI work; the agent's tools call functions that the app track writes in `backend/services/`.
- **The two app branches build the same backend and frontend tasks separately,** then one version of each task is kept at the merge. This is deliberate: two attempts, the better one wins.
- **Hub uploads** are done by a person; the AI and data track produces the files.

## Branches and merge

1. **`main` holds what everyone shares:** `docs/`, `config/`, `pipeline/common/` (paths and table schemas), the API response shapes of `architecture.md`, `reference/`, and merged work.
2. **Each person commits only to their own branch** (`ai`, `anas`, `yassine`). Commit messages start with the task ID.
3. **Contracts change only on `main`.** A change to a table schema, an API response shape, an agent tool signature or a config file is made on `main` with a short note to the team, then each branch merges `main`. Nobody changes a contract inside their own branch.
4. **Both app branches build against the same API** (`architecture.md`, sections 5 and 6) and the same mock tables. This is what makes it possible to keep one person's backend and the other's frontend.
5. **Merge `main` into your branch often,** at least each time the `ai` branch lands new tables or contracts.
6. **`ai` merges into `main` early and in small steps,** because the app branches depend on it: contracts and mock tables first, then each real table as it passes its check.
7. **At each merge of the app branches, decide task by task.** For every B and F task, check both versions against the task's "Done when" and keep one. Take whole files from the chosen branch; do not blend two versions of the same file line by line. Choosing per task, in the open, prevents one person's work from silently overwriting the other's.
8. **Record each choice** in the table at the end of this file.
9. **Three merge points:** after the app shell runs on mock data (B1, F1); after real tables are available; before the rehearsal (X4). After the last one, everybody works on `main`.

## How to read a task

- **Runs on** — EC2 (needs data), GPU (the GPU workspace) or laptop (code only).
- **Reads** — raw files or tables. `LOT/` means `s3://odc-hackathon-tn-2026-assets/Data/lot_teams/`; `COMP/` means `…/Data/competition/`. Table names are those of `architecture.md`, section 3.
- **Context** — what to open first. `plan` is `docs/plan.md`. Paths under `reference/` are read-only reference code to port from: `reference/cockpit/` (React cockpit, rule engine, simulator), `reference/single_page/` (drift monitor, timeline logic) and `reference/forecast/` (a forecast script). When several file names follow one path, they are in the same folder. The map boundary files are already in `frontend/public/geo/`.
- **Creates** — files in this repository, and tables under `data/`.
- **Done when** — the check that closes the task.

## Working rules

1. Read `plan.md` (memo, Parts C, F and G) before any task.
2. Data never leaves EC2 and never enters Git. Column statistics in `~/DATA_CATALOG.md` on EC2 come from samples; re-check on full files.
3. Every S3 call passes `ExpectedBucketOwner="630013976956"`.
4. Read raw files once (tasks D1 to D4). Everything else reads `data/slim/` or `data/marts/`.
5. Thresholds and weights come from `config/thresholds.yaml`, never from code.
6. One branch per person (see "Branches and merge"). Commit messages start with the task ID.
7. Frontend and backend work starts on mock tables (S4) and switches to real tables when they exist. The schemas are the same.
8. On the shared workspace, work in your own folder; do not touch other members' folders.
9. Long jobs run under `tmux` on EC2.

## Order

```text
S1 ─ S2 ─ S3 ─ S4 ───────────────────────────────┐ (frontend and backend can start here)
      │                                           │
      D1 ─ D2 ─ D3 ─ D4                           │
       │    └────┬────┘                           │
       D5 ─ D6 ─ D7                               │
             │    ├─ D8 (QoE) ──┐                 │
             │    ├─ D9 (QoS) ──┼─ D12 ─ D13 ─ D14 ─ D15 ─ D16
             │    └─ D10 ───────┘     │
             │         D11 ───────────┘
             M1 ─ M2, M5, M6, M10          M7 (needs D8, D9)     M9 (needs D9)
             M3 ─ M4                       M11 (needs D10)
B1 ─ B2 … B8, B9 ─ B10            F1 ─ F2 … F12
X1 … X5
```

---

# 1. Setup and shared contracts

### S1 · Workspace and repository bootstrap
- **Goal:** a workspace that can hold the pipeline, and a repository anyone can clone and run.
- **Runs on:** EC2, laptop.
- **Context:** plan Part G; `tech_stack.md`; the organisers' student guide (sections 2, 3, 6).
- **Creates:** `.gitignore`, `.env.example`, `requirements.txt`, `scripts/bootstrap_ec2.sh`, `scripts/dev.sh`, `scripts/tunnel.sh`, empty folders of `folder_structure.md`.
- **Depends on:** the team's decision to launch a larger workspace.
- **Done when:** on the workspace, `git clone` works, `scripts/bootstrap_ec2.sh` installs `lightgbm` and `pyyaml` into `~/.venvs/odc-hackathon`, and `data/` exists and is ignored by Git.

### S2 · Threshold, weight and fix tables
- **Goal:** every number of Part F in one file.
- **Runs on:** laptop.
- **Context:** plan Part F (all), Part A idea 7; `reference/cockpit/backend/core_rules.py` (recovery rates, congestion thresholds).
- **Creates:** `config/thresholds.yaml` (each entry with `value`, `unit`, `source`: brief / team proposal / organisers), `config/fix_catalog.yaml` (five fixes, recovery rate, default cost marked as assumption), `config/events_calendar.csv`, `pipeline/common/config.py`.
- **Depends on:** S1.
- **Done when:** a test loads the files and every threshold named in Part F is present.

### S3 · Paths and table schemas
- **Goal:** one place that names every table and its columns, so parallel work does not drift.
- **Runs on:** laptop.
- **Context:** `architecture.md` section 3; `folder_structure.md` rules.
- **Creates:** `pipeline/common/paths.py`, `pipeline/common/schemas.py` (column names and types per table), `pipeline/common/db.py` (DuckDB connection with `memory_limit`, temp folder, thread count from the environment), `pipeline/common/s3io.py`.
- **Depends on:** S1.
- **Done when:** `schemas.py` covers every table of `architecture.md`, and `s3io.py` streams one small file from S3 on EC2.

### S4 · Mock tables in the real schema
- **Goal:** let backend and frontend start before real tables exist, and keep a labelled safety net for the demo.
- **Runs on:** laptop or EC2.
- **Context:** S3 schemas; `reference/cockpit/scripts/generate_mock_runtime_data.py`, `reference/cockpit/pages/api/_lib/dataMode.js`; `frontend/public/geo/admin_registry.json`.
- **Creates:** `scripts/make_mock.py`, `data/mock/*.parquet` (a few thousand customers over all 24 governorates).
- **Depends on:** S3.
- **Done when:** every table of S3 exists under `data/mock/` and passes its schema check.

---

# 2. Data engine

### D1 · Extract the small tables
- **Goal:** BSS, complaints, incidents, inventory, dictionaries and task files as Parquet.
- **Runs on:** EC2.
- **Reads:** `LOT/bss/*.csv`, `LOT/reclamations/*.csv`, `LOT/incidents/*.csv`, `LOT/inventaire/*.csv`, `LOT/kpi_radio_hourly/kpi_hourly_dictionnaire.csv`, `LOT/smartcare/smartcare_voix_dictionnaire.csv`, `COMP/t1_churn/*`, `COMP/t3_complaints/*`, `COMP/t4_contact_reason/*`, `COMP/t5_segmentation/*`.
- **Context:** plan Part C (files, false friends); `~/DATA_CATALOG.md` on EC2.
- **Creates:** `pipeline/extract/small_tables.py`; `data/slim/bss_month`, `complaints_meta` (no text), `complaints_text` (`contact_id`, `motif`, `description` only), `incidents`, `incidents_sites`, `inv_sites`, `inv_cells`, `dict_*`, `task_*`.
- **Depends on:** S3.
- **Done when:** row counts match the catalog's exact counts (complaints 17,224 and 100,834; incidents 15,951 and 27,439; sites 2,634; cells 59,129) and BSS covers 202601 to 202611.

### D2 · Slim extract of the user plane
- **Goal:** read the 23 user-plane files once and keep only what the scores need.
- **Runs on:** EC2, under `tmux`. The longest job; start it first.
- **Reads:** `LOT/smartcare_userplane/mobile/up_mobile_*.csv.gz` (16 files), `LOT/smartcare_userplane/maxbox/up_maxbox_*.csv.gz` (7 files).
- **Context:** plan Part G (limits, read once), Part F1 (columns used), Part C point 6.
- **Creates:** `pipeline/extract/userplane.py`; `data/slim/up/product=…/day=…/*.parquet` with `start_time`, `end_time`, `msisdn`, `device_brand`, `device_model`, `device_os`, `service_type`, `protocol_category`, `app_name`, `rat`, `cell`, `dl_traffic_kb`, `ul_traffic_kb`, `dl_thr_kbps`, `dl_packet_loss_pct`, `dl_delay_ms`, `dl_rtt_us`, `dl_tcp_retrans_pct`, `dl_jitter_ms`, and the streaming columns (`streaming_success`, `initial_buffer_delay_ms`, `stall_count`, `stall_duration_ms`).
- **Depends on:** S3.
- **Done when:** the job is timed on the smallest file first (`up_mobile_2026-12-04`), then all 23 files are written; row counts per file are logged; a note says whether any streaming column or any `service_type` other than `Browsing` is non-empty.

### D3 · Slim extract of the voice records
- **Goal:** voice calls as Parquet.
- **Runs on:** EC2.
- **Reads:** `LOT/smartcare/smartcare_voix_cdr.csv` (1.4 GB).
- **Context:** plan Part F1 (voice); the voice dictionary from D1.
- **Creates:** `pipeline/extract/voice.py`; `data/slim/voice/day=…` with `direction`, `msisdn`, `start_time`, `service_type`, `connection_status`, `cdr_status`, `initial_cell`, `last_cell`, `initial_access_type`, `last_access_type`, `release_cause_id`, `alerting_time_ms`, `answer_time_ms`, `end_time_ms`, `wireless_drop_time_ms`, `device_brand`, `device_model`.
- **Depends on:** S3.
- **Done when:** the date range is confirmed (first and last rows read 12 November to 9 December) and counts per `connection_status` are logged.

### D4 · Extract the network KPIs
- **Goal:** daily KPIs for four technologies and hourly KPIs reduced to what QoS and causes need.
- **Runs on:** EC2.
- **Reads:** `LOT/kpi_radio/kpi_radio_{2g,3g,4g,5g}_daily.csv`, `LOT/kpi_radio_hourly/kpi_{4g,5g}_hourly_2026-{08..11}.csv.gz`.
- **Context:** plan Part F2 (KPIs used per family), Part C (trap: `site`, `nodeb`, `enodeb`, `gnodeb` are node names, not site codes); the hourly dictionary.
- **Creates:** `pipeline/extract/kpi_daily.py`, `pipeline/extract/kpi_hourly.py`; `data/slim/kpi_daily/techno=…`, `data/slim/kpi_hour_agg` (cell × day: hours by `rca_id` severity and family, busy-hour load, `site_down_flag` hours).
- **Depends on:** S3.
- **Done when:** the list of distinct dates per technology is logged with any missing day (the first and last rows read 14 February to 10 December; 5G from 1 March).

### D5 · Dimensions and geography
- **Goal:** `dim_site`, `dim_cell`, `dim_customer`, with every site attached to a delegation and a governorate.
- **Runs on:** EC2.
- **Reads:** `inv_sites`, `inv_cells`, `bss_month`.
- **Context:** plan Part C (join keys; no delegation column; rounded coordinates); `frontend/public/geo/admin_registry.json` (24 governorates, 264 delegations with `gov_id`, `deleg_id`, names); `reference/cockpit/scripts/prepare_admin_boundaries.py`, `reference/cockpit/scripts/build_admin_cell_index.py`, `reference/cockpit/src/admin/adminNaming.js` (name normalisation).
- **Creates:** `pipeline/joins/dims.py`, `pipeline/joins/geo.py`; `dim_site`, `dim_cell`, `dim_customer` (with `customer_ref`). The boundary files are already in `frontend/public/geo/`.
- **Depends on:** D1.
- **Done when:** the share of sites matched to a delegation by `ville` name, by spatial fallback, and unmatched is reported; unmatched sites are kept and marked.

### D6 · Join proof and quality report
- **Goal:** prove every key of Part C and publish the rates.
- **Runs on:** EC2.
- **Reads:** all slim tables and dimensions.
- **Context:** plan Part C ("Still to prove on the full files"); `reference/cockpit/pages/api/import-dry-run.js` (`buildSchemaDiff`); `reference/cockpit/src/admin/adminAggregation.js` (`computeDataQuality`).
- **Creates:** `pipeline/joins/quality_report.py`; `quality_report` (per dataset: rows, missing per key column, duplicates; per join: match rate in both directions, unmatched count, cardinality).
- **Depends on:** D1 to D5.
- **Done when:** every join in the Part C table has a row, and unmatched rows are counted, not dropped.

### D7 · Cells each customer really used
- **Goal:** the link from customer to real experience.
- **Runs on:** EC2.
- **Reads:** `data/slim/up`, `data/slim/voice`, `dim_cell`, `dim_customer`.
- **Context:** plan Part C (customer → cells actually used), Part F2 step 5.
- **Creates:** `pipeline/joins/customer_cells.py`; `customer_cells` (usage share per cell and per site), plus the rate at which the most-used site differs from the BSS home site.
- **Depends on:** D2, D3, D5.
- **Done when:** shares sum to 1 per customer and the home-site disagreement rate is in `quality_report`.

### D8 · QoE counts and scores
- **Goal:** Part F1, per customer, per day, per usage, per dimension.
- **Runs on:** EC2.
- **Reads:** `data/slim/up`, `data/slim/voice`, `dim_customer`, `config/thresholds.yaml`.
- **Context:** plan Part F0 and F1 in full, Part C point 6.
- **Creates:** `pipeline/scores/qoe.py`; `qoe_counts_daily`, `qoe_refs` (the frozen references), `tests/test_formulas.py` (QoE cases).
- **Depends on:** D2, D3, D5, S2.
- **Done when:** hand-made cases pass; the national distribution of each dimension's good / degraded / bad shares is logged; customers under the minimum evidence are "not evaluated".

### D9 · QoS per cell, site and customer
- **Goal:** Part F2.
- **Runs on:** EC2.
- **Reads:** `data/slim/kpi_daily`, `data/slim/kpi_hour_agg`, `incidents_sites`, `dim_cell`, `customer_cells`.
- **Context:** plan Part F2 in full, Part C point 4; `reference/cockpit/backend/core_rules.py`; `reference/cockpit/src/admin/adminAggregation.js` (`classifyRanIssue`, `computeRecurrenceMetrics`); `reference/cockpit/pages/api/peak-hours.js` (busy-hour logic).
- **Creates:** `pipeline/scores/qos.py`; `kpi_cell_day`, `qos_site_day`, `qos_site_week`, customer QoS column for D12.
- **Depends on:** D4, D5, D7, S2.
- **Done when:** the share of site-days below 65 is logged per month and is neither near 0 nor near 100 %; every site has a probable cause or "none".

### D10 · Behaviour score and value
- **Goal:** Part F3, per customer and month.
- **Runs on:** EC2.
- **Reads:** `bss_month`, `complaints`, `dim_customer`.
- **Context:** plan Part F3 in full, Part C points 9 to 11.
- **Creates:** `pipeline/scores/behaviour.py`; `behaviour_month` (component notes, score, break month), value columns on `dim_customer`.
- **Depends on:** D1, D5, D11 (complaint flags), S2.
- **Done when:** the Maxbox revenue and top-up columns are confirmed zero or not on the full file, and the score uses the matching component list.

### D11 · Complaint families and flags
- **Goal:** one family and category per contact, and the brief's two indicators.
- **Runs on:** EC2.
- **Reads:** `complaints_meta`, CRM columns `type_reclamation` and `typologie`, `task_contact_reason_train`, predictions from M3 or M4.
- **Context:** plan Part B (M5 definitions), Part C point 2.
- **Creates:** `pipeline/insights/complaints.py`; `complaints` (with `family`, `category`, `label_source`), `complaint_flags` (multi-complainer per month, unresolved over two months).
- **Depends on:** D1; M3 for the contacts without a label.
- **Done when:** every contact has a family and its source; rates per 1,000 customers are computed per product line.

### D12 · Customer scores
- **Goal:** the central table.
- **Runs on:** EC2.
- **Reads:** `qoe_counts_daily`, customer QoS, `behaviour_month`, `dim_customer`.
- **Context:** plan Part F4, idea 3.
- **Creates:** `pipeline/scores/global_score.py`; `customer_scores` (scores, state, grid label, promise gap, coverage).
- **Depends on:** D8, D9, D10.
- **Done when:** the counts of measured, partial and not evaluated customers are logged per product line, and no partial score enters an average.

### D13 · Triage
- **Goal:** a probable verdict with evidence for every customer below 65.
- **Runs on:** EC2.
- **Reads:** `customer_scores`, `customer_cells`, `qoe_counts_daily`, `qos_site_day`, `bss_month`, device fields from the slim tables.
- **Context:** plan idea 2 in full.
- **Creates:** `pipeline/insights/triage.py`; `triage`, plus `verdict`, `verdict_evidence`, `action`, `owner` on `customer_scores`.
- **Depends on:** D12.
- **Done when:** the verdict split is logged with the two sanity checks of idea 2.

### D14 · Priority rules
- **Goal:** Part F5 for customers and sites.
- **Runs on:** EC2.
- **Reads:** `customer_scores` (with `churn_p` from M2), `qos_site_week`, `customer_cells`.
- **Context:** plan Part F5, idea 7; `reference/cockpit/backend/action_engine.py` (`evaluate_cell`) for the recommended action.
- **Creates:** `pipeline/scores/priority.py`; `priority_tnd` on `customer_scores`, `priority_sites`.
- **Depends on:** D12, D13, M2.
- **Done when:** the top-10 sites and top-100 customers can be listed with every term of their rule.

### D15 · Silent sufferers, "the customer was right", quadrant
- **Goal:** the insight tables of ideas 5 and 6.
- **Runs on:** EC2.
- **Reads:** `customer_scores`, `complaints`, `qoe_counts_daily`, `qos_site_day`.
- **Context:** plan ideas 5 and 6.
- **Creates:** `pipeline/insights/silent_sufferers.py`, `pipeline/insights/quadrant.py`, additions to `complaints.py`; `silent_sufferers`, `site_quadrant`, `confirmed` label on `complaints`.
- **Depends on:** D12, D11.
- **Done when:** the headline count N and the confirmed / not confirmed / not measurable split exist, and the quadrant says whether a green-but-angry site exists.

### D16 · Zone aggregates and timeline
- **Goal:** what the map and the executive view read.
- **Runs on:** EC2.
- **Reads:** `customer_scores`, `qoe_counts_daily`, `qos_site_day`, `dim_site`, `dim_customer`, `complaints`.
- **Context:** `architecture.md` section 3 (`agg_zone_period`); plan Part B (map colour, side panel, filters); `reference/cockpit/src/admin/adminAggregation.js` (`aggregateCells`, `computeSliceDelta`).
- **Creates:** `pipeline/aggregate/zones.py`, `pipeline/aggregate/timeline.py`; `agg_zone_period`, `timeline_national`.
- **Depends on:** D12 to D15.
- **Done when:** for one governorate, the aggregate equals a direct count on `customer_scores`.

### D17 · Calibration pass
- **Goal:** replace every *calibrate* threshold with a value checked on full data.
- **Runs on:** EC2.
- **Reads:** distributions logged by D8, D9, D10.
- **Context:** plan Part F (every item marked *calibrate*).
- **Creates:** updates to `config/thresholds.yaml` with a one-line reason per change; a short table in the notebook.
- **Depends on:** D8, D9, D10.
- **Done when:** no threshold is left marked as unchecked, and D8 to D16 are re-run.

### D18 · Run-all
- **Goal:** one command rebuilds everything from the slim tables.
- **Runs on:** EC2.
- **Creates:** `pipeline/run_all.py` (stage selection, timing, row counts per table).
- **Depends on:** all D tasks.
- **Done when:** a full run from `data/slim/` finishes and prints its timings.

---

# 3. Models and AI training

Rules for every task here: split by time, publish the test-period score, write a model card, no feature dated on or after the label period.

### M1 · Shared feature table
- **Goal:** one lagged customer × month table for all supervised models.
- **Runs on:** EC2.
- **Reads:** `bss_month`, `task_churn_bss_history`, `complaints`, `incidents_sites`, `qos_site_day` (monthly, home site), `dim_customer`.
- **Context:** plan Part D (churn rules: leak, same-month columns, persistence); `COMP/t1_churn/README.md`.
- **Creates:** `models/features/customer_month.py`, `models/common/splits.py`; `features_customer_month` with an explicit `as_of` month.
- **Depends on:** D1, D5, D9, D11.
- **Done when:** a test proves no column for `as_of = t` uses data from month t or later.

### M2 · Churn models and Gate A
- **Goal:** churn probability per customer, reasons per customer, the T1 submission, and the answer to "does site QoS help?".
- **Runs on:** EC2.
- **Reads:** `features_customer_month`, `COMP/t1_churn/train.csv`, `test.csv`.
- **Context:** plan Part D "Churn: rules that make the score real", idea 1 (Gate A); `COMP/t1_churn/README.md`.
- **Creates:** `models/churn/train.py`, `predict.py`; `data/models/churn_*`, `churn_scores` (probability, top reasons), `submissions/t1_churn.csv`, model card with average precision on all customers and on those active the month before, calibration curve, and the Gate A result.
- **Depends on:** M1.
- **Done when:** the backtest (train to August, test on September) is in the card; the submission has 47,750 rows; Gate A is recorded as pass or fail.

### M3 · Complaint classifier, baseline
- **Goal:** multi-label categories from text with a model the team trains, and a first T3 submission.
- **Runs on:** EC2.
- **Reads:** `COMP/t3_complaints/train.csv`, `test.csv`, `complaints_text`.
- **Context:** plan Part C (task rules: under 1 billion parameters, any LLM API scores 0), Part D "Text and contact models"; `COMP/t3_complaints/README.md`.
- **Creates:** `models/complaints/train_tfidf.py`, `predict.py`; `data/models/complaints_tfidf`, `submissions/t3_complaints.csv`, predictions for all 118,058 contacts for D11, model card (macro-F1).
- **Depends on:** D1.
- **Done when:** validation macro-F1 is in the card and the submission has 8,000 rows in the sample's format.

### M4 · Complaint classifier, fine-tuned encoder
- **Goal:** beat the baseline with a small multilingual encoder.
- **Runs on:** GPU workspace.
- **Reads:** the same files as M3.
- **Context:** plan Part D; the student guide, "Launch a GPU workspace"; M3's validation split (reuse it exactly).
- **Creates:** `models/complaints/train_encoder.py`; `data/models/complaints_encoder`, a second submission file, an updated card.
- **Depends on:** M3; a launched GPU workspace; model weights downloadable from it.
- **Done when:** the encoder's macro-F1 on M3's validation split is reported next to the baseline, and the better model is the one used by D11. The GPU workspace is stopped.

### M5 · Contact reason
- **Goal:** the type of a contact without its text, and the T4 submission.
- **Runs on:** EC2.
- **Reads:** `COMP/t4_contact_reason/train.csv`, `test.csv`, `bss_month`, `complaints_meta`, `incidents_sites`, `qos_site_day`.
- **Context:** plan Part D; `COMP/t4_contact_reason/README.md` (only information before `contact_time`; `label_source`).
- **Creates:** `models/features/contact_context.py`, `models/contact_reason/train.py`, `predict.py`; `submissions/t4_contact_reason.csv`, model card (macro-F1 on all labels and on CRM labels).
- **Depends on:** D1, D9.
- **Done when:** the submission has 18,948 rows and a test proves every feature is dated before `contact_time`.

### M6 · Technical-complaint risk and segmentation
- **Goal:** 8 named segments, each with an action, and the T5 submission.
- **Runs on:** EC2.
- **Reads:** `features_customer_month`, `customer_scores` (QoE, QoS), `complaints`, `COMP/t5_segmentation/customers.csv`.
- **Context:** plan Part C (task rules: 4 to 10 segments, 1 % minimum per product, data to 30 November), Part D; `COMP/t5_segmentation/README.md`.
- **Creates:** `models/segmentation/train.py`, `predict.py`, `segments.yaml` (name, one-line description, action); `segment` on `customer_scores`, `submissions/t5_segmentation.csv`, model card (separation AUC, sizes).
- **Depends on:** M1, D12.
- **Done when:** the submission has 109,465 rows, every segment is at least 1 % of its product, and no input is dated after 30 November.

### M7 · KPI → QoE transfer model (Gate B)
- **Goal:** predict a cell's QoE dimension shares from its KPIs, for the twin.
- **Runs on:** EC2.
- **Reads:** `qoe_counts_daily` aggregated per cell and day, `kpi_cell_day`, `data/slim/kpi_daily`.
- **Context:** plan idea 1 (steps 3 to 5, Gate B, frozen references).
- **Creates:** `models/transfer/train.py`, `predict.py`; `data/models/transfer_*`, model card (error on held-out days and held-out sites, residual quantiles P10 and P90).
- **Depends on:** D8, D9.
- **Done when:** the overlap days used are listed, monotone constraints are set, and the card reports the error.

### M8 · Degradation forecast
- **Goal:** site QoS for the next 4 weeks, with a range.
- **Runs on:** EC2.
- **Reads:** `qos_site_day`, `data/slim/kpi_daily` (connected users), `bss_month` (customers and volume per home site and product line), `config/events_calendar.csv`, `incidents_sites`.
- **Context:** plan Part D "Degradation forecast", idea 8 (Ramadan honesty); `reference/forecast/scripts/forecast.py` (for reference only).
- **Creates:** `models/forecast/train.py`, `predict.py`, `backtest.py`; `forecast_site_day`, `forecast_backtest` (predicted against observed, for the drift panel), model card (error against the weekday baseline, interval coverage).
- **Depends on:** D9, S2.
- **Done when:** the rolling 8-week backtest is in the card.

### M9 · Predictive CX KPIs
- **Goal:** predicted complaint rate, repeat rate and churn per site, region and product line.
- **Runs on:** EC2.
- **Reads:** `features_customer_month`, `complaints`, `churn_scores`.
- **Context:** plan Part D "Predictive CX KPIs".
- **Creates:** `models/cx_kpi/train.py`, `predict.py`; `cx_kpi_pred` (predicted, observed, range), model card.
- **Depends on:** M1, M2, D11.
- **Done when:** predicted against observed on November is in the card.

### M10 · Trajectory profiles and bad starts
- **Goal:** named usage profiles, break months, and new customers who start badly.
- **Runs on:** EC2.
- **Reads:** `bss_month`, `behaviour_month`, `customer_scores`, `complaints`.
- **Context:** plan ideas 9 and 10, Part F3 (break rule, new customers).
- **Creates:** `models/profiles/trajectories.py`, `models/profiles/bad_starts.py`; `trajectories`, `bad_starts`, `trajectory` on `customer_scores`, model card (profile sizes and descriptions).
- **Depends on:** D10, D12.
- **Done when:** each profile has a name, a size and a one-line description.

### M11 · Model cards and submission checks
- **Goal:** one format for every card, and submissions that the hub accepts.
- **Runs on:** laptop.
- **Context:** plan idea 11; the `sample_submission.csv` of each task.
- **Creates:** `models/common/cards.py`, `models/common/submission.py`; `model_cards`.
- **Depends on:** S3.
- **Done when:** each submission file passes a check against its sample (columns, row count, ids).

---

# 4. Backend, twin and agent

### B1 · App skeleton
- **Goal:** a running API over mock tables.
- **Runs on:** laptop, then EC2.
- **Context:** `architecture.md` sections 5 and 9; `reference/cockpit/backend/api.py`, `reference/cockpit/run_backend.py` (a FastAPI setup to start from).
- **Creates:** `backend/main.py`, `deps.py`, `schemas.py`, `routers/meta.py`, `routers/health.py`, `tests/test_api.py`.
- **Depends on:** S3, S4.
- **Done when:** `GET /api/health` and `GET /api/meta` answer on mock data, and the data mode is switchable by environment variable.

### B2 · Zones and sites
- **Goal:** the map and side-panel endpoints.
- **Runs on:** laptop, then EC2.
- **Reads:** `agg_zone_period`, `dim_site`, `qos_site_day`, `qos_site_week`, `priority_sites`, `customer_scores`.
- **Context:** `architecture.md` section 5; plan Part B (side panel content); `reference/cockpit/src/admin/adminAggregation.js` (`buildWhyCritical`, `computeConfidence`, `rankGovernorates`, `rankDelegations`) to port to Python.
- **Creates:** `backend/routers/zones.py`, `routers/sites.py`, `services/zones.py`, `services/explain.py`.
- **Depends on:** B1.
- **Done when:** each level returns its zones with bucket, and a zone's panel has all eight items of the brief.

### B3 · Customers
- **Goal:** the scorecard and the filtered, ranked lists.
- **Reads:** `customer_scores`, `dim_customer`, `qoe_counts_daily`, `behaviour_month`, `complaints`, `triage`, `churn_scores`.
- **Context:** plan idea 3; `user_workflow.md` workflows 3 and 4.
- **Creates:** `backend/routers/customers.py`, `services/customers.py`.
- **Depends on:** B1.
- **Done when:** a card returns every item listed in idea 3; lists accept every filter and sort by priority; no response contains an `msisdn` hash unless asked by reference lookup.

### B4 · Dashboard, timeline, quadrant, insights, compare
- **Goal:** the remaining read endpoints.
- **Reads:** `agg_zone_period`, `timeline_national`, `forecast_site_day`, `cx_kpi_pred`, `site_quadrant`, `silent_sufferers`, `bad_starts`, `trajectories`, `complaints`.
- **Context:** `architecture.md` section 5; the brief's executive mock-up (PDF, section 7).
- **Creates:** `backend/routers/dashboard.py`, `routers/insights.py`, `routers/compare.py`, `services/compare.py`.
- **Depends on:** B1.
- **Done when:** each endpoint answers on mock data with the fields the matching frontend task needs.

### B5 · Priorities and recommended action
- **Goal:** ranked lists with the displayed rule and a recommended fix per site.
- **Reads:** `priority_sites`, `customer_scores`, `kpi_cell_day`.
- **Context:** plan idea 7, Part F5; `reference/cockpit/backend/action_engine.py` (`evaluate_cell`, `score_neighbors`, `detect_busy_hours`, CAPEX guard), `reference/cockpit/backend/core_rules.py`.
- **Creates:** `backend/routers/priorities.py`, `services/recommend.py` (ported engine, fed from `kpi_cell_day`).
- **Depends on:** B1.
- **Done when:** each top site has an action, and the engine proposes the cheapest working fix first.

### B6 · Simulator port and digital twin
- **Goal:** `POST /api/twin/simulate` returns before and after with ranges.
- **Reads:** `kpi_cell_day`, `customer_cells`, `customer_scores`, `triage`, `data/models/transfer_*`, `data/models/churn_*`, `config/fix_catalog.yaml`.
- **Context:** plan idea 1 in full; `reference/cockpit/simulation/simulator.py` (`simulate_action`, `apply_tilt_scenario`, `apply_add_carrier`, `apply_redistribute`, `apply_neighbor_optimization`, `apply_add_sector`, `apply_recovery_envelope`); `reference/cockpit/pages/api/_lib/simGuardrails.js` (`canSimulate`, `validatePlausibility`); `reference/cockpit/pages/api/_lib/simulationContract.js`.
- **Creates:** `simulation/simulator.py` (ported, reading cell KPIs passed in rather than slice files), `simulation/guardrails.py`, `simulation/twin.py`, `backend/routers/twin.py`.
- **Depends on:** B1, M7, M2 (Gate A result decides what the response contains).
- **Done when:** for one site and each of the five fixes, the response gives customers below 65, customers helped out of customers unhappy, dinars, payback, all with ranges and the label "simulation, hypothesis"; device and customer-side verdicts show no gain.

### B7 · Actions, exports, saved views, audit
- **Goal:** everything that writes, in two steps.
- **Context:** `architecture.md` section 5 (two-step actions); `reference/cockpit/pages/api/_lib/audit.js` (format), `reference/cockpit/pages/api/export-scoped.js` (CSV writer).
- **Creates:** `backend/store.py`, `backend/audit.py`, `routers/actions.py`, `routers/exports.py`, `routers/views.py`.
- **Depends on:** B1, B3.
- **Done when:** a confirm without a valid preview token is refused; every confirm adds one audit line; action status moves to validate → in progress → done.

### B8 · Trust endpoints and proof cards
- **Goal:** quality, formulas, model cards, and a proof for any figure.
- **Reads:** `quality_report`, `model_cards`, `config/thresholds.yaml`.
- **Context:** plan idea 11, idea 4 (proof card).
- **Creates:** `backend/routers/trust.py`, `services/proof.py`.
- **Depends on:** B1.
- **Done when:** a proof can be returned for every metric the zone panel and the customer card show.

### B9 · Agent: tools, loop, providers
- **Track:** AI and data. The app track provides the functions in `backend/services/` and mounts the router.
- **Goal:** `POST /api/agent/chat` with the response shape of `architecture.md` section 6.
- **Context:** plan idea 4 (tool list, rules, demo prompts); `architecture.md` section 6; the student guide section 8 (Bedrock Converse example).
- **Creates:** `backend/agent/tools.py` (each tool calls a function in `backend/services/`), `llm.py` (Gemini and Bedrock behind one interface), `loop.py`, `prompts.py`, `backend/routers/agent.py`, `tests/test_agent_tools.py`.
- **Depends on:** B2, B3, B5, B6, B7.
- **Done when:** each demo prompt of idea 4 returns an answer, a trace and, where relevant, UI actions or a pending action; the agent never calls a confirm endpoint.

### B10 · Agent guard, recorded answers, French input
- **Track:** AI and data.
- **Goal:** no number without a tool result, and a demo that survives a dead network.
- **Context:** plan idea 4 (fallback, trap prompt).
- **Creates:** `backend/agent/guard.py`, `cache.py`, `agent/recorded/*.json`.
- **Depends on:** B9.
- **Done when:** a test fails if an answer contains a figure absent from the trace; "Pourquoi Kasserine est rouge ?" is answered in English; the January-churn prompt returns a range and the test-period error; with the LLM switched off, the recorded prompts replay.

### B11 · Predicted against observed
- **Goal:** the drift figures for the timeline and the model page.
- **Reads:** `forecast_backtest`, `cx_kpi_pred`.
- **Context:** `reference/single_page/pages/api/drift.js` (absolute and percentage gap thresholds, alert list).
- **Creates:** additions to `routers/dashboard.py` and `routers/trust.py`.
- **Depends on:** B4, M8.
- **Done when:** the gap per site and its alert flag are returned.

---

# 5. Frontend

Every task here reads `design.md` and `user_workflow.md` first, and builds on mock data through the API.

### F1 · App shell
- **Goal:** top bar, tabs, filter bar, breadcrumb, shared store, API client.
- **Context:** `design.md` sections 2 to 4; `reference/cockpit/src/components/dashboard/TopHeader.jsx`, `Breadcrumb.jsx`, `reference/cockpit/src/admin/adminScope.js`, `reference/cockpit/pages/_app.js`, `reference/cockpit/next.config.js`.
- **Creates:** `frontend/package.json`, `next.config.js` (rewrite `/api/*` to the backend), `pages/_app.jsx`, `_document.jsx`, `src/components/layout/*`, `src/state/*`, `src/lib/api.js`, `src/lib/colours.js`, `src/styles/*`.
- **Depends on:** B1.
- **Done when:** six empty tabs render with Boosted styling, filters are shared across tabs, and the "Mock data" badge follows the data mode.

### F2 · Map with drill-down and layers
- **Goal:** National → governorate → delegation → site.
- **Context:** `user_workflow.md` workflow 1; `design.md` (map, buckets); `reference/cockpit/src/components/admin-map/TunisiaMap.jsx`, `mapState.mjs`, `reference/cockpit/src/admin/adminMapLayers.js`, `frontend/public/geo/*`.
- **Creates:** `pages/zones.jsx`, `src/components/map/TunisiaMap.jsx`, `Legend.jsx`, `LayerSwitch.jsx`.
- **Depends on:** F1, B2.
- **Done when:** clicking down and back through the breadcrumb works at every level; five layers switch; grey zones show "not evaluated"; overlapping sites are spread.

### F3 · Zone and site panels
- **Goal:** the right-hand panel and the list of a site's customers.
- **Context:** `design.md` (zone and site panel); plan Part B (side panel); `reference/cockpit/src/components/panels/NationalPanel.jsx`, `GovernoratePanel.jsx`, `DelegationPanel.jsx`.
- **Creates:** `src/components/panels/ZonePanel.jsx`, `SitePanel.jsx`.
- **Depends on:** F2, B2.
- **Done when:** all eight panel items of the brief show, with a source line.

### F4 · Customer card and search
- **Goal:** the scorecard.
- **Context:** `design.md` (customer card); `user_workflow.md` workflow 3; `reference/cockpit/src/admin/adminSearch.js`.
- **Creates:** `pages/customers.jsx`, `src/components/panels/CustomerCard.jsx`, search in `TopBar`.
- **Depends on:** F1, B3.
- **Done when:** a reference typed in the search opens a card with every block; partial and not-evaluated states render as specified.

### F5 · Target lists and export
- **Goal:** filter, rank, preview, confirm, download.
- **Context:** `user_workflow.md` workflow 4; `design.md` (tables).
- **Creates:** `src/components/lists/TargetList.jsx`, export dialog.
- **Depends on:** F4, B7.
- **Done when:** the five ready-made lists load, and an export cannot complete without the confirmation step.

### F6 · Executive view
- **Goal:** tiles, matrix, timeline with forecast, predictive tiles, action plan.
- **Context:** the brief's executive mock-up (PDF, section 7); `user_workflow.md` workflow 2; `design.md` (tile, timeline); `reference/cockpit/src/components/dashboard/TimelineBar.jsx`, `TrendChart.jsx`, `KpiCard.jsx`.
- **Creates:** `pages/index.jsx`, `src/components/charts/Timeline.jsx`, `Matrix.jsx`, `ScoreTile.jsx`, `src/components/lists/ActionPlan.jsx`.
- **Depends on:** F1, B4.
- **Done when:** playback moves the timeline and the map period together; the forecast shows as a dashed line with a band; "n.e." appears where a usage is not observed.

### F7 · Priorities and digital twin
- **Goal:** the two ranked lists, the twin panel, the action workflow.
- **Context:** `user_workflow.md` workflows 5 and 6; `design.md` (digital twin); `reference/cockpit/src/components/panels/SimulationImpactCard.jsx`, `RecommendationCard.jsx`, `CellOperationalPanel.jsx`.
- **Creates:** `pages/priorities.jsx`, `src/components/lists/PriorityTable.jsx`, `src/components/twin/FixPicker.jsx`, `BeforeAfter.jsx`.
- **Depends on:** F1, B5, B6, B7.
- **Done when:** simulate → create action → approve leaves an action "to validate" in the plan, and every result shows its range and the hypothesis banner.

### F8 · Irritants and impacts
- **Goal:** complaints, silent sufferers, "the customer was right", bad starts, trajectories.
- **Context:** `user_workflow.md` workflow 7; plan ideas 5, 9 and 10.
- **Creates:** `pages/irritants.jsx` and its charts.
- **Depends on:** F1, B4.
- **Done when:** each of the five blocks shows its figure and opens a list.

### F9 · Trust screen and proof card
- **Goal:** quality, formulas, models, audit, and the popover behind every figure.
- **Context:** `user_workflow.md` workflow 9; `design.md` (proof card).
- **Creates:** `pages/trust.jsx`, `src/components/trust/ProofCard.jsx`, `QualityTable.jsx`, `ModelCard.jsx`.
- **Depends on:** F1, B8.
- **Done when:** clicking any figure in the zone panel or customer card opens its proof.

### F10 · Agent drawer
- **Goal:** chat, trace, proof links, Approve.
- **Context:** `design.md` (agent drawer); `architecture.md` section 6 (response shape); `user_workflow.md` workflow 8.
- **Creates:** `src/components/layout/AgentDrawer.jsx`, `src/components/trust/ToolTrace.jsx`.
- **Depends on:** F1, B9.
- **Done when:** `ui_actions` move the map and filters through the same store functions as clicks; a pending action needs Approve; a replayed answer shows the "recorded" tag.

### F11 · Compare, saved views, quadrant
- **Goal:** the remaining map functions.
- **Context:** `user_workflow.md` workflow 1 (variations); plan idea 6.
- **Creates:** `src/components/panels/ComparePanel.jsx`, `src/components/charts/Quadrant.jsx`, saved-view menu.
- **Depends on:** F2, B4, B7.
- **Done when:** two zones or two periods show side by side; a saved view restores zoom, filters and selection; a quadrant point opens its site.

### F12 · States and polish
- **Goal:** loading, empty, error and not-evaluated states everywhere; wording rules applied.
- **Context:** `design.md` sections 6 and 7.
- **Creates:** shared state components; a pass over every screen.
- **Depends on:** F2 to F11.
- **Done when:** no screen shows a blank area or a raw error, and no label says "caused by".

---

# 6. Delivery

### X1 · Submission notebook
- **Goal:** the notebook the organisers ask for, running top to bottom on the workspace kernel.
- **Runs on:** EC2.
- **Context:** the student guide sections 6 and 9; plan "Submission".
- **Creates:** `notebooks/netvision_submission.ipynb` (join rates, formulas and thresholds, score distributions, each model's split and test score, the four task files).
- **Depends on:** D6, D17, all M tasks.
- **Done when:** "Restart and run all" completes on the `ODC Hackathon (EC2)` kernel.

### X2 · Hub submissions
- **Goal:** all four tasks submitted.
- **Reads:** `submissions/*.csv`.
- **Context:** each task's `README.md` and `sample_submission.csv`.
- **Depends on:** M2, M3 or M4, M5, M6.
- **Done when:** each file is accepted and its public score is noted in the model card.

### X3 · Hero site and headline numbers
- **Goal:** choose the demo's site and figures from real data.
- **Reads:** `site_quadrant`, `silent_sufferers`, `priority_sites`, `agg_zone_period`.
- **Context:** plan (hook, demo story, open decisions).
- **Creates:** a short note in the notebook with the site, the numbers and the fallback hook.
- **Depends on:** D15, D16.
- **Done when:** every number spoken in the demo has a proof card.

### X4 · Demo rehearsal
- **Goal:** ten minutes that work with and without the network.
- **Context:** plan "Demo story"; `user_workflow.md` "Demo path".
- **Creates:** recorded agent answers (B10), a checklist: SSO login refreshed, tunnel open, services running, data mode real.
- **Depends on:** everything above.
- **Done when:** two full runs are timed, one with the LLM switched off.

### X5 · README
- **Goal:** setup and run in one page.
- **Creates:** `README.md`.
- **Depends on:** S1.
- **Done when:** a teammate can go from clone to running app on the workspace by following it.

---

# Merge log

One line per backend or frontend task, filled in at each merge.

| Task | Kept from | Why | Merge point |
|---|---|---|---|
| | | | |
