<div align="center">

# NETVISION · CX PULSE

**Customer experience command centre · Orange AI Hackathon 2026**

*One score per customer, the probable cause of every bad experience, and what to fix first, with the money at stake.*

**Team We Are Back · Ali Malamali · Anas Cherif · Yassine Kolsi**

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.124-009688?style=for-the-badge&logo=fastapi&logoColor=white">
  <img alt="DuckDB" src="https://img.shields.io/badge/DuckDB-1.4-FFF000?style=for-the-badge&logo=duckdb&logoColor=black">
  <img alt="LightGBM" src="https://img.shields.io/badge/LightGBM-4.7-2E7D32?style=for-the-badge">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white">
  <br>
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-15-000000?style=for-the-badge&logo=nextdotjs&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/React-19-149ECA?style=for-the-badge&logo=react&logoColor=white">
  <img alt="MapLibre" src="https://img.shields.io/badge/MapLibre-5-396CB2?style=for-the-badge&logo=maplibre&logoColor=white">
  <img alt="Amazon Bedrock" src="https://img.shields.io/badge/Amazon%20Bedrock-Nova%20Lite-FF9900?style=for-the-badge&logo=amazonwebservices&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white">
</p>

<p>
  <a href="#what-netvision-does"><b>What it does</b></a> ·
  <a href="#a-tour-of-the-app"><b>Tour</b></a> ·
  <a href="#architecture"><b>Architecture</b></a> ·
  <a href="#the-models"><b>Models</b></a> ·
  <a href="#run-it"><b>Run it</b></a> ·
  <a href="#repository-map"><b>Repository map</b></a>
</p>

![Executive overview: national scores, the year week by week, who owns the problem](docs/img/app/overview.jpg)

*The executive overview on the real tables. Every card can be picked: the year chart, the owners and the governorate
bars then follow that measure.*

| **229,593** | **2,718** | **1,025,528 TND** | **2,223** | **1,423** |
|:---:|:---:|:---:|:---:|:---:|
| customers scored, 65,235 with measured experience | measured customers below 65, the action line | value at risk over 12 months | expected churners next month | measured sites ranked by the digital twin |

| **0.5889** | **0.4348** | **0.6327** | **18** |
|:---:|:---:|:---:|:---:|
| T1 churn, public score | T2 contact typology, public score | T3 QoE score, public linear | tools the assistant answers from |

</div>

## What NetVision does

Orange Tunisia knows a lot about each line: how it is used, how the cells around it perform, what the customer
measured on data, video and calls, and every time they called. NetVision turns that into one score out of 100 per
customer, says whether a bad experience probably comes from the network, the device or the customer's side, sends each
case to the team that owns it, and ranks what to fix first by the money at stake.

| Question | Where NetVision answers it |
|---|---|
| Where is experience degraded? | **Map** of Tunisia from governorate to delegation, imada and site, coloured by customers below 65, score, QoE, QoS, churn, contacts, radio KPIs (PRB load, CQI, throughput) and incidents |
| How is this customer doing? | **Customer card**: score and its three parts, churn risk and why the model flags the line, the likely reason for the next contact, the QoE and the parameters that cost it the most points |
| Is it the network? | **Triage** per customer and per site: network, device or customer side, with the evidence, and the owner (radio team, commercial, customer care) |
| What do we fix first? | **Priorities**: sites, customers and segments ranked by impact or by money, with the next step for each |
| Will the fix work? | **Digital twin**: each fix's effect on the cell KPIs, the network score, the QoE and the customers brought back above 65, with its cost |
| Ask it anything | **Assistant** on every page: answers from 18 tools on the data, shows its sources, moves the map and filters, prepares exports and actions that a person approves |

Customers are shown by token only (`C-139597`), never by phone number. Complaint text is never shown and never sent to
a language model.

## A tour of the app

### Executive overview (`/`)

