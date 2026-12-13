# Architecture

NetVision CX Pulse scores every customer, explains bad scores, and ranks what to fix. This document says how the system is built and where each part runs. The reasons behind the product choices are in `plan.md`; the formulas are in `plan.md`, Part F.

## 1. The system in one picture

```text
                    S3 bucket (read from EC2 only)
                              │
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│ 1. PIPELINE  (Python + DuckDB, batch, runs on EC2)               │
│    extract → joins → scores → insights → zone aggregates         │
│    writes Parquet tables under data/marts/                       │
└──────────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼──────────────────────┐
        ▼                     ▼                      ▼
┌────────────────┐   ┌─────────────────┐   ┌───────────────────┐
│ 2. MODELS      │   │ 3. BACKEND      │   │ hub submissions   │
│ train on marts │──▶│ FastAPI         │   │ (4 task CSV files)│
│ write scores   │   │ reads marts     │   └───────────────────┘
│ and model cards│   │ twin, actions   │
└────────────────┘   │ agent + tools   │◀──── LLM API (tool outputs only)
                     └─────────────────┘
                              │  JSON over HTTP
                              ▼
                     ┌─────────────────┐
                     │ 4. FRONTEND     │
                     │ Next.js + React │
                     │ map, cards,     │
                     │ lists, agent    │
                     └─────────────────┘
```

Three rules hold everywhere:

1. **The customer is the unit.** Every zone figure is an aggregate of `customer_scores`. No zone score is built from network data alone.
2. **Nothing heavy runs at request time.** The backend reads small precomputed tables. The only live computations are the digital twin (a few hundred rows) and the agent's tool calls.
3. **The LLM never computes a number and never sees complaint text.** It picks tools and writes sentences around the tool results.

## 2. Where things run

| Place | What runs there | What never goes there |
|---|---|---|
| EC2 workspace | Pipeline, model training, backend, frontend server, the notebook | — |
| GPU workspace (only while needed) | Fine-tuning the complaint encoder | The app |
| Laptops | Writing code, coding agents, the browser (through an SSH tunnel) | Raw data, Parquet tables, model files |
| GitHub (`anascherif/odc_hackathon`, private) | Code, docs, config, small reference files | Any data, any credential, submissions |
| Organisers' hub | The four task submission files | — |

The data is readable only from the EC2 role, and the organisers' guide says to keep working files on EC2. So the app is served from EC2 and viewed from a laptop:

```sh
ssh -L 3000:localhost:3000 -L 8000:localhost:8000 odc-hackathon
# then open http://localhost:3000
```

**Day-to-day loop.** Write code on a laptop → push your branch → on EC2, `git pull` → run the job or restart the service → look at the result through the tunnel. Each `ssh odc-hackathon` call is a new session; long jobs run under `tmux` or `nohup` on EC2 so a dropped connection does not kill them.

**Who works where.** Three branches, one per person: `ai` (data engine, models, agent core), `anas` and `yassine` (backend and frontend, built separately and merged task by task). `main` holds the shared contracts and merged work. The rules are in `tasks.md`, "Branches and merge".

**Getting the private repository onto the instance.** The instance reaches GitHub on port 443 only (port 22 is blocked), and it has no GitHub credential. Use a deploy key, which gives access to this one repository and nothing else:

1. On the instance, create a key: `ssh-keygen -t ed25519 -f ~/.ssh/odc_hackathon_deploy -N ""`.
2. The repository owner adds the public key (`~/.ssh/odc_hackathon_deploy.pub`) under **Settings → Deploy keys → Add deploy key**, with **Allow write access** ticked.
3. On the instance, add to `~/.ssh/config`:

   ```sshconfig
   Host github-odc
       HostName ssh.github.com
       Port 443
       User git
       IdentityFile ~/.ssh/odc_hackathon_deploy
       IdentitiesOnly yes
   ```

4. Clone into your own folder: `git clone git@github-odc:anascherif/odc_hackathon.git`.

The instance has one shared Linux user, so anything stored on it is readable by every teammate. A deploy key limits what that exposes to this repository. Do not store a personal access token or run `gh auth login` there: both would expose all of your GitHub repositories. Until the key is added, code can be pushed from a laptop straight to a clone on the instance over the existing SSH connection.

## 3. Layer 1 — pipeline

Batch jobs in `pipeline/`, each one a Python module with a `main()` that reads tables and writes one or more Parquet tables. DuckDB does the work; nothing is loaded whole into pandas.

**Stage order**

