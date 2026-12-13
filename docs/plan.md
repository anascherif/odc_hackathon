# NetVision — CX Pulse 2026 Plan (edition 2)

## Changes in this edition

| Where | What changed |
|---|---|
| Memo | Six points, not five. Two added: the formulas are written down (Part F), and raw data is read once (Part G) |
| Idea 1, digital twin | The chain is rebuilt: a fitted KPI-to-QoE transfer model, gains only for customers with a network verdict, and two gates before any "churn avoided" figure is shown |
| Idea 2, triage | The device verdict now controls for place; minimum number of peers; sanity checks |
| Idea 3, scorecard | Three score states (measured, partial, not evaluated); promise gap defined |
| Idea 4, agent | `rank_customers` tool added |
| Idea 7, Fix-First | A displayed customer priority rule (M10 asks for ranked customers, not only sites); every term of the site rule defined |
| Idea 8, forecast | One global model with the brief's drivers; Ramadan shown as an observed gap, not a learned effect |
| Part B | Each row points to its formula; the brief's filters and complaint definitions are spelled out |
| Part C | Findings from the catalog added: latency column, session-success column, `degradation_flag`, contact-reason labels |
| Part D | Model fixes: churn leak and persistence, predictive KPIs per customer, text model for a CPU-only box |
| Part F (new) | All score formulas: QoE, QoS, behaviour, global, priority |
| Part G (new) | Limits that are not about writing code, measured on the workspace; the larger and GPU workspaces the team can launch itself; the build order |
| Submission (new) | The organisers' guide asks for a GitHub repository and a notebook |
| Open decisions | Gemini reachability and task numbering settled; questions added |

Column names were checked against `~/DATA_CATALOG.md` on the EC2 workspace. The catalog's statistics come from the first rows of each file, so every threshold marked *calibrate* must be re-set on the full files before it is shown to the jury. Workspace options were read from the team's AWS account and from the organisers' student guide.

The REUSE and ADAPT labels were checked against the reference code in `reference/`. Corrections are marked "checked" below.

---

## Measured on the full data (13 December)

These replace earlier assumptions wherever they differ. Details are in the model cards and job logs on the workspace.

| Topic | What the full data shows | Consequence |
|---|---|---|
| Volumes | 229 million user-plane sessions, 7.5 million calls, 16.9 million daily cell rows, 99 million hourly rows. The whole lot is extracted in about 6 minutes on the 8-vCPU workspace | The "1 to 3 hours per pass" estimate of Part G was wrong for the larger workspace |
| KPI dates | Daily KPIs run from 14 February (5G: 1 March) to 10 December with no missing day | Gate B passes: the transfer model can be fitted on real overlap |
| Churn flag | It is an event, not a state: a line that churned in month m never churns in m + 1. A mobile line can only churn if `flag_30 = 1` the month before; a Maxbox only if `flag_facturation = 1` | The "persistence" note of Part D is wrong. Lines that cannot churn get score 0 |
| Gate A | Home-site network history does not improve churn prediction on either backtest | Gate A fails: the digital twin shows customers brought above 65 and the value exposed, never "churn avoided" |
| Video | The full files contain real `Video Streaming` sessions (the sample had none). Stalls are almost always zero | Video QoE is measured, not a proxy; it rests mainly on throughput |
| Maxbox identities | 130,804 Maxbox customers appear in SmartCare; only 63,921 exist in the BSS file | The others have QoE but no behaviour: "not evaluated". Ask the organisers why |
| QoE | 158,598 customers scored. Below 65: Maxbox 7.3 %, mobile 8.3 % (after the calibration check) | — |
| QoS | Site-day mean 91; 0.2 % of site-days below 65, except July (5.1 %) and August (2.4 %) | A summer dip for the timeline. The network looks green while about 7 % of customers do not: the hook, in real numbers |
| Global score | Fully measured: 44,038 Maxbox customers (1.8 % below 65) and 21,197 mobile (9.5 %) | Most zones fall in the first map bucket. Governorates above 10 %: Sidi Bou Zid (15.1 %), Kairouan (12.2 %), Kassérine (12.0 %), Zaghouan (11.7 %). Delegations: 175 green, 62 yellow, 24 orange, 3 red |
| Triage | Of 11,915 customers with QoE below 65: 67 % customer side, 16 % network, 16 % undetermined, under 1 % device (one model flagged: TECNO TR119) | Most bad experiences are not explained by the network of the place |
| Silent sufferers | Of 6,568 BSS customers with a QoE below 65, 6,196 (94 %) did not contact us in 3 months. 1,864 of them are also in the top third for churn risk | The hook, in real numbers. 136 sites are "green but angry", holding 1,458 customers with a bad QoE |
| Complaints against measurement | Of 13,231 technical contacts: 2,694 confirmed by measurement in the 7 days before, 9,974 not confirmed, 563 not measurable | Confirmations come almost only from incidents and site scores: customer QoE exists for late November only |
| Promise gap | 7.6 % of Maxbox boxes and 9.9 % of mobile customers receive under half of what customers on the same offer or technology typically receive | The lot has no sold speed per customer, so the reference is the typical delivery, not a contract figure |
| Calibration check | Every threshold was checked on the full files (`threshold_calibration`). Two were changed: the video stall dimension (99.9 % of sessions report no stall) and the 5G radio-quality thresholds | The remaining "team proposal" thresholds give sensible splits |
| Site geography | 94 % of sites matched to a delegation by name, the rest by position; 58 sites have neither town nor coordinates | All 264 delegations have sites |
| Twin transfer model | On 4G, a cell's daily KPIs explain 21 to 28 % of the variation of its sessions' QoE notes (held-out days and held-out sites). On 5G the link is not measurable (R² under 0.05): 5G sessions carry the name of their 4G anchor cell, and site-level 5G KPIs do not predict them | The twin estimates QoE gains for 4G sessions only, as a range. For 5G sessions it says "not estimated" |
| Later-dated data in the churn task | The test customers were removed from the voice file and from complaints after 30 September, but they are still in the user-plane files (November and December) | A model using them scores 0.587 against 0.490 on the same validation, but it uses what the organisers meant to hide. The clean model is the one in the app and the recommended submission |
| Typed contacts | Only the customers sampled for the contact tasks have typed contacts | Any feature or label built from typed contacts alone describes the sampling, not the customer. The segmentation label is a probability defined for every contact; churn drops typed counts |
| Summer incident wave | 16 to 23 July: the national network score fell to 75 and up to 23 % of sites were under 65 on one day. July holds 86,000 incident hours against about 3,000 in a normal month | The real event for the timeline. Mouled (26 August) also shows a visible dip |
| Degradation forecast | Tested on the last 8 weeks: mean error 1.5 to 1.7 points against 1.9 to 2.1 for "same weekday last week"; 85 to 87 % of real values inside the range; days under 65 ranked with AUC 0.87 | The 4-week band is usable. 8 of 2,631 sites have a day whose low range goes under 65 |
| Digital twin on real sites | Example, load rebalancing on `Z55_0055`: network score 79 to between 87 and 93; 6 of 18 unhappy customers helped, 1 to 3 brought above 65; 10 of the 18 have a customer-side problem a network fix does not solve | The twin's message is the limit of a network fix, in numbers |
| Segments (task T4) | 8 named segments, same meaning for both products, each with one action. What separates them is contact recency and frequency; site network score and QoE barely differ between segments | 0.772 with the hub's own procedure (0.778 with 10 unnamed bands) |
| Trajectories and bad starts | Maxbox: steady 58 %, slowly fading 17 %, growing 15 %, sudden drop 8 %, dormant 2 %. Mobile: dormant 57 %, steady 18 %, SOS-credit dependent 17 %, growing 8 %. Bad starts: 1,618 of 22,315 new Maxbox customers, 856 of 10,029 new mobile | — |
| Predictive CX KPIs | Churn, October: predicted 2.67 % against 2.62 % observed nationally; 0.39 point mean error per governorate. Technical complaints, November: 13.4 per 1,000 predicted against 14.6 observed | Predicted-against-observed tiles have real numbers |
| Agent on Bedrock Nova Lite | It picks the right tool in about 2 seconds, but it sometimes returns nothing, invents a filter or a fix name, or misstates a unit | By default the answer is the sentence written by the tool itself; the model only chooses the tool and its arguments. Filters not named in the question are dropped, and approvals are always worded by the tool |

---

## Memo to the agent — read this first

Seven points decide whether this project wins. They come from the brief, from guidance given by a jury member, and from what was measured on the workspace. Treat them as priorities over everything else in this document.

1. **The customer is the unit of everything.** Compute every score per customer first (QoE, QoS, behaviour, global), then aggregate upward to site, delegation, governorate and nation. Never build a zone score from network data alone. The per-customer score is what marketing will use, so it must be visible, searchable and exportable.
2. **Follow the chain: marketing data → QoS → QoE.** Start from who the customer is and what they were sold (BSS), connect to what the network delivered on their sites (QoS), and arrive at what they really experienced (QoE). A customer's real experience is what they got compared with what they bought. Details in Part C.
3. **The join keys come before any feature.** The keys are identified in Part C (`msisdn`, home `site`, `cell`, `site_code`). Prove each one on the full files and publish the join rates. No score, map or model is valid until this is done.
4. **Triage is a core feature, not an extra.** Every bad customer score must come with a probable verdict (network, device or customer side), its evidence and an owner for the action. See idea 2.
5. **Marketing must be able to act on it.** Score, verdict, segment, value and offer together must produce target lists that can be filtered, ranked by a displayed rule and exported. See ideas 3 and 7.
6. **Four scored tasks feed the jury.** The data lot contains competition tasks (churn, typology, contact reason, segmentation) scored on the organisers' hub. Submit all four and reuse each model inside the app. Details in Part C.
7. **Formulas are written, and raw data is read once.** The brief grades the justification of each score; the formulas are in Part F and every threshold sits in one table. The current workspace is too small for the data, so launch a larger one first; the first pass over the raw files then writes a slim extract that every later step uses. Details in Part G.