Seven headline cards: customer score, customers below 65, value at risk, expected churners, then behaviour, QoS and
QoE. Picking a card turns the rest of the page to that measure. Below: the briefing, next month's forecast, QoE by
usage and product line, and the action plan.

![Lower half of the overview: briefing, next month, QoE by usage, action plan](docs/img/app/overview_lower.jpg)

### Map (`/zones`)

The 2024 census boundaries at every level, 3D or 2D, on satellite, dark, street or light tiles. Sites are placed in the
imada drawn around them and can be coloured by network load; the legend carries the Orange KPI thresholds.

![Map of Tunisia: governorates coloured by the share of measured customers below 65, sites by network load](docs/img/app/map.jpg)

### Customers (`/customers`)

A CRM-style list: plan and segment, problem owner, contacts, money at risk, score, churn risk, behaviour trend and
last contact. Lists can be filtered by owner, score, segment and line, sorted by money at risk, and exported after a
confirmation.

![Customer list sorted by money at risk](docs/img/app/customers.jpg)

Opening a customer gives the score card. The QoE card ranks the parameters by the points each one costs under the
score's weights, so the parts add up to the points lost.

![Customer card: money at risk, likely reason for the next contact, what pulls the QoE down, segment, churn reasons](docs/img/app/customer_card.jpg)

### Priorities and the digital twin (`/priorities`)

Sites to fix first, ranked by impact (unhappy customers weighted by how far below 65 they are) or by money. The
point chart places every measured site by its network score and its share of unhappy customers, so a weak network
with unhappy customers stands apart from a fine network with unhappy customers.

![Priorities: headline cards, sites to fix first, is it the network?](docs/img/app/priorities.jpg)

Opening a site runs the digital twin: every fix in the catalogue (load rebalancing, neighbour optimisation, tilt,
a new band, a new sector) is applied to the site's cells, and the twin shows the KPIs before and after, the customers
it lifts above 65 and the cost. When no customer on the site is below 65 because of the network, the twin says so
first instead of proposing a fix.

![Digital twin on site Z10_0038: five fixes, the recommended one, KPIs before and after](docs/img/app/twin.jpg)

### Irritants (`/irritants`)

Silent sufferers (unhappy, never call, high churn risk), unhappy customers who complain, bad starts, unresolved
cases, contacts by family, whether complaints are confirmed by the customer's own measurements, and usage trajectories.

![Irritants: silent sufferers, complaints confirmed by measurements, bad starts, trajectories](docs/img/app/irritants.jpg)

### Trust (`/trust`)

How a score is made, every threshold and weight, the data checks, the model cards with their held-out scores, and the
activity log of every export, action and status change.

![Trust: grades, score weights, how experience is measured](docs/img/app/trust.jpg)

### Ask NetVision (every page)

The orange button at the bottom right. The model only chooses tools and words the answer; the figures come from the
tools: an answer with a number no tool returned goes back to the model,
and if it still has one, the tools' own sentences are shown instead. Here it ranked the Sfax sites and set the page's
filter to Sfax on the way.

![The assistant ranks the sites to fix first in Sfax and opens Priorities filtered on Sfax](docs/img/app/agent.jpg)

## Architecture