| Stage | Reads | Writes | Notes |
|---|---|---|---|
| `extract` | S3 raw files | `data/slim/*` | One pass per raw file. Keeps only needed columns, compressed Parquet. Every later stage reads this, never S3 |
| `joins` | slim tables, inventory | `dim_*`, `customer_cells`, `quality_report` | Proves each key, publishes match rates |
| `scores` | slim tables, dims | `qoe_counts_daily`, `kpi_cell_day`, `qos_site_day`, `behaviour_month`, `customer_scores` | Formulas of Part F; thresholds from `config/thresholds.yaml` |
| `insights` | scores, complaints | `triage`, `complaint_flags`, `silent_sufferers`, `bad_starts`, `trajectories`, `site_quadrant` | Rule-based, explainable |
| `aggregate` | `customer_scores`, dims | `agg_zone_period`, `priority_sites`, `timeline_national` | What the map and dashboard read |

**Core tables** (all under `data/marts/`, Parquet)

| Table | One row is | Key columns |
|---|---|---|
| `dim_customer` | Customer | `msisdn`, `customer_ref` (short display ID), `ligne_pdt`, `type_offre`, `offer_name`, `prgname`, `life_time`, `home_site`, `value_month`, `value_segment`, `is_new` |
| `dim_site` | Site | `site_code`, `gouvernorat`, `ville`, `gov_id`, `deleg_id`, `latitude`, `longitude`, `technos` |
| `dim_cell` | Cell | `cell_name`, `site_code`, `techno`, `bande` |
| `customer_cells` | Customer × cell | `msisdn`, `cell_name`, `site_code`, `usage_share`, `n_events` |
| `qoe_counts_daily` | Customer × day × usage × dimension | `good`, `degraded`, `eligible` |
| `kpi_cell_day` | Cell × day × KPI | `value`, `class` (good / degraded / bad), `family` |
| `qos_site_day` | Site × day | `availability`, `saturation`, `coverage`, `qos`, `probable_cause` |
| `qos_site_week` | Site × week | `degraded`, `rec` (recurrence over the last 4 weeks) |
| `behaviour_month` | Customer × month | Component notes, `behaviour`, `break_month` |
| `complaints` | Contact | `contact_id`, `msisdn`, `creation_date`, `family`, `category`, `label_source` (crm / task / model). No text |
| `customer_scores` | Customer | `qoe`, `qoe_voice`, `qoe_data`, `qoe_video`, `qoe_access`, `qos`, `behaviour`, `global`, `state` (measured / partial / not_evaluated), `grid_label`, `promise_gap`, `verdict`, `verdict_evidence`, `churn_p`, `churn_top_reasons`, `segment`, `trajectory`, `priority_tnd`, `action`, `owner`, `coverage` |
| `agg_zone_period` | Level × zone × period × product line × segment × usage | `customers`, `measured`, `below_65`, `share_below_65`, `mean_score`, `mean_prev`, `churn_expected`, `complaints_per_1000`, `bucket` |
| `priority_sites` | Site | `n`, `g`, `rec`, `p`, `p_tnd`, `action`, `cause` |
| `forecast_site_day` | Site × future day | `p10`, `p50`, `p90`, `event` |
| `cx_kpi_pred` | Zone × product line × month | Predicted and observed complaint rate, repeat rate, churn |
| `quality_report` | Check | Volumes, missing values, duplicates, join rates in both directions |
| `model_cards` | Model | Split dates, test-period metrics, calibration, feature list |

Complaint text stays in `data/slim/complaints_text/` and is read only by the complaint classifier. It is never copied into a table the backend can reach.

**`customer_ref`.** The raw key is `MSI` + a 40-character hash. For the UI and the agent, each customer also gets a short stable reference (`C-` + six digits, assigned in `dim_customer`). Search accepts both.

## 4. Layer 2 — models

Training scripts in `models/`, each with `train.py` (writes a model file and a model card) and `predict.py` (writes a score table and, for the four tasks, a submission file).

| Model | Feeds |
|---|---|
| Churn (mobile, Maxbox) | `customer_scores.churn_p`, reasons, twin step 6, task T1 |
| Complaint classifier | `complaints.category` and `family`, task T3 |
| Contact reason | Predicted complaint type, `cx_kpi_pred`, task T4 |
| Segmentation | `customer_scores.segment`, task T5 |
| KPI → QoE transfer | Digital twin step 3 |
| Degradation forecast | `forecast_site_day`, timeline band |
| Trajectory profiles, bad starts | `trajectories`, `bad_starts` |

All supervised models share one feature table, `features_customer_month`, built once in `models/features/`. Every split is by time. Each model card is shown as-is on the Trust screen.

## 5. Layer 3 — backend

One FastAPI process. It opens the Parquet tables through a read-only DuckDB connection and keeps what users create in a PostgreSQL database on the same instance (`DATABASE_URL`, localhost only): actions, saved views, export records. The audit log is a JSON-lines file, in the format of the reference audit helper.

**API** (all under `/api`)