Also: model choices in Part D are suggestions, to be settled after reading the real data. The rules fixed by the brief are listed there and are not open to change.

---

**Concept.** NetVision gives every customer a score out of 100, says whether a bad experience comes from the network, the device or the customer side, shows who is about to leave because of it, and puts a value in dinars on each fix before anyone touches the network.

**Hook.** "This site is green on every KPI. Yet N customers here are suffering, and none of them complained."

**Tagline.** NetVision: from cells to customers.

**Language.** English only: UI, agent answers, documents. No Derja, no Arabizi. The agent understands questions typed in French and answers in English. (The brief and its example answers are in French; see open decisions.)

**LLM.** Gemini API, using function calling for the agent's tools. The endpoint answers from the EC2 workspace. The organisers' guide documents only Amazon Bedrock (`amazon.nova-lite-v1:0` for chat, `amazon.titan-embed-text-v2:0` for embeddings), so Bedrock is the fallback and becomes the default if Gemini is not allowed.

**Scope.** Build everything in Parts A and B. Team size and build time are not treated as limits, since AI agents write the code; do not plan cut-lines. Wall-clock limits still apply to running the data pipeline, training models and rehearsing the demo. Part G gives the workspace to launch and the build order that respects this.

**Status labels used below**

| Label | Meaning |
|---|---|
| REUSE | Already in the reference code (`reference/`), usable almost as is |
| ADAPT | In the reference code, needs rework for this brief |
| NEW | Must be built during the 24 hours |

**Reference code (checked).** Read-only, in `reference/`. New work goes to `anascherif/odc_hackathon`.

| Folder | What it is | What to take from it |
|---|---|---|
| `reference/cockpit/` | React cockpit inside Next.js, MapLibre map with governorate → delegation → site drill-down, FastAPI rule engine, Python simulator, Redis job queue, ns-3 | Map and boundary files, aggregation helpers (`buildWhyCritical`, `computeConfidence`, `computeDataQuality`, `computeSliceDelta`), rule engine (`evaluate_cell`), simulator, guardrails, import dry-run, real / mock mode, audit helper |
| `reference/single_page/` | One-page vanilla JavaScript app (6,000-line `src/main.js`) with timeline, analytics, import profiles, exports and drift alerts | Drift monitor (`pages/api/drift.js`), timeline playback logic, export formats |

Three things the first edition of this plan assumed do not exist in the reference code: a forecast model (`forecast_model.pkl`), saved views, and two feature-list files. A 6-day XGBoost forecast script is in `reference/forecast/scripts/forecast.py`; it is a reference, not a base. The new repository starts clean and ports the listed pieces; details in `docs/architecture.md`.

---

## Part A — Signature ideas (ranked by impact on the jury)

### 1. What-if Digital Twin (hero feature)
- **What:** pick a degraded site, choose a fix, and watch customers below 65, expected churn and TND at risk change live on the map.
- **How (a chain, not one model):**
  1. **Action → new site KPIs**, from the existing physics simulator (`simulation/simulator.py`) with its guardrails and plausibility check. ADAPT (checked: `simulate_action` works on one cell and reads hourly slice files, so it needs an adapter that feeds it cell KPIs from the new tables and sums the result per site)
  2. **New KPIs → QoS**, recomputed with the Part F2 formula (deterministic). NEW
  3. **New KPIs → QoE, through a fitted transfer model.** The QoE formula reads SmartCare sessions, not site KPIs, so it cannot be re-run on simulated KPIs. Per cell and day, a model predicts the good / degraded / bad shares of each QoE dimension from the cell's KPIs (load, user throughput, CQI, drop rate, users). It is constrained to be monotone (more load never improves QoE), tested on held-out days and held-out sites, and its error is published. NEW
  4. **Applied as a difference.** `new QoE = old QoE + Σ over the customer's cells (usage share × (predicted after − predicted before))`. Each customer keeps their own offset (device, location). NEW
  5. **The triage is respected.** Customers with a "device" or "customer side" verdict get no gain. The twin says "this fix helps N of the M unhappy customers here". NEW
  6. **New QoS → churn probability**, re-scored with the same churn model through its home-site QoS features, which carry monotone constraints. NEW
  7. **Output:** Δ customers below 65, Δ expected churners, Δ TND at risk, payback against an editable fix cost. NEW
