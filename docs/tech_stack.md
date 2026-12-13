# Tech stack

What the project uses, why, and where each choice comes from. "Reference" means it is already used by the code in `reference/`. "Workspace" means it is already installed on the EC2 workspace.

## Summary

| Layer | Choice |
|---|---|
| Data pipeline | Python 3.12, DuckDB, Parquet (zstd) |
| Models | LightGBM, scikit-learn; PyTorch on the GPU workspace for the text encoder |
| Backend | FastAPI, DuckDB (read-only), PostgreSQL for user-created records |
| Agent | Gemini API with function calling; Amazon Bedrock (Nova Lite) as the second provider |
| Frontend | Next.js (pages router), React, Boosted (Orange's Bootstrap), MapLibre GL, Chart.js |
| Infrastructure | One EC2 workspace, one optional GPU workspace, GitHub, SSH tunnel |

## Data pipeline

| Tool | Version | Status | Why |
|---|---|---|---|
| Python | 3.12 | Workspace | The workspace's notebook kernel and virtual environment (`~/.venvs/odc-hackathon`) |
| DuckDB | 1.4.1 | Workspace, reference | Reads gzip CSV as a stream, aggregates 240 million rows without loading them, spills to disk under a memory cap |
| PyArrow | 20.0.0 | Workspace, reference | Parquet reading and writing |
| pandas | 2.2.3 | Workspace, reference | Small tables and model inputs only. Never for raw files |
| boto3 | 1.40.45 | Workspace | S3 reads with `ExpectedBucketOwner` |
| PyYAML | to install | New | Threshold and weight tables |

**Storage format.** Parquet with zstd compression, partitioned by day for session-level tables. A DuckDB database file is not used as the store: Parquet files can be rewritten one table at a time while the backend is running.

## Models and AI training

| Tool | Status | Used for |
|---|---|---|
| LightGBM | To install (`pip`) | Churn, contact reason, segmentation risk, KPI → QoE transfer, forecast (quantile objective), predictive KPIs. Supports monotone constraints and gives per-row contributions with `pred_contrib=True` |
| scikit-learn 1.7.0 | Workspace, reference | TF-IDF and linear models for complaints, calibration (isotonic), clustering, metrics |
| PyTorch 2.8, CUDA 12.6 | GPU workspace | Fine-tuning a small multilingual encoder for the complaint task |
| Hugging Face `transformers` | To install on the GPU workspace | Loading and fine-tuning the encoder. Check first that model weights can be downloaded from the workspace |
| joblib | Reference | Saving models |
| Jupyter | Workspace | The submission notebook |

**Rules.** Every model is split by time and publishes its test-period score. The complaint model stays under 1 billion parameters and uses no LLM API, embeddings included.

## Backend

| Tool | Status | Why |
|---|---|---|
| FastAPI | Reference | The reference rule engine is already a FastAPI app (`reference/cockpit/backend/api.py`); typed request and response models double as the agent's tool schemas |
| Uvicorn | Reference | Server |
| Pydantic 2 | Reference | Validation, tool schemas |
| DuckDB | Reference | Read-only queries over the Parquet tables at request time |
| PostgreSQL 16 | New (team decision, replaces SQLite) | Actions, saved views, export records, preview tokens. Runs on the EC2 workspace, listens on `localhost` only, tuned small (`shared_buffers` 32 MB, 20 connections, about 60 MB resident). Connection string in `DATABASE_URL` (`.env`, not in Git) |
| psycopg 3 | New | Python driver for PostgreSQL |
| JSON-lines file | Reference | Audit log, same format as the reference `audit.js` |

## Agent

| Tool | Status | Why |
|---|---|---|
| Gemini API, function calling | Team's choice | Reliable tool selection across about 18 tools. The endpoint answers from the workspace; permission to use it is still to confirm with the organisers |
| Amazon Bedrock, `amazon.nova-lite-v1:0` (Converse API) | Provided by the organisers | Second provider behind the same interface. Becomes the default if Gemini is not allowed |
| Recorded answers | New | Replay for the demo prompts when no LLM is reachable |

No agent framework. The loop is about a hundred lines and the tools are plain Python functions; a framework would add a dependency without removing work.

`amazon.titan-embed-text-v2:0` is available but not used: nothing in the plan needs embeddings, and it must not be applied to complaint text.

## Frontend

| Tool | Version in the reference code | Status | Why |
|---|---|---|---|
| Next.js, pages router | 15.5 | Reference | The reference cockpit and map are written for it |
| React | 19.2 | Reference | Same |
| MapLibre GL | 5.15 | Reference | The Tunisia drill-down map already works with it |
| Chart.js | 4.5 | Reference | Charts; colours taken from Orange's chart palette |
| Turf | 7.3 | Reference | Bounds and centres of polygons |
| Boosted | 5.3 | New | Orange's branded Bootstrap build: components, colours and type scale that match the brief's mock-ups |
| Node.js | 26 | Workspace | The workspace image ships it; the reference code requires 22.5 or later |

**Not taken from the reference frontend:** `parquetjs-lite` and the browser data worker (the browser no longer reads data files), and the 6,000-line single-file `main.js`.

## Infrastructure

| Item | Choice | Note |
|---|---|---|
| Data workspace | `r6i.2xlarge` (8 vCPU, 64 GB), 150 GiB disk | Recommended. The current `t3.medium` (2 vCPU, 4 GB) cannot hold the pipeline; see `plan.md`, Part G |
| GPU workspace | `g4dn.xlarge` (NVIDIA T4) | Only while training the complaint encoder; stop it afterwards |
| Region | `eu-north-1` | All AWS calls |
| Source control | GitHub, private repository `anascherif/odc_hackathon` | The workspace reaches GitHub over HTTPS |
| Access to the app | SSH tunnel on ports 3000 and 8000 | The app is served from EC2 |
| Long jobs | `tmux` or `nohup` on EC2 | An SSH session can drop |
| Process start | One script, `scripts/dev.sh` | Starts backend and frontend |

## Left out on purpose

| Item | Why |
|---|---|
| Redis, BullMQ, job workers | The reference code's simulation queue. The twin now answers in one request |
| ns-3 | Needs WSL and blocks the demo when anything is down |
| Docker | One machine, two processes |
| Token auth and rate limits | No value for this jury; the app is reached through a private tunnel |
| An agent framework | See the agent section |
| Spark or Dask | DuckDB handles the volume on one machine |

## Versions to pin

Pin exact versions in `requirements.txt` and `package.json` at the first install, from what is actually installed on the workspace. The versions above were read from the workspace and from the reference `package.json`; the "to install" items have no version yet.