| Group | Endpoint | Returns |
|---|---|---|
| Meta | `GET /meta` | Periods, product lines, offers, segments, usages, data mode (real / mock) |
| Map | `GET /zones?level=&parent=&layer=&…filters` | One row per zone for colouring |
| | `GET /zones/{level}/{id}` | Side panel: customers evaluated and impacted, mean score, trend, degraded KPIs, probable cause, recurrence, period and source |
| | `GET /sites/{site_code}`, `GET /sites/{site_code}/customers` | Site panel and its pseudonymised customers |
| Customers | `GET /customers/{ref}` | The scorecard |
| | `GET /customers?…filters&sort=priority` | Target list, paged |
| Compare | `GET /compare?a=&b=` | Two zones or two periods side by side |
| Dashboard | `GET /dashboard`, `GET /timeline`, `GET /quadrant` | Executive tiles, national series with events and forecast, site scatter |
| Insights | `GET /insights/{silent-sufferers, complaints, bad-starts, trajectories}` | Counts, lists, map layers |
| Priorities | `GET /priorities/sites`, `GET /priorities/customers` | Ranked lists with the displayed rule |
| Twin | `GET /fixes`, `POST /twin/simulate` | Fix catalog; before / after with ranges |
| Actions | `POST /actions/preview`, `POST /actions/confirm`, `GET /actions`, `PATCH /actions/{id}` | Two-step create; status workflow |
| Exports | `POST /exports/preview`, `POST /exports/confirm` | Row count and sample, then the CSV |
| Views | `GET /views`, `POST /views` | Saved zoom, filters, selection |
| Trust | `GET /quality`, `GET /formulas`, `GET /models`, `GET /proof?metric=&…` | Quality report, formula and threshold table, model cards, proof card |
| Agent | `POST /agent/chat` | Answer, trace, UI actions, pending action |
| Health | `GET /health` | Table freshness, row counts, LLM reachability |

**Common filters** on every list and map endpoint: `period` (day, week or month, with a date), `product` (mobile, Maxbox), `offer`, `segment`, `usage`, `gov`.

**Two-step actions.** Anything that changes state or leaves the app (export, create action, save view) is a `preview` call that returns a token and a summary, then a `confirm` call with that token. The confirm call writes the audit line. The agent can only call `preview`; a human presses Approve.

## 6. The agent

Lives in `backend/agent/`. One loop: send the question and the tool list to the LLM, run the tools it asks for, send the results back, repeat until it answers.

| Part | Role |
|---|---|
| `tools.py` | The typed tools of `plan.md` idea 4. Each is a thin wrapper over a backend function, so the agent and the UI always return the same numbers |
| `llm.py` | One interface, two providers: Gemini and Bedrock. Switched by an environment variable |
| `loop.py` | The tool-calling loop, with a cap on steps and a timeout |
| `cache.py` | Recorded answers for the demo prompts, replayed when the LLM is unreachable |
| `guard.py` | Checks that every number in the answer appears in a tool result; strips anything else |

**Response shape**

```json
{
  "answer": "38 % of measured customers in Kasserine are below 65 …",
  "trace": [{"tool": "explain_zone", "args": {"zone": "Kasserine"}, "rows": 4742, "ms": 41}],
  "ui_actions": [{"type": "map_navigate", "level": "governorate", "id": "TN42"}],
  "pending_action": {"type": "export", "token": "…", "preview": {"rows": 312}},
  "proof": [{"metric": "share_below_65", "table": "agg_zone_period", "filters": {}, "formula": "F4"}]
}
```

The frontend shows `trace` as the visible tool trace, applies `ui_actions` to the map and panels, and turns `pending_action` into an Approve button.

## 7. Layer 4 — frontend

A Next.js app (React, pages router) that only talks to the backend. `next.config.js` rewrites `/api/*` to the FastAPI port, so one origin serves everything.

| Screen | Content |
|---|---|
| Executive view | Usage tiles, product line × usage matrix, national timeline with events and forecast, action plan, predictive tiles |
| Zones and segments | The map with drill-down, layers, filters, breadcrumb, side panel, compare, quadrant |
| Customers | Search, scorecard, target lists with ranking and export |
| Priorities | Fix-First lists, digital twin, action workflow |
| Irritants and impacts | Complaints, silent sufferers, "the customer was right", bad starts, trajectories |
| Trust | Data quality, formulas and thresholds, model cards, audit log |
| Agent drawer | Present on every screen: chat, tool trace, proof cards, Approve |

Shared state (scope, filters, period, selected item) lives in one store so the agent's `ui_actions` and the user's clicks go through the same functions.

## 8. What comes from the reference code