```mermaid
flowchart LR
    subgraph WS["odc-data workspace"]
        RAW[("Organisers' files<br/>BSS · CDR · contacts<br/>incidents · cell KPIs · sessions")]
        PIPE["pipeline/<br/>extract · joins · aggregate · scores"]
        MOD["models/<br/>churn · contact reason · segmentation<br/>forecast · transfer · QoE formula"]
        RAW --> PIPE --> MOD
    end
    MARTS[("data/marts<br/>~40 Parquet tables<br/>not in Git")]
    PIPE --> MARTS
    MOD --> MARTS

    subgraph API["backend/ · FastAPI"]
        DUCK["DuckDB views<br/>read-only, one SQL per call"]
        SVC["services<br/>zones · customers · priorities<br/>insights · trust"]
        TWIN["simulation/<br/>digital twin per cell"]
        AGENT["agent/<br/>18 tools · number guard"]
        DUCK --> SVC
        SVC --> TWIN
        SVC --> AGENT
    end
    MARTS --> DUCK
    PG[("PostgreSQL 16<br/>actions · saved views<br/>exports · audit log")]
    SVC <--> PG
    LLM["Amazon Bedrock<br/>Nova Lite"]
    AGENT <-->|"tool calls,<br/>no complaint text"| LLM

    subgraph WEB["frontend/ · Next.js 15"]
        PAGES["Overview · Map · Customers<br/>Priorities · Irritants · Trust"]
        ASK["Ask NetVision"]
    end
    SVC -->|JSON| PAGES
    AGENT -->|"answer · sources · map moves"| ASK

    classDef store fill:#ff7900,stroke:#fff,color:#000
    classDef ext fill:#8e75b2,stroke:#fff,color:#fff
    class MARTS,PG store
    class LLM ext
```

The data never leaves the workspace in raw form: the pipeline writes aggregate and per-customer tables keyed by token,
the laptop or server running the app reads those tables, and the API answers every page with one SQL query on them.
What users create (actions, saved views, export records) is the only thing written, to PostgreSQL, and each write is a
preview followed by a confirmation with a single-use token.

### One question to the assistant

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Web app
    participant A as API /agent/chat
    participant L as Bedrock
    participant T as Tools
    participant D as DuckDB tables

    U->>W: "Which sites should we fix first in Sfax?"
    W->>A: question
    A->>L: system rules + question + tool list
    L-->>A: call rank_sites(zone = Sfax)
    A->>T: rank_sites
    T->>D: SQL on priority_sites
    D-->>T: rows
    T-->>A: figures + sentence + source + map move
    A->>L: tool result
    L-->>A: answer in words
    A->>A: number guard: every figure must come from a tool
    alt a figure is not in the tool results
        A->>L: retry, figures from the tools only
        L-->>A: corrected answer
    end
    A-->>W: answer · tools used · sources · filter Sfax
    W-->>U: answer, Priorities filtered on Sfax
```

### Opening Priorities

```mermaid
sequenceDiagram
    autonumber
    participant W as Web app
    participant A as API
    participant S as Twin cache
    Note over A,S: at startup the API runs the twin on the top sites (both rankings)
    W->>A: /priorities/sites?actions=false
    A-->>W: ranked sites (0.2 s): the table and chart draw at once
    W->>A: /priorities/sites
    A->>S: plan for each top site
    S-->>A: cheapest fix that lifts the network-impacted customers, cost
    A-->>W: next step per site ("Simulating…" until then)
