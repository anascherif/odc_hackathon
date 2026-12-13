# Folder structure

The layout of the repository, what each folder holds, and what stays out of Git.

```text
odc_hackathon/
├── README.md                     How to set up and run, in one page
├── .gitignore                    data/, submissions/, .env, *.parquet, *.csv.gz, node_modules/
├── .env.example                  Variable names only, no values
├── requirements.txt              Python packages, pinned
│
├── docs/
│   ├── plan.md                   Product plan, formulas (Part F), limits (Part G)
│   ├── architecture.md           Layers, tables, API, what is reused
│   ├── tech_stack.md             Tools and why
│   ├── folder_structure.md       This file
│   ├── user_workflow.md          Who uses the app and how
│   ├── design.md                 Visual rules and components
│   └── tasks.md                  The work, split by area, with files and context
│
├── config/
│   ├── thresholds.yaml           Every threshold, weight and minimum count
│   ├── fix_catalog.yaml          The five fixes, recovery rates, default costs
│   ├── events_calendar.csv       Ramadan, Eids, holidays, matches
│   └── offers.yaml               Offer → speed and price (when provided)
│
├── pipeline/                     Batch jobs. Python + DuckDB. Run on EC2
│   ├── common/
│   │   ├── s3io.py               S3 streaming reads, bucket owner check
│   │   ├── db.py                 DuckDB connection with memory cap and temp folder
│   │   ├── paths.py              Where every table lives
│   │   └── config.py             Loads the YAML files
│   ├── extract/
│   │   ├── userplane.py          User plane (mobile, Maxbox) → slim Parquet
│   │   ├── voice.py              Voice records → slim Parquet
│   │   ├── kpi_daily.py          2G/3G/4G/5G daily KPIs → Parquet
│   │   ├── kpi_hourly.py         4G/5G hourly → cell × hour aggregates
│   │   └── small_tables.py       BSS, complaints, incidents, inventory, dictionaries
│   ├── joins/
│   │   ├── dims.py               dim_customer, dim_site, dim_cell
│   │   ├── geo.py                Site → delegation and governorate
│   │   ├── customer_cells.py     Cells really used, with usage share
│   │   └── quality_report.py     Volumes, missing, duplicates, join rates
│   ├── scores/
│   │   ├── qoe.py                Part F1
│   │   ├── qos.py                Part F2
│   │   ├── behaviour.py          Part F3
│   │   ├── global_score.py       Part F4, builds customer_scores
│   │   └── priority.py           Part F5
│   ├── insights/
│   │   ├── triage.py             Network / device / customer side
│   │   ├── complaints.py         Families, multi-complainers, unresolved, confirmed by measurement
│   │   ├── silent_sufferers.py
│   │   ├── bad_starts.py
│   │   ├── trajectories.py
│   │   └── quadrant.py
│   ├── aggregate/
│   │   ├── zones.py              agg_zone_period
│   │   └── timeline.py           National series for the timeline
│   └── run_all.py                Runs the stages in order; each stage can run alone
│
├── models/                       Training and scoring. Run on EC2 (encoder: GPU workspace)
│   ├── features/
│   │   ├── customer_month.py     Shared feature table, lagged, cut by date
│   │   └── contact_context.py    Facts known before each contact
│   ├── churn/                    train.py, predict.py
│   ├── complaints/               train_tfidf.py, train_encoder.py, predict.py
│   ├── contact_reason/           train.py, predict.py
│   ├── segmentation/             train.py, predict.py, segments.yaml (names, actions)
│   ├── transfer/                 KPI → QoE model for the twin
│   ├── forecast/                 train.py, predict.py, backtest.py
│   ├── cx_kpi/                   Predicted complaint, repeat and churn rates
│   ├── profiles/                 Trajectory clustering, bad-start outliers
│   └── common/
│       ├── splits.py             Time splits
│       ├── cards.py              Writes model cards
│       └── submission.py         Writes and checks hub files
│
├── simulation/
│   ├── simulator.py              Ported from the reference code (physics rules per action)
│   ├── guardrails.py             Feasibility and plausibility checks
│   └── twin.py                   The chain: action → KPIs → QoS → QoE → churn → dinars
│
├── backend/                      FastAPI app. Runs on EC2
│   ├── main.py                   App, routers, startup checks
│   ├── deps.py                   DuckDB reader, SQLite store, config
│   ├── schemas.py                Request and response models
│   ├── routers/
│   │   ├── meta.py  zones.py  sites.py  customers.py  compare.py
│   │   ├── dashboard.py  insights.py  priorities.py  twin.py
│   │   ├── actions.py  exports.py  views.py  trust.py  health.py
│   │   └── agent.py
│   ├── services/                 One function per figure; routers and agent tools both call these
│   │   ├── zones.py  customers.py  explain.py  proof.py  compare.py
│   │   └── recommend.py          Decision engine ported from the reference code
│   ├── agent/
│   │   ├── tools.py  llm.py  loop.py  cache.py  guard.py  prompts.py
│   │   └── recorded/             Recorded answers for the demo prompts
│   ├── store.py                  SQLite: actions, views, exports
│   └── audit.py                  JSON-lines audit log
│
├── frontend/                     Next.js app
│   ├── package.json  next.config.js
│   ├── pages/
│   │   ├── _app.jsx  _document.jsx
│   │   ├── index.jsx             Executive view
│   │   ├── zones.jsx             Map and drill-down
│   │   ├── customers.jsx         Scorecard and target lists
│   │   ├── priorities.jsx        Fix-First and twin
│   │   ├── irritants.jsx         Complaints, silent sufferers, journeys
│   │   └── trust.jsx             Quality, formulas, models, audit
│   ├── src/
│   │   ├── components/
│   │   │   ├── layout/           TopBar, FilterBar, Breadcrumb, AgentDrawer
│   │   │   ├── map/              TunisiaMap, Legend, LayerSwitch
│   │   │   ├── panels/           ZonePanel, SitePanel, CustomerCard, ComparePanel
│   │   │   ├── charts/           Timeline, Quadrant, ScoreBar, Matrix
│   │   │   ├── lists/            TargetList, PriorityTable, ActionPlan
│   │   │   ├── twin/             FixPicker, BeforeAfter
│   │   │   └── trust/            ProofCard, QualityTable, ModelCard, ToolTrace
│   │   ├── state/                One store: scope, filters, period, selection
│   │   ├── lib/                  api.js, format.js, colours.js
│   │   └── styles/               Boosted import and overrides
│   └── public/geo/               Governorate and delegation polygons, registry
│
├── notebooks/
│   └── netvision_submission.ipynb   Join rates, formulas, model scores, task files
│
├── reference/                    Read-only code to port from
│   ├── cockpit/                  React cockpit, rule engine, simulator
│   ├── single_page/              Drift monitor and timeline logic
│   └── forecast/                 A forecast script
│
├── scripts/
│   ├── bootstrap_ec2.sh          Install packages, create data folders
│   ├── dev.sh                    Start backend and frontend
│   ├── tunnel.sh                 The SSH port-forward command
│   └── make_mock.py              Build mock tables in the real schema
│
├── tests/
│   ├── test_formulas.py          Part F on hand-made cases
│   ├── test_joins.py
│   ├── test_api.py
│   └── test_agent_tools.py
│
├── data/                         NOT IN GIT. Exists only on EC2
│   ├── slim/                     One-pass extracts of the raw files
│   ├── marts/                    Tables the backend reads
│   ├── mock/                     Same schema, generated
│   ├── models/                   Model files and cards
│   ├── app.sqlite                Actions, views, exports
│   └── audit/audit.jsonl
│
└── submissions/                  NOT IN GIT. Task files for the hub
```