The repository starts clean and ports the pieces below from the read-only code in `reference/`: `reference/cockpit/` is a React cockpit with a rule engine and a simulator; `reference/single_page/` is a single-page JavaScript app with a drift monitor and timeline logic. When several file names follow one path, they are in the same folder. The boundary files are already in `frontend/public/geo/`.

| Piece | Source | Used for | Change needed |
|---|---|---|---|
| Boundary files and registry | `frontend/public/geo/tunisia_governorates.geojson`, `tunisia_delegations.geojson`, `admin_registry.json` | Map polygons, 24 governorates, 264 delegations | None. Site → delegation matching is new (inventory has `ville`, not delegation) |
| Map component | `reference/cockpit/src/components/admin-map/TunisiaMap.jsx`, `mapState.mjs`, `reference/cockpit/src/admin/adminMapLayers.js` | Drill-down map | New colour rule (share below 65), layers, customer level |
| Scope and breadcrumb | `reference/cockpit/src/admin/adminScope.js`, `reference/cockpit/src/components/dashboard/Breadcrumb.jsx` | Navigation | Add site and customer levels |
| Aggregation helpers | `reference/cockpit/src/admin/adminAggregation.js` (`buildWhyCritical`, `computeConfidence`, `computeDataQuality`, `computeSliceDelta`, `classifyRanIssue`, `computeRecurrenceMetrics`) | Why-critical bullets, confidence, trend vs previous period | They run in the browser on cells. Port the logic to Python on customer tables |
| Search | `reference/cockpit/src/admin/adminSearch.js` | Search box | Add customer reference |
| Rules and thresholds | `reference/cockpit/backend/core_rules.py` | Congestion thresholds, recovery rates per action | Thresholds move to `config/thresholds.yaml` |
| Decision engine | `reference/cockpit/backend/action_engine.py` (`evaluate_cell`, `score_neighbors`, `detect_busy_hours`) | Recommended action, cheapest fix first, CAPEX guard | Feed it rows from `kpi_cell_day` instead of slice files |
| Simulator | `reference/cockpit/simulation/simulator.py` (`simulate_action`, `apply_*`, `apply_recovery_envelope`) | Digital twin step 1 | Adapter from cell KPIs in the marts; sum per site |
| Guardrails | `reference/cockpit/pages/api/_lib/simGuardrails.js` (`canSimulate`, `validatePlausibility`) | Twin plausibility check | Port to Python |
| Import dry-run and schema diff | `reference/cockpit/pages/api/import-dry-run.js` | Quality report | Port the diff logic |
| Real / mock mode | `reference/cockpit/pages/api/_lib/dataMode.js`, `reference/cockpit/scripts/generate_mock_runtime_data.py` | Demo safety net | Mock tables in the new schema |
| Audit log | `reference/cockpit/pages/api/_lib/audit.js` | Audit of confirmed actions | Same JSON-lines format, in Python |
| Drift monitor | `reference/single_page/pages/api/drift.js` | Predicted vs observed gap | Port to Python, feed it the new forecast |
| Timeline playback | `reference/cockpit/src/components/dashboard/TimelineBar.jsx`; `reference/single_page/src/main.js` (`setupUnifiedTimelineControls`, `loadUnifiedTimeSlice`) | Heartbeat timeline | Daily and monthly steps instead of hourly slices |
| Spatial join scripts | `reference/cockpit/scripts/prepare_admin_boundaries.py`, `build_admin_cell_index.py` | Fallback for site → delegation | Coordinates are rounded in this data, so name matching comes first |

**Not carried over:** the Redis and BullMQ job queue, the SQLite job store, ns-3 and its WSL scripts, per-hour slices loaded in the browser (`runtime_data/time_data`), the browser data worker, token auth and rate limits, the French operator labels. The twin runs in-process and returns in one request.

## 9. Configuration

| File | Holds |
|---|---|
| `config/thresholds.yaml` | Every good / degraded / bad threshold, every weight, minimum evidence counts, with a `source` field (brief, organisers' dictionary, or team proposal) |
| `config/fix_catalog.yaml` | The five fixes, their recovery rates and default costs |
| `config/events_calendar.csv` | Hand-built event calendar |
| `config/offers.yaml` | Offer → speed and price, when the organisers provide them |
| `.env` (not in Git) | LLM provider and key, ports, data mode, `DATABASE_URL` |

## 10. Security and data rules

- No data, model file, submission or credential in Git. `.gitignore` covers `data/`, `submissions/`, `.env`, `*.parquet`, `*.csv.gz`.
- Complaint text is read by one module only and never leaves `data/slim/`.
- The LLM receives tool outputs: aggregates and `customer_ref` values. It never receives `msisdn` hashes, raw rows or text fields.
- Every S3 call passes `ExpectedBucketOwner`.
- On the shared workspace, each person works in their own folder and does not touch others'.