- **Gate A, before the churn step is built.** Train the churn model with and without the site-QoS features and compare on the test month. If QoS adds nothing, the twin does not show "churn avoided". It shows customers brought above 65 and the value of those customers, labelled "value exposed". A direct link from QoE to churn cannot be learned from this lot: SmartCare starts in late November and BSS ends in November.
- **Gate B, for the transfer model.** It needs days where KPI and SmartCare overlap. The first and last rows of the daily KPI files read 14 February (5G: 1 March) and 10 December, so the daily KPIs appear to cover every SmartCare day, Maxbox included. Confirm on the full files that no day is missing in between, then fit the transfer model on daily KPIs. The hourly files stop in November and overlap only the mobile days of 22 to 30 November.
- **Frozen references.** The twin never recomputes the throughput references or percentile thresholds of Part F. They are fixed on the baseline period.
- **Honesty rule:** every result is labelled "simulation, hypothesis" and shown as a range (P10 to P90 of the transfer model's residuals, carried through to customers and dinars). This respects the brief's "association ≠ causality".
- **Do not use ns-3** for the demo. It needs WSL and blocks the simulation when anything is down.
- **Wow:** "Test the fix on the twin before touching the network."
- **Brief coverage:** M9.

### 2. Root-Cause Triage: network, device or customer
- **What:** for every customer with a bad experience, say where the problem most likely sits, because each answer leads to a different action.
- **How (peer comparison, rule-based and explainable):** NEW
  1. Compare the customer's QoE with other customers on the same cells over the same days. `residual = own QoE − mean QoE of those peers`.
  2. **Network:** most customers on the cells are bad too, or the site's QoS score is degraded or an incident overlaps. The probable-cause logic of Part F2 then says which kind (saturation, availability, coverage).
  3. **Device:** the cells are fine and the customer is bad, and the customer's device model has a clearly negative mean residual. Because the residual is measured against same-cell peers, a cheap handset common in poorly covered areas is not blamed for the coverage. Flag a model only with at least 50 customers on at least 10 healthy sites, and shrink the effect towards zero for small samples.
  4. **Customer side:** the cells are fine and the device model is fine elsewhere. Look in BSS for the reason: credit exhausted, option expired, plan speed cap reached, or for Maxbox an unstable box or poor placement.
  5. **Undetermined:** fewer than 20 peers on the customer's cells, or not enough data. Say so; never guess.
- **Action routing:**

  | Verdict | Owner | Recommended action |
  |---|---|---|
  | Network | Radio team | Curative fix, simulated in the digital twin |
  | Device | Commercial | Device or box replacement offer, configuration help |
  | Customer side | Customer care | Call back, adapted top-up or plan offer, Maxbox diagnostic visit |

- **Honesty rule:** the verdict is "probable", shown with its evidence (cell peers' score, device peers' score, BSS facts).
- **No ground truth exists** for the verdicts. Publish the split and two sanity checks: network verdicts should sit on cells with more bad `rca_id` hours, and technical complaints "confirmed by measurement" should be more frequent among network verdicts.
- **Data available:** `device_brand` and `device_model` exist in SmartCare voice and user plane (plus `device_os` on mobile), so the device verdict is feasible. Maxbox has very few box models, which makes the box comparison simple. The hourly KPI files already carry a root-cause code (`rca_id`) per cell, which feeds the network verdict directly.
- **Peers:** compare on the cells the customer really used (SmartCare `cell`), not only the home site.
- **Wow:** it explains the green-but-angry sites. "The network is fine here. 60 % of the unhappy customers on this site share two device models."
- **Brief coverage:** Objective 2 (explain the cause), Objective 6 (recommend the action), M10.

### 3. Customer Scorecard (the score per customer)
- **What:** one card per customer, shared by marketing, customer care and the network team. It is the first output the brief asks for and the base of every other screen.
- **On the card:**
  - Global score out of 100 with its grid label, and its three parts: behaviour (0.4), QoS (0.2), QoE (0.4). Formulas in Part F.
  - Score state: measured, partial (QoE not measured) or not evaluated. See Part F4.
  - QoE per usage: voice, video streaming, browsing/data, Maxbox access.
  - **Promise gap:** `customer median throughput / reference`. The reference is the offer's sold speed if the organisers provide an offer → speed table, otherwise the frozen median of customers on the same offer and technology.
  - Triage verdict with its evidence (idea 2).
  - Churn risk with its top reasons, variable by variable.
  - Value segment, trajectory profile, lifetime, new-customer flag.
  - Complaints, with the "confirmed by measurement" flag.
  - Priority in dinars (Part F5), recommended action and its owner.
  - Coverage of the data behind the score, or "not evaluated".
- **How:** one precomputed row per customer in a `customer_scores` table, built along the chain marketing data → QoS → QoE. Every aggregate on the map is computed from this table. NEW
- **Score history:** behaviour and QoS month by month over 11 months. QoE only over the SmartCare window (15 days); say so on the card.
- **For marketing (target lists):** filter customers by score, verdict, segment, value, offer and zone, rank them by the displayed priority rule, then export after confirmation. Examples:
  - High-value customers with QoE below 65 and a "device" verdict → device or box replacement campaign.
  - Customers receiving less than half of their plan speed → proactive compensation or plan change.
  - Customers whose global score fell by 15 points in a month → retention call.
  - New customers with a bad first month → onboarding follow-up.
- **Wow:** type any pseudonymised ID, or ask the agent "Why is customer C-48213 scored 52?", and get the whole story on one screen.
- **Brief coverage:** Output 1, Output 2 (customer level of the drill-down), Objective 6.

### 4. Agent that drives the app, with a visible trace
- **What:** one agent as the single entry point. It explains scores, diagnoses causes, moves the map, runs simulations and creates actions.
- **How:** Gemini with function calling, restricted to typed tools over precomputed tables. Every number in an answer comes from a tool result. No free SQL on raw data. NEW
- **Data sent to Gemini:** only tool outputs (aggregates and pseudonymised IDs), never raw data files and never complaint texts (the complaint task forbids LLM APIs on them). The same rule applies to Bedrock, embeddings included.
- **Input language:** French or English questions; answers always in English. Test the brief's own example, "Pourquoi Kasserine est rouge ?".
- **Fallback:** cached answers for the demo prompts, in case the API or the Wi-Fi fails on stage.
- **Visible trace:** the screen shows which tools were called, with which filters, and which numbers came back. The trace is the traceability proof the brief asks for.
- **Proof card:** each figure can be clicked to show source table, filters, formula, thresholds, period and row count.
- **Approve button:** every action (export, create action, save view) shows a preview and waits for confirmation. Confirmed actions go to the audit log. ADAPT (checked: `pages/api/_lib/audit.js` appends JSON lines to a file; port the same format to the Python backend)
- **Tools:**
  - Explain: `explain_zone`, `explain_score`, `explain_churn`, `diagnose_customer` (network / device / customer side), `get_network_cause`, `compare`, `get_forecast`, `get_model_card`
  - Act: `map_navigate`, `set_filters`, `open_panel`, `simulate_fix`, `rank_sites`, `rank_customers`, `export_population`, `create_action`, `save_view`
  - Validate: `query_metric`, `data_quality`
- **Shortcut:** `explain_zone` wraps the existing "Why critical?" builder (`buildWhyCritical`). ADAPT
- **Fix catalog:** 4–5 standard fixes are enough (load rebalancing, neighbor optimization, tilt, add band, add sector).
- **Demo prompts:**
  - "Why is Kasserine red?" (the brief's own example)
  - "Simulate adding capacity on the worst site in Kasserine."
  - "Create a curative action for this site."
  - "Export high-value customers at churn risk in Sfax." (the brief's own example)
  - "Compare Sfax and Sousse over the last month."
  - "Why is customer C-48213 likely to leave?"
  - Trap: "What exactly will churn be in January?" → the agent refuses certainty and gives a range with the test-period error.
- **Brief coverage:** Deliverable 3 (Explain, Act, Validate).

### 5. Silent Sufferer Radar
- **What:** customers with a bad measured experience who never complained.
- **How:** measured QoE below 65 (or site in recurring degradation), no complaint in the last 3 months, churn risk in the top third. A simple, explainable rule. NEW
- **Companion, "the customer was right":** for each technical complaint, check the customer's QoE/QoS in the 7 days before. Label it *confirmed by measurement*, *not confirmed* or *not measurable*. NEW
- **Wow:** "For every complaint you see, there are N silent sufferers you don't." N comes from the real data. Shown as a headline number and a map layer.
- **Brief coverage:** Objective 4 (match complaint and measurement), Objective 5.

### 6. Green-but-Angry Quadrant
- **What:** each site plotted by network health (QoS) against customer pain (QoE, complaints, churn risk). Clickable.
- **Quadrants:**
  - **Green but angry:** hidden problem. The KPIs miss what customers feel.
  - **Red and angry:** real problem. Fix first.
  - **Red but calm:** low priority for investment.
  - **Green and calm:** fine.
- **Framing:** call it "KPI blind spots", not an exposure of the network team.
- **Fallback:** if the data has no clear green-but-angry site, open on the worst red-and-angry site instead.
- **Wow:** one chart that shows why customer scores matter more than network scores.
- **Status:** NEW (one scatter plot on top of existing aggregation).

### 7. Fix-First in Dinars
- **What:** rank customers and sites by what is at stake, with a recommended action for each. M10 asks for both lists and for a displayed rule that combines QoE gravity, churn risk and value.
- **How:**
  - **Customer rule (displayed):** `P_customer = value over 12 months × churn probability × (1 + gravity)`. Gravity comes from the brief's grid applied to QoE. The result is in dinars. Full definition in Part F5. NEW
  - **Site rule (displayed), the brief's mock-up rule:** `P = N × G × (1 + Rec)`, customers below 65 × gravity × recurrence, each term defined in Part F5. NEW
  - **Dinar view of the site list:** `Σ P_customer` of the site's customers `× (1 + Rec)`, and expected churn avoided × customer value − fix cost when Gate A of idea 1 passes. NEW
  - Recommended action from the existing decision engine (`evaluate_cell`), which always tries the cheapest fix that works before any CAPEX. ADAPT
  - Existing recovery rates per action (rebalancing 40 %, neighbors 35 %, tilt 15 %, add band 50 %, add sector 85 %) and the CAPEX guard. REUSE
- **Assumption to show on screen:** fix costs are not in the data, so they are editable inputs.
- **Mobile is a sample.** Mobile dinars are sample totals; label them, or show them as a rate per customer.
- **Workflow:** each action has a status (to validate → in progress → done). A human validates.
- **Wow:** the top-10 list a network director can sign off in one meeting.
- **Brief coverage:** M10, Output 3.

### 8. Heartbeat Timeline
- **What:** play 12 months of the national score on the map and on a chart, with tagged events and a 4-week forecast band.
- **How:**
  - Timeline playback. REUSE
  - Forecast: one global model over all sites with a P10 / P50 / P90 band, using history, connected population, usage mix per product line and event flags. Details in Part D. The baseline to beat is the same weekday of the previous week. NEW (checked: the reference code has no forecast model)
  - Before/after panel for each event: observed vs expected, labelled "gap associated with the event". NEW
  - Predicted vs observed gap from the existing drift monitor. ADAPT (checked: `reference/single_page/pages/api/drift.js` compares predictions with actual values from a `val_predictions.parquet` file; port the logic to the backend and feed it the new forecast)
- **Ramadan honesty.** The daily files appear to start on 14 February and Ramadan started on 19 February: about 5 days of "before" and a single occurrence. Show it as an observed during / after gap. Do not claim the model has learned Ramadan.
- **Event calendar.** Not in the lot. Build it by hand (Ramadan, both Eids, public holidays, national-team matches, derbies) and show it as an input.
- **Wow:** the jury watches Ramadan evenings and match nights hit the network, then sees next month's predicted weak spots.
- **Brief coverage:** M7, Output 4, part of Output 6.

### 9. Bad-Start Detector
- **What:** new customers whose first weeks go wrong (bad QoE, early complaints, no data activation, falling top-ups).
- **How:** compare each new customer's first-month trajectory with the median of healthy customers on the same offer at the same tenure, flag outliers, show the reason. The same comparison feeds the behaviour score of new customers (Part F3). NEW
- **Wow:** "These N customers activated last month and are already drifting away. Here is why."
- **Brief coverage:** Objective 1.

### 10. Customer Trajectory DNA
- **What:** 11-month usage, top-up and option trajectories grouped into named profiles ("loyal heavy user", "SOS-credit dependent", "slowly fading", "sudden drop").
- **How:** simple shape features per customer (slope, volatility, months at zero, largest drop, month of break), normalised by the customer's own mean, then clustering. The number of profiles is chosen by separation and stability on resamples. Break rule in Part F3. NEW
- **Link to the network:** "his top-ups dropped the month after his site degraded." Monthly precision only (BSS is monthly), and worded as "followed", never "caused".
- **Brief coverage:** Objective 3, M4.

### 11. Trust Layer
- **What:** everything that lets the jury believe the numbers.
- **How:**
  - "Why critical?" bullets for any zone. REUSE
  - Confidence score with listed reasons. ADAPT (add customer coverage)
  - Data quality panel: volumes, missing values, duplicates, join rates. ADAPT
  - Formula page: every formula of Part F and the single threshold table, with "team proposal" where the organisers' dictionary is missing. NEW
  - Model page: temporal split dates, test-period metrics, calibration, forecast interval coverage, transfer-model error. NEW
  - "Not evaluated" shown in grey, excluded from averages, never green by default. NEW
  - Wording rule: "associated with", never "caused by".
- **Wow:** quiet, but it wins the Q&A.
- **Brief coverage:** M1, the brief's rules on traceability and test-period performance.

---

## Part B — Foundation the brief requires

Not ideas, but every item must exist on screen.

| Brief item | What it is | Status |
|---|---|---|
| M1 Preparation | Import, joins (customer → site → cell → `ville` / delegation → governorate), quality report. Keys in Part C | ADAPT (import dry-run, schema diff, spatial join exist) |
| M2 QoS score | Each KPI classed good / degraded / bad, score /100 per site, probable cause (saturation, availability, coverage). Formula and thresholds in Part F2 | ADAPT (congestion rules, RAN issue classification, busy-hour recurrence) |
| M3 QoE score | Score /100 per customer and per usage from SmartCare. Formula in Part F1 | NEW |
| M4 Behaviour and value | Behaviour score, value segment, usage and top-up trends, breaks, SOS-credit dependence. Formula in Part F3 | NEW |
| M5 Complaints | Volumes by family, rate per 1,000 customers. Multi-complainer: 3 or more contacts with the same `type_reclamation` in one month. Unresolved: the same `typologie` in two consecutive months. Family from the CRM columns where filled, the contact-reason task labels, then the team's own text classifier | NEW |
| M6 Churn | Model per product line, temporal split, probability per customer, reasons variable by variable, explicit churn definition | NEW |
| M7 Degradation forecast | Per site, from connected population, usage mix per product line, history and events | NEW (see idea 8) |
| M8 Predictive CX KPIs | Predicted complaint rate, repeat rate and churn per site, region and product line, built by summing per-customer probabilities, with predicted vs observed | NEW |
| M9 Curative simulation | See idea 1 | ADAPT |
| M10 Prioritisation | Displayed rules, ranked customers and ranked sites. See idea 7 and Part F5 | ADAPT |
| Global score | 0.4 behaviour + 0.2 QoS + 0.4 QoE, per customer, with three states (Part F4) | NEW |
| Map drill-down | National → governorate → delegation → site → pseudonymised customers, breadcrumb always visible, back possible | ADAPT (add customer level) |
| Map colour | Share of measured customers below 65 in 4 buckets, grey for not evaluated | ADAPT |
| Layers | QoE, site network score, churn risk, complaints, technologies | ADAPT |
| Common filters | Period (day, week, month), product line (mobile, Maxbox), offer, segment, usage, governorate. Synchronised on every view | ADAPT |
| Side panel | Customers evaluated and impacted, mean score, trend vs previous period, degraded KPIs, probable cause, recurrence, period and source | ADAPT ("since previous slice" exists) |
| Search, saved views, export | By site, governorate, delegation, customer ID | Search and export: ADAPT. Saved views: NEW (checked: none exist) |
| Compare | Two zones or two periods side by side | NEW |
| Executive dashboard | Usage tiles, product line × usage matrix (prepaid, hybrid, Maxbox), monthly synthesis per region, action plan table, predictive tiles | NEW |
| Demo safety net | Real / mock data mode, clearly labelled | REUSE |

---

## Part C — Data (checked against the data catalog)

Source: `DATA_CATALOG.md`, built by the team from the organisers' S3 bucket. Its column statistics come from samples of the first rows of each file, so date ranges and null rates must be re-checked on the full files.

**Access.** The bucket is readable only from the EC2 workspace role, so all processing runs on that workspace. `Data/lot_teams/` is the raw lot, `Data/competition/` holds the scored tasks, `Data/lot_hackathon/` is not accessible.

### Files

| Dataset | Files | One row is | Coverage seen | Used for |
|---|---|---|---|---|
| BSS (marketing data) | `bss_mobile_2026.csv` (~746k rows), `bss_maxbox_2026.csv` (~827k rows), 47 columns | Customer × month | 202601 to 202611 | Offer, value, behaviour, home site, churn flags |
| Complaints | `reclamations_mobile_2026.csv` (17,224), `reclamations_maxbox_2026.csv` (100,834) | One contact | January to early December 2026 | Complaint KPIs, complaint-vs-measurement, churn features |
| SmartCare voice | `smartcare_voix_cdr.csv` (~7.5M rows) | One call, 2G/3G | Starts 12 Nov 2026 in the sample | Voice QoE |
| SmartCare user plane, mobile | 16 daily files, 22 Nov to 10 Dec with gaps (~58M rows) | One data session | About two weeks | Data QoE, cells used, device |
| SmartCare user plane, Maxbox | 7 daily files, 1 to 8 Dec without 2 Dec (~184M rows, 11.5 GB compressed) | One data session | One week | Data QoE, cells used, box model |
| Network KPI, daily | `kpi_radio_2g/3g/4g/5g_daily.csv` (2.6M, 4.3M, 8.7M, 1.25M rows) | Cell × day | Sample starts 14 Feb 2026 (5G: 1 Mar); check the full range | QoS score, degraded zones, recurrence, forecast |
| Network KPI, hourly | `kpi_4g_hourly_2026-08…11.csv.gz` (~81M rows), `kpi_5g_hourly_…` (~14M rows) | Cell × hour | August to November 2026 | Busy hours, ready-made root cause, event effects |
| Incidents | `incidents_2026.csv` (15,951), `incidents_sites_2026.csv` (27,439) | Incident; incident × site | 2026 | QoS, probable cause, event tags |
| Inventory | `inventaire_sites.csv` (2,634 sites), `inventaire_cellules.csv` (59,129 cells) | Site; cell | — | Map, joins |
| Dictionaries | `kpi_hourly_dictionnaire.csv`, `smartcare_voix_dictionnaire.csv` | Code → label | — | Decoding `rca_id`, `etat_id`, release causes |

### The chain: marketing data → QoS → QoE

Guidance from a jury member, as the team understood it. Confirm the exact wording with him.

| Step | Data | Question it answers |
|---|---|---|
| 1. Marketing data | BSS: `offer_name`, `type_offre`, `ligne_pdt`, `prgname`, revenue and top-up columns, `life_time`, `contract_status`, home `site` | Who is the customer, what were they sold, what are they worth? |
| 2. QoS | KPI files and incidents of the customer's home site and of the cells they used | What did the network deliver there? |
| 3. QoE | SmartCare rows of that `msisdn`: throughput, delay, loss, call success, device | What did this customer actually experience? |
| 4. Reaction | Complaints by `msisdn`; top-ups and `churn_mobile` / `churn_max` in BSS | What did they do about it? |

**Why marketing data comes first**

- **It sets the reference.** A customer's real experience is what they got compared with what they were sold. The brief says so for Maxbox: reference throughput is the offer's speed.
- **It defines the groups.** Product line, offer and programme (`prgname`) are the filters on every screen.
- **It carries the value.** Prioritisation and dinars at risk depend on the revenue columns.
- **It holds the outcome.** Behaviour is 40 % of the global score, and the churn flags live there.

**"Real experience" of a customer, as computed by NetVision:** their own SmartCare measurements, judged against (a) the offer they bought and (b) what the same cells and site delivered to other customers. The second comparison is the triage in idea 2.

### Join keys between the tables (confirmed from the catalog)

| Join | Key | Notes |
|---|---|---|
| Customer across BSS, complaints, SmartCare voice, SmartCare user plane and the task files | `msisdn` (`MSI` + 40-character hash) | One key everywhere |
| Customer → home site | BSS `site` (a site code such as `Z02_0171`), with `localisation` (governorate) | The official link, used by the task READMEs. Empty for about 4 % of Maxbox rows and 17 % of mobile rows in the sample |
| Customer → cells actually used | User plane `cell`; voice CDR `initial_cell` and `last_cell` | **The link to real experience**, session by session |
| Cell → site | `inventaire_cellules.cell_name` → `site_code` | The site code is also the first 8 characters of a standard cell name (`Z02_0003_C01_309_f1` → `Z02_0003`). Some cells do not follow the pattern (`4G_Pilot_C1`), so use the inventory first |
| KPI row → cell | `cell` in every daily and hourly KPI file = `inventaire_cellules.cell_name` | |
| KPI row → site | Through the cell, or through `inventaire_cellules.node_name` → `site_code` | **Trap:** 2G `site`, 3G `nodeb`, 4G `enodeb` and 5G `gnodeb` hold node names (`Z02_0003_LM`), not site codes |
| Site → geography | `inventaire_sites.site_code` → `gouvernorat`, `ville`, `latitude`, `longitude` | No delegation column (see below) |
| Incident → site | `incidents_2026.incident_id` = `incidents_sites_2026.incident_id` → `site_code`, with `date_debut` and `date_fin` | Incidents are per site, not per customer |
| Complaint → site | Through the customer's home site | `site_mentionne` is filled for fewer than 5 % of contacts |
| Complaint ↔ task files | `contact_id` | |
| Time | BSS `month` (YYYYMM); complaints `creation_date`; KPI `date` and `hour`; SmartCare `start_time`; incidents `date_debut` to `date_fin` | Align hourly → daily → monthly before joining |

**False friend:** `site` in BSS is a site code; `site` in `kpi_radio_2g_daily.csv` is a node name. Same column name, different format.

**Still to prove on the full files (procedure for the agent)**

1. For each join above, measure the match rate in both directions and the cardinality.
2. Normalise before judging: trim, unify case, strip node suffixes, clean device model variants.
3. Publish every join rate and unmatched count in the quality report.
4. For each customer, keep the home site from BSS and the cells really used from SmartCare, with a usage weight per cell. Report how often the two disagree.
5. Never drop unmatched rows silently. They become "not evaluated".

### What the real data changes in the plan

1. **No delegation column.** The inventory gives governorate, `ville` (275 values) and coordinates. Coordinates take only about 400 distinct latitudes for 2,634 sites, so they are rounded and many sites share a point; a spatial join is therefore weak. The brief says the organisers provide a site referential with the delegation: ask for it first. Otherwise use `ville` as the delegation level, matched by name to the 264 delegation polygons. Spread overlapping sites on the map.
2. **Complaint types are mostly missing, and there is no text.** `type_reclamation` and `typologie` are empty for every Maxbox contact and about 88 % of mobile contacts. The organisers removed `motif` and `description` from the complaint files on 13 December. The contact-reason task's `train.csv` gives a type for 14,000 contacts; the rest is predicted by the contact-reason model from the customer's context. Multi-complainer and unresolved counts depend on it.
3. **No complaint text exists in the lot.** The LLM receives only labels and counts from tool results, as for every other figure.
4. **A network root cause is already provided.** Hourly KPI files carry `rca_id` (congestion, access, drop rate, radio quality, delay, low throughput, site down…), `etat_id`, `degradation_flag`, `site_down_flag` and `busy_hour`. Use `rca_id` for the probable cause from August to November, grouped into the brief's three families (mapping in Part F2). **Do not use `degradation_flag` alone as "bad":** it is set on about 36 % of the sampled hours and would turn the whole map red. Other months use the team's rules on daily KPIs.
5. **The KPI threshold dictionary is not in the lot.** The brief refers to one. Ask for it; until then use the proposed thresholds of Part F2 and label them as the team's proposal.
6. **QoE inputs differ from the brief's example.**
   - Data sessions are rich: throughput, delay, round-trip time, packet loss, retransmission, jitter, page response, DNS.
   - **Latency:** `dl_delay_ms` has a median of about 560 ms in the sample, so the brief's 50/100 ms thresholds would class every session as bad. `dl_rtt_us` (median about 47 ms on mobile) fits those thresholds, but is empty on about 78 % of mobile sessions.
   - **Session success:** `page_response_status` is empty on 99.8 % of mobile sessions and noisy on Maxbox (rows with `200 OK` appear as failures). It cannot carry a dimension.
   - Streaming and VoIP columns are empty in the sample (every row is `Browsing`). Check the full files. If they stay empty, build video QoE from the sessions of video apps (`app_name`) and label it a proxy, or mark video "not evaluated".
   - Voice comes from 2G/3G call records: `connection_status`, `alerting_time_ms` (setup delay), drop fields, release causes. There is no audio quality score, so the voice formula is re-weighted without it.
   - Maxbox has data sessions only.
7. **Device fields exist.** `device_brand` and `device_model` in voice and user plane, `device_os` on mobile. The device verdict of the triage is feasible. Maxbox uses very few box models (`H153-381`, `X17M-OUTDOOR`), which makes the box comparison simple. Clean variants such as `hero banner H153-381`.
8. **No plan-speed column.** `offer_name` exists, but the sold speed does not. For the promise gap, ask for an offer → speed table. Fallback: the median throughput of customers on the same offer and technology.
9. **Maxbox revenue, top-up and SOS columns are zero in the sample.** Check the full file. If they stay zero, Maxbox value comes from an offer price table, shown as an assumption, and the Maxbox behaviour score uses three components only (Part F3).
10. **SOS credit columns exist** (`total_sos`, `montant_achat_sos_*`, `montant_remb_sos_*`), so SOS dependence is computable for mobile.
11. **Churn is defined by the organisers.** Mobile: the line is inactive that month (`churn_mobile = 1`). Maxbox: the box is suspended that month (`churn_max = 1`). It is a monthly event and reversible: most churners come back, so past churn flags are useful features. About 2.6 % of customers churn in a month.
12. **Date overlap, first check done.** Read from the first and last rows of each file (which assumes the files are sorted by date): daily KPIs run from 14 February (5G: 1 March) to 10 December; voice records from 12 November to 9 December; BSS from 202601 to 202611. Daily KPIs therefore appear to cover every SmartCare day, including the Maxbox week of December. Hourly KPIs stop in November. Still to confirm on the full files: no missing days in between. This is also Gate B of the digital twin.
13. **Volume is large.** About 240 million user-plane rows and 95 million hourly KPI rows. Read each raw file once from S3 with DuckDB and write a slim Parquet extract (about 15 useful columns) to disk; build the aggregated tables (customer × day × usage, cell × hour, site × day) from that extract. Never load raw files in memory; nothing heavy runs during the demo. See Part G.
14. **Event coverage.** Hourly data covers August to November only. Ramadan (19 Feb to 19 Mar 2026) is visible only in daily data, with almost no "before" period.

**Constraints that still hold**

- **QoE exists for about two weeks only.** It cannot be trended over 11 months or used as history when training churn. Train churn on BSS, complaints, incidents and the QoS history of the home site, then show churn risk next to the current QoE score.
- **Mobile is a sample, Maxbox is the full base.** Report mobile as rates, never as national totals.
- **Customers with no SmartCare rows are not scored by default.** Their global score is "partial" or "not evaluated" (Part F4).
- **Real data decides the story.** The hero site and every headline number are picked from the data. Mock mode is only a safety net and must be labelled.

### Scored competition tasks

**Changed by the organisers on 13 December, 16:13.** The task folders were renumbered, the text classification task was replaced by a typology task, and the `motif` and `description` columns were removed from the complaint files. No complaint text exists anywhere in the lot now. The table below is the bucket as it stands; it replaces the numbering in the student guide.

The four tasks are scored on the organisers' hub (30 % public, 70 % private). The segmentation README says its score is "one input for the jury". Treat all four as deliverables, and reuse each model inside the app.

| Task | Folder | Goal | Metric | Rules that matter | Reused in the app as |
|---|---|---|---|---|---|
| T1 Churn | `t1_churn` | Probability that each of 47,750 test customers churns in October 2026 | Average precision (PR-AUC) | Test customers' data stops on 30 September. Train on 111,307 customers with `churn_oct` and `bss_history.csv` | Churn risk (M6) |
| T2 Typology | `t2_typology` | CRM typology code (such as `RET632`) of 250 mobile contacts, without text. 549 training contacts, about 57 codes | Weighted F1 over codes | Only information dated before `creation_date`. A customer is in train or in test, never both. Always answering the most frequent code scores 0.024 | Predicted irritant of a contact; complaint category (M5) |
| T3 Contact reason | `t3_contact_reason` | Type of 6,000 contacts without text: technical, commercial, termination. 14,000 training contacts | Macro-F1 | Only information dated before `contact_time`. A customer is in train or in test, never both. Labels come from a model (`ai`) or from the CRM (`crm`) | Complaint family (M5), predicted complaint type (M8) |
| T4 Segmentation | `t4_segmentation` | One segment for each of 109,465 customers, combining behaviour × QoS × QoE | AUC of how well segments separate customers who make a technical complaint in December, plus the jury's view of clarity and actionability | 4 to 10 segments; each at least 1 % of its product's customers; data up to 30 November only | Segment on the customer scorecard and marketing target lists |

**Notes**

- **Complaint family in the app.** With no text, the family of a contact comes from, in order: the CRM column `type_reclamation` (filled for 2,065 mobile contacts, none for Maxbox), the labels in the T3 training file, then the T3 model's prediction.
- **Typology in the app.** The CRM column `typologie` where filled, otherwise the T2 model's prediction for mobile. Maxbox has no typology at all, so "unresolved" (same typology two months running) can only be measured on mobile, or approximated on Maxbox by family.
- Segmentation is judged on technical-complaint risk. Design in Part D.
- Each segment needs a plain name, a one-line description and the action it calls for.

---

## Part D — Trained models

No model is provided by the organisers. Each one is trained on the given data during the 24 hours. Four of them are also scored on the organisers' hub (see "Scored competition tasks" in Part C).

**Instruction to the downstream agent: everything in this part is a suggestion.** Read and profile the real data first (schemas, volumes, label balance, date coverage, join rates), then choose the model types, features, number of models and split dates yourself. Keep a suggestion when the data supports it, replace it when it does not, and write down in one line why.

**Fixed by the brief (not open to change)**

- Split by time, never at random, and publish each model's performance on a test period.
- State the churn definition explicitly.
- Explain churn risk per customer, variable by variable.
- Show the predicted vs observed gap, and never present a forecast as certain.
- Association is not causality: wording and labels must respect it.

**Suggested starting points**

| Model | Suggested type | Learns from | Published on the model page |
|---|---|---|---|
| Churn, mobile | Gradient-boosted trees (LightGBM), supervised | `churn_mobile` + BSS history, past churn flags, complaints, incidents, home-site QoS history | Average precision (the task metric) on all customers and on those active the month before, lift on the top 10 %, calibration, reasons per customer |
| Churn, Maxbox | Same, separate model | `churn_max` + same feature families | Same |
| KPI → QoE transfer (digital twin) | Monotone gradient-boosted trees per QoE dimension | Cell × day KPIs against the cell's SmartCare good / degraded / bad shares | Error on held-out days and held-out sites |
| Degradation forecast | One global gradient-boosted model over all sites, quantile objectives (P10, P50, P90) | Daily KPIs, connected population, usage mix per product line, event flags, incidents | Error (MAE) against the seasonal baseline, share of actual values inside the predicted range |
| Predictive CX KPIs | Per-customer probabilities, summed per site, region and product line | Complaint history, scores, incidents, BSS | Predicted vs observed gap on November |
| Customer profiles | Clustering, unsupervised | 11-month BSS trajectories | Profile sizes and descriptions |
| Bad starts and anomalies | Outlier detection, unsupervised | New-customer cohorts, daily site scores | Flag counts and examples |
| Typology | Two steps: family first (reusing the contact-reason model), then the code within the family, with strong smoothing because there are only 549 training contacts for about 57 codes | Customer context before the contact: BSS, home-site QoS, incidents, earlier contacts and their typologies | Weighted F1 |
| Contact reason | Gradient-boosted trees, 3 classes | Customer context before the contact: BSS, home-site QoS, incidents, earlier contacts | Macro-F1, on all labels and on CRM labels |
| Segmentation | Risk of a technical complaint crossed with value, cut into 8 named segments | BSS, home-site QoS, incidents, SmartCare QoE, past complaints, up to 30 November | Separation AUC, segment sizes, one action per segment |

### Churn: rules that make the score real

- **Leak to avoid.** In the task, test customers stop on 30 September but train customers run to November. Cut every customer's history at 30 September before building features.
- **Same-month columns are the label.** `contract_status`, `flag_30`, `flag_facturation` and both churn flags of the target month must never be features. Lags only.
- **More training rows.** Stack shifted panels from `bss_history.csv` (features up to month t−1, label month t), for all customers including test ones, for months up to September.
- **Split by time.** Backtest: train on labels up to August, test on September. Final model: add September and the October labels of `train.csv`.
- **An event, not a state.** A line that churned last month never churns again the next month, and only lines active (mobile) or billed (Maxbox) the month before can churn. Those that cannot churn get score 0; the model is judged on the others. Lines already inactive are a win-back list, not a retention list.
- **Calibration.** Dinars use the probability directly, so calibrate on the test month and publish the curve.
- **Reasons per customer.** LightGBM's `pred_contrib=True` gives per-variable contributions without another dependency.
- **Monotone constraints** on the home-site QoS features, so that a better network never raises predicted churn in the twin.

**Suggestion: two churn models rather than one** (the agent may merge them into one model with a product-line feature if the data favours it; compare average precision per product line)

- The brief names two separate labels, `churn_mobile` and `churn_max`.
- Churn means different things, as defined by the organisers: a mobile line is inactive that month, a Maxbox is suspended that month.
- The signals differ: top-ups and SOS credit for mobile; plan speed, availability and stability for Maxbox.
- The populations differ: mobile is a sample, Maxbox is the full base.
- The brief asks for churn per product line, and each model can publish its own test score.
- Cost is small: the same training code runs twice with a different label and feature list.

### Degradation forecast (M7)

- **One global model, not one per cell.** It trains in minutes on the workspace and gives the uncertainty band directly.
- **The drivers the brief names.** Connected population (`avg_rrc_users`, `avg_hsdpa_users`, `max_rrc_users`, lagged) and usage mix per product line (mobile and Maxbox customers and data volume per home site, from BSS).
- **Direct 4-week horizon.** Features lagged at least 28 days, so errors do not accumulate.
- **Baseline to beat.** Same weekday of the previous week. Publish error against it and interval coverage, on a rolling backtest over the last 8 weeks.
- **No forecast model exists** in the reference code, so nothing is reused or retrained.

### Predictive CX KPIs (M8)

Mobile has about 0.6 complaints per site and month, too few for a per-site regression. Predict per customer instead: probability of a technical contact in the next 30 days, and probability of a repeat within 30 days of a contact. Sum the probabilities per site, region and product line to get expected counts and rates per 1,000, with a Poisson range. Sites with few customers are shown at delegation level. This is the same model family as the contact-reason task and the segmentation risk axis, so one feature table serves all three.

### Text and contact models

- **Typology (replaces the text classifier).** No text is available, so no text model and no GPU are needed. Predict the family first, then the code inside the family. With 549 training contacts, validate by customer groups (a customer is never in both train and test) and prefer a simple, smoothed model over a deep one. Earlier contacts of the same customer and the month are likely the strongest signals.
- **Contact reason.** Three classes. Validate by customer groups, report the score on the CRM labels separately, and use only facts dated before `contact_time`.
- **Segmentation.** The hub scores how well segments rank technical-complaint risk in December. Build the risk model with a time shift (features to October, label November), cut it into 4 risk bands, cross with 2 value levels for 8 named segments, and check the 1 % minimum per product.

**Suggested split:** train on earlier months, test on the most recent ones. The agent sets the exact dates from the data.

**Suggested to stay untrained (rules and formulas, so they remain explainable)**

- QoS, QoE, behaviour and global scores (Part F)
- Prioritisation rules (Part F5)
- Triage verdicts
- Recommendation engine and simulator physics
- Gemini: used as is. It only chooses tools and writes the explanation; it never computes a number and never reads complaint text.

**What powers the digital twin:** simulator (physics rules) → QoS formula → KPI-to-QoE transfer model (trained) → churn model (trained) → dinars.

---

## Part E — Left out on purpose

| Item | Why |
|---|---|
| ns-3 simulation engine | Fragile in a live demo; the Python simulator is enough |
| Redis/BullMQ jobs, rate limits, token auth, weekly retraining | Earns nothing with this jury |
| Sector wedges, tilt and timing-advance geometry | Deeper than the brief, which stops at site level |
| Per-hour Parquet slices loaded in the browser | Will not hold national data plus the full Maxbox base; pre-aggregate on the server |
| Multi-agent war room | Slow and adds hallucination risk |
| Proactive SMS drafting | Weak without the dialect angle |
| Predicted NPS, neighbour spillover | No NPS data to validate against; spillover dropped by team decision |

---

## Part F — Score formulas

### F0. Rules shared by every score

- **Indicator note** (the brief's formula): `note = 100 × (good + 0.5 × degraded) / eligible events`.
- **Usage or family score**: `Σ (note × weight)`, weights summing to 100 %. When a dimension has no eligible event, its weight is redistributed over the others and the card says so.
- **Store counts, not scores.** Keep `good`, `degraded`, `eligible` per customer × day × usage × dimension. Any period (day, week, month) is then a re-sum, and weights can change without re-reading raw data.
- **Minimum evidence.** A usage is scored only with at least 20 data sessions or 5 calls in the period (*calibrate*). Below that: "not evaluated".
- **Frozen references.** Every reference value (median throughput, percentile thresholds) is computed once on the baseline period and stored.
- **One threshold table.** All thresholds live in one file (`thresholds.yaml`), shown on the proof card.

### F1. QoE per customer (SmartCare window only)

**Voice** — mobile, `smartcare_voix_cdr.csv`, rows with `cdr_status = normal`. The brief's weights are kept in proportion after removing audio quality, which the data does not have (30/15/25 becomes 43/21/36).

| Dimension | Weight | Eligible | Good · degraded · bad |
|---|---|---|---|
| Call setup success | 43 % | Calls where `connection_status` is not `user_failure` (busy and no-answer are not network faults) | `success` · — · `failure` |
| Setup delay | 21 % | Calls with `alerting_time_ms` | ≤ 3 s · 3–6 s · > 6 s (brief's thresholds) |
| No drop | 36 % | Connected calls | `wireless_drop_time_ms` empty · — · filled |

**Browsing / data** — mobile and Maxbox user plane. The brief's four dimensions are adapted to what the files contain.

| Dimension | Weight | Eligible | Good · degraded · bad |
|---|---|---|---|
| Throughput | 35 % | Sessions with `dl_traffic_kb ≥ 500` (*calibrate*; small sessions do not measure speed) | `dl_thr_kbps` ≥ 80 % · 50–80 % · < 50 % of the reference |
| Latency | 25 % | Sessions with `dl_rtt_us` | ≤ 50 ms · 50–100 ms · > 100 ms (brief's thresholds) |
| Reliability | 25 % | Sessions with `dl_packet_loss_pct` or `dl_tcp_retrans_pct` | Loss ≤ 1 % and retransmission ≤ 2 % · loss ≤ 3 % and retransmission ≤ 5 % · above (*calibrate*) |
| Technology continuity | 15 % | All sessions | On the best `rat` this customer reached in the window · one generation below · two below. For Maxbox: `NR` · `EUTRAN` · — |

- **Throughput reference.** Mobile: frozen national median of `dl_thr_kbps` for the same `rat` (the brief's suggestion). Maxbox: the offer's sold speed if the organisers give the table; otherwise the frozen median for the same `offer_name`.
- **Latency fallback.** For a customer with too few round-trip-time sessions, use `dl_delay_ms` with thresholds at the frozen national percentiles that give the same good / degraded / bad shares.
- **Reliability replaces session success**, which the data cannot support (Part C, point 6).

**Video streaming (proxy)** — if the streaming columns stay empty on the full files, score video from sessions of video apps (`app_name`) with `dl_traffic_kb ≥ 2000`: throughput 60 % (≥ 5 Mbps · 2.5–5 · < 2.5, *calibrate*), reliability 20 %, latency 20 %. Label it "proxy" everywhere. If the app list cannot be trusted, mark video "not evaluated".

**Maxbox access (proxy)** — the brief's weights.

| Dimension | Weight | Definition |
|---|---|---|
| Availability | 40 % | Eligible slot = an hour of the day in which this box had sessions on at least half of the other days. Good if the box has a session in that slot; bad if not. A slot is excluded when the serving site has an incident, which counts under QoS instead |
| Stability | 30 % | Per day, changes of serving `cell` or `rat`. A fixed box should not move: ≤ 2 changes · 3–6 · > 6 (*calibrate*) |
| Relative throughput | 30 % | ≥ 80 % · 50–80 % · < 50 % of the offer reference (brief's thresholds) |

**Customer QoE** = weighted mean of the usages that were evaluated, weights renormalised. Mobile: data 50, voice 30, video 20. Maxbox: access 40, data 40, video 20. Weights are editable and shown.

QoE exists only for the SmartCare window (voice from 12 November, mobile data 22 November to 10 December, Maxbox 1 to 8 December). It has no monthly history.

### F2. QoS per site, then per customer

**Step 1 — class each KPI per cell and day.** Until the organisers provide their dictionary, use the table below and say on screen that the thresholds are the team's proposal.

| Family (weight) | KPI | Good · degraded · bad (*calibrate*) |
|---|---|---|
| Availability (40 %) | Site up: incident minutes on the site that day (`incidents_sites_2026`) | 0 · ≤ 60 min · > 60 min |
| | 4G `cssr_pct`; 2G `cssr_speech_pct`; 5G `sgnb_add_sr_pct` | ≥ 98.5 · 95–98.5 · < 95 |
| | `integrity_pct` | 100 · 80–99 · < 80 |
| Saturation (35 %) | 4G/5G `dl_prb_load_pct` (daily mean) | ≤ 50 · 50–70 · > 70 |
| | 4G `dl_user_thr_mbps` | ≥ 5 · 2–5 · < 2 |
| | 5G `dl_user_thr_kbps` | ≥ 20,000 · 10,000–20,000 · < 10,000 |
| | 3G `radio_congestion_pct`, `code_congestion_pct`; 2G `tch_blocking_pct` | ≤ 0.5 · 0.5–2 · > 2 |
| Coverage and radio (25 %) | 4G/5G `avg_cqi` | ≥ 9 · 7–9 · < 7 |
| | 4G `drop_rate_pct`; 2G `drop_rate_speech_pct` | ≤ 0.5 · 0.5–1.5 · > 1.5 |
| | 5G `drb_drop_rate_pct` (median about 3 % in the sample) | Frozen national percentiles: ≤ P50 · P50–P85 · > P85 |
| | 4G `intra_ho_sr_pct`; 2G `ho_sr_pct` | ≥ 98 · 95–98 · < 95 |

**Step 2 — site score.** `family note = 100 × (good + 0.5 × degraded) / eligible cell-days`, each cell weighted by its traffic so empty cells do not dominate. `Site QoS = 0.40 × availability + 0.35 × saturation + 0.25 × coverage`. One method for all 12 months, so months are comparable.

**Step 3 — probable cause.** The family with the lowest note, if below 80. From August to November the hourly files refine it with `rca_id`:

| Brief family | 4G and 5G `rca_id` labels |
|---|---|
| Saturation | `CONGESTION`, `DL_PRB_*`, `UL_PRB_*`, `LOW_THROUGHPUT*`, `LOW_UL_THROUGHPUT*`, `HIGH_DELAY*`, `CAPACITY_NO_RESOURCE` |
| Availability | `SITE_DOWN`, `SITE_TRAFFIC_COLLAPSE`, `S1_ACCESS*`, `RRC_ACCESS*`, `ERAB_SETUP*`, `RACH_ACCESS`, `DRB_SETUP`, `SGNB_ADDITION`, `TRANSPORT_TNL` |
| Coverage and radio | `RADIO_QUALITY*`, `MOBILITY*`, `DROP_RATE*`, `DRB_DROP_*`, `ABNORMAL_RELEASE_*`, `RADIO_OTHER`, `UE_CAPABILITY` |

Severity from the label: `NORMAL` is good, a `_WARNING` suffix is degraded, everything else is bad.

**Step 4 — recurrence.** A site-week is degraded when the site score is below 65 on at least 3 days. `Rec = degraded weeks among the last 4 / 4`.

**Step 5 — customer QoS.** `QoS_customer = Σ (share of the customer's sessions and calls on cell c × QoS of cell c)` over the cells really used in SmartCare. Without SmartCare rows, use the home site (BSS `site`) and label it "home site". Without either: "not evaluated". When the KPI days do not overlap the SmartCare days, use the latest 30 KPI days and label the period.

### F3. Behaviour score per customer (BSS and complaints)

100 means an active, stable customer who keeps buying and does not need to call. Trends compare the last 3 months with the 3 months before, for the same customer.

**Mobile (prepaid and hybrid)**

| Component | Weight | Good · degraded · bad |
|---|---|---|
| Activity | 25 % | Months active among the last 3 (`flag_30 = 1` and `contract_status = a`): 3 · 2 · ≤ 1 |
| Usage trend | 20 % | Ratio of `total_usage_data` and of `usage_voix`, averaged over those with a non-zero baseline: ≥ 0.9 · 0.6–0.9 · < 0.6 |
| Top-up and revenue trend | 20 % | Ratio of `total_recharge` (prepaid) or `revenu_total` (hybrid): same thresholds |
| SOS-credit dependence | 10 % | `Σ montant_achat_sos_* / total_recharge` over 3 months: ≤ 0.1 · 0.1–0.3 · > 0.3 |
| Option repurchase | 10 % | Months with `total_option > 0` among the last 3: ≥ 2 · 1 · 0 |
| Complaint pressure | 15 % | No contact in 3 months · 1–2 contacts · multi-complainer or unresolved |

**Maxbox** — three components, because the top-up, SOS and revenue columns are zero in the sample.

| Component | Weight | Good · degraded · bad |
|---|---|---|
| Activity and billing | 35 % | Months among the last 3 with `contract_status = a`, `flag_facturation = 1` and `churn_max = 0`: 3 · 2 · ≤ 1 |
| Usage trend | 35 % | Ratio of `total_usage_data`: ≥ 0.9 · 0.6–0.9 · < 0.6 |
| Complaint pressure | 30 % | As for mobile |

- **Complaint definitions:** the brief's, as written in Part B (M5).
- **New customers** (`life_time ≤ 3`): no own baseline. Compare trends with the median of healthy customers on the same offer at the same tenure (idea 9).
- **Break** (shown on the card, not in the score): the first month where usage or top-up falls 50 % below the customer's trailing 3-month median and stays there for 2 months.
- **Value is kept outside the score.** `value = mean revenu_total over the last 3 active months` (mobile); Maxbox from an offer price table, shown as an assumption. Value segment: terciles within the product line. The score measures health, value measures what is at stake, and the priority rule combines them.
- **The behaviour score is not a churn feature.** It contains activity flags; the churn model uses the raw lagged columns instead.

### F4. Global score and missing parts

`Global = 0.4 × behaviour + 0.2 × QoS + 0.4 × QoE`

| State | When | Shown as |
|---|---|---|
| Measured | All three parts exist | Score and grid colour; counts in every average and in the map |
| Partial | QoE not evaluated | `(0.4 × behaviour + 0.2 × QoS) / 0.6`, greyed, labelled "partial, QoE not measured"; excluded from averages and from the map colour |
| Not evaluated | Behaviour missing, or two parts missing | Grey |

Every zone shows its coverage: measured customers / customers in the base.

Grid (the brief's): ≥ 90 very good · 80 to < 90 satisfactory · 65 to < 80 degraded · 50 to < 65 strongly degraded · < 50 critical. Action threshold: below 65.

### F5. Priority rules (M10, displayed on screen)

**Customer** — `P_customer = value over 12 months × churn probability × (1 + gravity)`, with gravity from the grid applied to QoE: 0 when QoE ≥ 80, 0.5 for 65–80, 1 for 50–65, 2 below 50. The result is in dinars. It combines QoE gravity, churn risk and value, as M10 requires, and gives the ranked customer list. When QoE is not measured, gravity is 0 and the row is labelled.

**Site** — the brief's mock-up rule, `P = N × G × (1 + Rec)`:
- `N` = measured customers with a global score below 65, attached to the site by the cells they used.
- `G` = mean gravity of those customers (1 for 50–65, 2 below 50).
- `Rec` = recurrence from F2.

Dinar view of the same list: `Σ P_customer` of the site's customers `× (1 + Rec)`.

---

## Part G — Limits that are not about writing code

Agents write code quickly and in parallel. The limits below are about running it, checking it and waiting for it.

**The current workspace, measured on 13 December**

| Limit | Fact | Consequence |
|---|---|---|
| Memory | `t3.medium`: 3.8 GB total, no swap. Available memory was 565 MB at the first check and 245 MB at the second. Editor and agent processes hold the rest | A data job that needs 2 GB is killed, or kills a teammate's session. A 22 MB benchmark was skipped for this reason |
| CPU | 2 vCPU, burstable, no GPU | Two heavy jobs cannot run at once. The credit mode cannot be read with the student role |
| S3 | Bandwidth capped at 33 MB/s by a file on the box (`~/.aws-throttle.cfg`) | One pass over the 22 GB lot takes at least 11 minutes of transfer, before parsing. Find out who set the cap and whether it is an organisers' rule |
| Parsing | About 240 million user-plane rows of 55 columns, gzip | Estimated 1 to 3 hours on the small box. Measured on the larger workspace: about 6 minutes for everything |
| Disk | 48 GB, 40 GB free | The lot cannot be stored uncompressed. Parquet extracts fit |
| Packages | `duckdb`, `pandas`, `pyarrow`, `scikit-learn` installed; `lightgbm` is not. PyPI is reachable | Install with `~/.venvs/odc-hackathon/bin/python -m pip install` before the first model |

**The team can remove most of this itself.** The workspace is a Service Catalog product that the team launches. These are the choices the team's account offers:

| Product | Instance type | vCPU | Memory | Note |
|---|---|---|---|---|
| Workspace (v5) | `t3.medium` | 2 | 4 GB | Current |
| | `m7i-flex.xlarge`, `m6i.xlarge` | 4 | 16 GB | |
| | `r6i.xlarge` | 4 | 32 GB | |
| | `c5.2xlarge` | 8 | 16 GB | |
| | `m6i.2xlarge` | 8 | 32 GB | |
| | `r6i.2xlarge` | 8 | 64 GB | Recommended for the data pipeline |
| GPU Workspace (v1) | `g4dn.xlarge` | 4 | 16 GB | NVIDIA T4, PyTorch 2.8 |
| | `g4dn.2xlarge` | 8 | 32 GB | Same GPU, more memory |

Disk: 50, 100 or 150 GiB on both products.

**What follows**

1. **Use the `r6i.2xlarge` workspace with 150 GiB**, launched on 13 December as `we-are-back-data` (SSH host `odc-data`). With 64 GB of memory the agents, the editor sessions and the data jobs fit together.
2. **The GPU workspace is not needed.** The text task that justified it was withdrawn on 13 December.
3. **Know the three catches.**
   - The vCPU quota is shared by the team's running instances and cannot be read with the student role. If the launch fails, stop the `t3.medium` first.
   - A new workspace has a new, empty disk. Move the team's files (`DATA_CATALOG.md`, each member's folder) through the GitHub repository, then re-run the guide's quick setup on each laptop.
   - Stopping an instance ends every teammate's session on it. Agree on the moment.
4. **Read the raw files once, whatever the instance.** The first pass writes the slim Parquet extract. Every formula and threshold change then runs on it in minutes, with no new S3 pass.
5. **One heavy job at a time on the `t3.medium`** until the new workspace is up: cap DuckDB (`memory_limit`, a temp directory on disk) and close idle sessions.

**Limits that no amount of code removes**

- **Checking.** A wrong join gives plausible numbers. Every figure on screen needs a human who has checked it against the data, and the jury will ask.
- **A serial chain.** Joins → scores → triage and churn → twin → priority → cached agent answers → hero site. A late change upstream invalidates everything after it, including the rehearsed demo.
- **Shared schema.** Parallel agents drift apart. Freeze the `customer_scores` columns and the tool signatures before fanning out.
- **Unknowns that decide features.** Empty streaming columns, KPI and SmartCare date overlap, zero Maxbox revenue, whether QoS predicts churn (Gate A), whether a green-but-angry site exists. Each needs a yes/no check in the first hours and a decided fallback.
- **Waiting on the organisers.** See open decisions.
- **Access.** The guide says to keep working files on EC2 and read the data from S3, so the demo app runs on the workspace (reached through the SSH tunnel) unless the organisers allow extracts out. The SSO session can expire mid-demo: run `aws sso login --profile odc-hackathon` just before going on stage. Venue Wi-Fi.
- **Ten minutes of demo** for eleven ideas.

**Build order (a dependency order, not a cut-line)**

1. Slim extract and join-rate report. It starts first and runs longest.
2. `customer_scores` with Part F, the map drill-down and the customer card.
3. Churn, triage, priority rules; the four task submissions from the same feature table.
4. Agent, with the tools those screens need.
5. Digital twin, after Gates A and B.
6. Forecast, predictive KPIs, trajectories, bad starts, quadrant, silent sufferers.

Steps 1 to 4 are the three deliverables of the brief. Each later step reads tables produced by an earlier one, so starting it early only produces code that cannot be tested yet.

### Submission

The organisers' guide asks for two things, submitted separately: the team's **GitHub repository** and a **notebook**. Follow the organisers' instructions for where to send them.

- **Repository.** The engine, the app and the agent, with one command that rebuilds every table from S3. The workspace reaches GitHub over HTTPS. No data and no credentials in the repository.
- **Notebook.** Runs on the workspace kernel (`ODC Hackathon (EC2)`) from top to bottom: join rates, the formulas of Part F with their thresholds, each model's time split and test-period score, and the four task submissions. It is the reproducibility proof for deliverable 1.
- **Hub.** The four task files are uploaded on the hackathon hub, apart from the repository.

---

## UI — match Orange's design system

The app should look like an Orange internal tool, in line with the mockups in the brief (white page, black top bar, orange primary button).

**Framework**

- **Boosted** (`boosted` on npm, also on jsDelivr): Orange's branded build of Bootstrap, with Orange components, colours and type scale. Stable and documented. Recommended for the 24 hours.
- **OUDS Web** (`@ouds/web-orange`): Orange's newer unified design system, also Bootstrap-based, rolling out since January 2026. Use it only if the team already knows it.
- **ODS Charts**: Orange's chart colour sets (categorical and functional), to keep charts on brand.

**Colour tokens (from Boosted)**

| Role | Token | Hex |
|---|---|---|
| Brand orange (highlight, primary button, focus) | `$brand-orange` | `#ff7900` |
| Accessible orange (orange text on white) | `$accessible-orange` | `#f16e00` |
| Black (top bar, text) | `$black` | `#000` |
| White (page background) | `$white` | `#fff` |
| Functional green (good) | `$functional-green` | `#32c832` |
| Functional yellow (warning) | `$functional-yellow` | `#fc0` |
| Functional red (critical) | `$functional-red` | `#cd3c14` |
| Functional blue (information) | `$functional-blue` | `#527edb` |
| Greys | `$gray-300` … `$gray-900` | `#eee`, `#ddd`, `#ccc`, `#999`, `#666`, `#333` |
| Supporting colours (chart series only) | blue, yellow, green, purple, pink | `#4bb4e6`, `#ffd200`, `#50be87`, `#a885d8`, `#ffb4e6` |

**Rules**

- Black and white dominate. Orange is a highlight colour, used sparingly: one primary action per screen, the active tab, the selected zone.
- Font: Helvetica Neue, with Helvetica and Arial as fallbacks. Boosted ships the Orange Helvetica webfont, licensed for Orange brand usage only; the Arial fallback is the safe default.
- Light theme by default, as in the brief's mockups. Boosted 5.3 also supports a dark mode if wanted for the map screen.
- Square corners and flat surfaces, as in Boosted's components. No gradients, no shadows.

**Map buckets (share of measured customers below 65), mapped to Orange tokens**

| Bucket | Colour |
|---|---|
| < 10 % | Functional green `#32c832` |
| 10–20 % | Functional yellow `#fc0` |
| 20–35 % | Brand orange `#ff7900` |
| ≥ 35 % | Functional red `#cd3c14` |
| Not evaluated | Grey `#ccc` |

**References**

- Boosted colour guidelines: https://boosted.orange.com/docs/5.1/guidelines/colors/
- Boosted getting started: https://boosted.orange.com/docs/5.3/getting-started/introduction
- OUDS Web: https://web.unified-design-system.orange.com/orange/docs/1.4/foundation/themes
- ODS Charts colours: https://charts.unified-design-system.orange.com/0.5/colors

---

## Demo story (10 minutes or more)

| Time | Beat | What the jury sees |
|---|---|---|
| 0:00–0:45 | Hook | "This site is green on every KPI. Yet N customers here are suffering, and none of them complained." |
| 0:45–1:45 | The engine | Six datasets joined, join rates and data quality panel, the three scores with their formulas and the global score, grey for not evaluated. |
| 1:45–3:00 | National view | Heartbeat timeline plays 12 months with Ramadan and match tags, then the 4-week forecast band. Drill down governorate → delegation → site → customers. |
| 3:00–4:00 | The blind spot | Green-but-angry quadrant → the hero site → silent-sufferer count and "the customer was right" figures → triage split: network, device or customer side. |
| 4:00–5:30 | Agent explains | Type "Pourquoi Kasserine est rouge ?" in French. The answer comes in English with the tool trace and a proof card. Then "Why is customer C-48213 likely to leave?" → the customer scorecard opens with score, promise gap, triage verdict and churn reasons. |
| 5:30–7:00 | Digital twin | Apply a fix on the hero site → "this fix helps N of the M unhappy customers here"; customers below 65 and TND at risk drop, shown as a range and labelled hypothesis. Approve → the action lands in the plan as "to validate". |
| 7:00–8:00 | Fix-First in Dinars | The two displayed rules, the top-10 sites with recommended actions, then "Export high-value customers at churn risk in Sfax" → confirm → CSV. |
| 8:00–9:00 | The customer journey | Bad-Start Detector and Trajectory DNA: who starts badly, who is fading, and what preceded it. |
| 9:00–9:40 | Trust | Model page: split by time, test-period metrics, predicted vs observed. The agent refuses to give a certain churn figure for January. |
| 9:40–10:00 | Close | "X customers and Y TND per month at stake, and a tested fix for each." |

One person drives, one narrates. Keep a cached run of every prompt in case the API or the network fails.

---

## Open decisions

**Settled**

- **Join keys:** identified (Part C). Match rates still to be measured on the full files.
- **Churn definition:** mobile line inactive that month; Maxbox suspended that month.
- **Device field:** present in SmartCare (`device_brand`, `device_model`).
- **Gemini reachability:** the endpoint answers from the EC2 workspace.
- **Score formulas:** written in Part F; thresholds still to calibrate on the full files.
- **Task numbering:** T1 churn, T2 typology, T3 contact reason, T4 segmentation, as the bucket stands since 13 December 16:13.
- **Larger and GPU workspaces:** both are offered in the team's account (Part G). Launching them is a team decision, not a request to the organisers.
- **Codebase:** new repository `anascherif/odc_hackathon`, starting clean and porting named pieces from `reference/`.

**Still open**

- **LLM permission:** confirm that sending aggregates and pseudonymised IDs to the Gemini API is allowed. The organisers' guide documents only Bedrock.
- **vCPU quota:** how many vCPUs the team may run at once, and whether the `t3.medium` must be stopped to launch a larger workspace.
- **S3 bandwidth cap:** who set the 33 MB/s limit on the workspace, and whether it must be kept.
- **Data off the workspace:** may aggregated extracts be copied to a laptop for the demo, or must the app run on EC2?
- **Delegation referential:** the brief says the organisers provide it. Ask for it.
- **Hub submissions:** whether the number of submissions per task is limited.
- **KPI threshold dictionary:** ask for the good / degraded / bad thresholds the brief refers to.
- **Offer → speed and price table:** needed for the promise gap and for Maxbox value.
- **Date overlap:** daily KPIs appear to reach 10 December (first and last rows only). Confirm there are no missing days (Gate B).
- **QoS and churn:** does home-site QoS improve the churn model on the test month (Gate A)?
- **Answer language:** the brief and its example answers are in French. Decide whether the agent answers in English only or in the language of the question.
- **Jury guidance:** confirm the "marketing data → QoS → QoE" chain with the jury member who mentioned it.
- **Fix costs:** default values per action for the dinar ranking.
- **Hero site:** chosen from the real data during the build, with a fallback hook ready.