```

## The models

Every model writes a card (validation figures, inputs, what it is not) that the Trust page shows. The full
reproduction, commands and every variant are in [`docs/models.md`](docs/models.md); every step, including the ones
that failed, is in [`docs/findings.md`](docs/findings.md).

| Task | Model | Final file | Public |
|---|---|---|---|
| **T1** churn next month | Rank average of two LightGBM models on a customer-month panel (BSS measures with lags and trends, history stability, point-of-sale churn), backtested forward in time: 70 % on BSS months up to 30 September, 30 % also reading the data sessions of 22 November to 10 December | `t1_final.csv` | **0.5889** |
| **T2** typology of a contact | LightGBM on the contact's context (timing, other contacts, BSS months around it, home-site incidents and network days), then a filter along the customer's own sequence of contacts | `t2_typology_all_final.csv` | **0.4348** |
| **T3** QoE score | Weighted formula: 60 terms with fixed thresholds and weights on session quality, timing of use and the October BSS state; nothing fitted | `t3_final.csv` | **0.6327** |

Each task also has a file that follows the original rules (T1: nothing after 30 September for test customers; T2:
only information dated before the contact; T3: a fixed formula, no trained model). After the organisers' message of
14 December that every source may be used, the team also built variants that use later-dated data; they are separate
commands and separate files, and [`docs/models.md`](docs/models.md) lists which file uses what.

Inside the app the same pipeline gives the customer score: **behaviour 40 %** (usage, top-ups, stability), **network
20 %** (the cells the customer really uses) and **experience 40 %** (data, video, calls and, for Maxbox, box access).
A customer whose experience was not measured is never averaged in and never shown green.

## Rules the product keeps

- **Not evaluated means never averaged.** A customer without measured QoE is left out of every average.
- **The twin never shows churn avoided.** Network history did not improve churn prediction, so the twin shows the
  customers brought back above 65 and their value instead.
- **Associated, not caused.** Gaps around events are described as associated; simulations are labelled as hypotheses,
  with ranges.
- **Nothing leaves without approval.** Every export and every action needs a preview and a confirmation, and is
  written to the audit log.
- **Complaint text stays out.** It is never shown and never sent to a language model.

## Run it

Python 3.12, Node.js 20+, Docker for PostgreSQL.

```bash
# backend
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cp .env.example .env                                  # on a laptop: leave NV_DATA_DIR out
docker compose up -d db                               # PostgreSQL on localhost:5434
bash scripts/fetch_marts.sh                           # copies the tables the app reads into data/marts
uvicorn backend.main:app --port 8000                  # DATA_MODE=real from .env

# frontend
cd frontend && npm install && npm run dev             # http://localhost:3001
```

The assistant calls Amazon Bedrock through a small relay on the workspace, whose role may call Bedrock:

```bash
python scripts/agent_relay.py                         # on the workspace: listens on 127.0.0.1:8765 only
ssh -N -L 8765:127.0.0.1:8765 <workspace>             # on the laptop
# .env: NV_LLM=bedrock  NV_BEDROCK_RELAY=http://127.0.0.1:8765
```

Without the real tables, `python scripts/make_mock.py` writes mock tables in the same schema and `DATA_MODE=mock`
serves them; the tests run on those. Rebuilding the tables themselves is described in [`docs/models.md`](docs/models.md).

```bash
python -m pytest -q tests
```

## Repository map

| Path | Content |
|---|---|
| `pipeline/` | Extraction, joins, aggregates and scores: the tables the app reads |
| `models/` | Training: churn, contact reason and typology, segmentation, forecast, transfer model, QoE formula; model cards |
| `config/` | Every threshold and weight; `config/ai/` holds the files the pipeline used on the full data |
| `backend/` | FastAPI over DuckDB (read) and PostgreSQL (write, two steps), routers and services per page |
| `backend/agent/` | The assistant: tools, number guard, language-model client, recorded demo answers |
| `simulation/` | Digital twin: fix → cell KPIs → network score → QoE through the transfer model → customers |
| `frontend/` | Next.js app: overview, map, customers, priorities, irritants, trust, assistant |
| `scripts/` | Table fetch, boundaries build, mock data, demo warm-up |
| `docs/` | Models, findings, architecture, data tables, QoE formula, user workflows |
| `tests/` | API reads, security, twin and writes, the assistant's guard |

## Map boundaries

Every level of the 2024 census comes from [Map Tunisia](https://github.com/Alaa-Taieb/map-tunisia) by Alaa Taieb.
Map data © OpenStreetMap contributors, ODbL 1.0; the map shows this credit. `python scripts/build_boundaries.py
<its folder>` rebuilds the files: 7 economic regions, 5 districts, 24 governorates, 279 delegations and 2,083 imadas.
At startup the backend places each site in the imada drawn around it (`backend/services/geo_assign.py`), which also
covers the 15 delegations created since 2014.

## Team

Orange AI Hackathon 2026, team **We Are Back**: **Ali Malamali · Anas Cherif · Yassine Kolsi**.