## Rules

1. **Code in Git, data on EC2.** Nothing under `data/` or `submissions/` is ever committed. Row-level outputs contain customer identifiers.
2. **One table, one writer.** Each table in `data/marts/` is written by exactly one module. `pipeline/common/paths.py` is the only place that names a path.
3. **One figure, one function.** A number shown in the UI and the same number given by the agent come from the same function in `backend/services/`.
4. **Thresholds live in `config/`.** No threshold or weight is written inside a formula module.
5. **Complaint text has one reader.** Only `models/complaints/` opens `data/slim/complaints_text/`.
6. **Each folder belongs to one track** (see `tasks.md`, "Who does what"). The AI and data track writes `config/`, `pipeline/`, `models/`, `backend/agent/` and `notebooks/`. The app track writes `backend/` (except `agent/`), `simulation/` and `frontend/`. The two app branches write the same folders separately; one version per task is kept at the merge.
7. **`reference/` is read-only.** Port what you need; never import from it.

## Naming

| Thing | Rule | Example |
|---|---|---|
| Tables | `snake_case`; `dim_` for reference tables, `agg_` for aggregates | `agg_zone_period` |
| Columns | The source column name when one exists, otherwise `snake_case` | `msisdn`, `site_code`, `share_below_65` |
| Python modules | `snake_case.py`, one `main()` per runnable job | `pipeline/scores/qoe.py` |
| React components | `PascalCase.jsx`, one component per file | `CustomerCard.jsx` |
| Branches | One per person | `ai`, `anas`, `yassine` |
| Commits | Start with the task ID | `D2: slim extract for mobile user plane` |
