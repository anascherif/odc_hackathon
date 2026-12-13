# User workflow

Who uses NetVision, what they come to do, and the steps they take. Each workflow names the screen, the data behind it and the brief item it covers. Screens are described in `architecture.md`, section 7; visual rules are in `design.md`.

## The users

| User | Comes to | Leaves with |
|---|---|---|
| Marketing analyst | Find which customers to contact and with what offer | An exported target list |
| Customer care agent | Understand one customer before or during a call | A verdict and an action for that customer |
| Radio engineer | Find where the network hurts customers and test a fix | A simulated fix, sent for validation |
| Network director | Decide what to fix first | A signed-off top-10 list |
| Jury member | Check that the numbers can be trusted | Formulas, test scores, a trace |

All of them can do everything by clicking, or by asking the agent. The agent drawer is on every screen.

## Things that are true on every screen

- **Filters** sit under the top bar and apply everywhere: period (day, week, month), product line (mobile, Maxbox), offer, segment, usage, governorate.
- **Breadcrumb** shows the current scope: National › Governorate › Delegation › Site › Customer. Each level is a link back.
- **Every figure can be clicked** to open its proof card: source table, filters, formula, thresholds, period, row count.
- **Grey means not evaluated.** It is never counted in an average and never shown as green.
- **Mobile figures are rates**, because mobile is a sample. Maxbox figures can be totals.
- **Anything that changes or exports something asks for confirmation** with a preview first.
- **A "Mock data" badge** is shown in the top bar whenever the app is not on real data.

---

## Workflow 1 — See where experience is degraded (radio engineer, director)

Screen: **Zones and segments**. Brief: Output 2, Deliverable 2.

1. The map opens on Tunisia. Each governorate is coloured by the share of measured customers below 65.
2. Choose a layer if needed: customer QoE, site network score, churn risk, complaints, technologies.
3. Click a governorate. The map zooms in and shows its delegations; the side panel opens.
4. Read the side panel: customers evaluated and impacted, mean score, trend against the previous period, degraded KPIs, probable network cause, recurrence, period and source.
5. Click a delegation, then a site. The panel lists the site's worst usages and its "why critical" bullets.
6. Click **See customers**. A list of pseudonymised customers on that site opens, ranked by priority.
7. Click a customer to open the scorecard (workflow 3).

Variations:
- **Compare.** Pin the current zone, select a second one (or a second period), and read the two panels side by side.
- **Save view.** Save zoom, filters and selection under a name, after confirmation.
- **Blind spots.** Open the quadrant: sites plotted by network score against customer pain. Click a point in "green but angry" to jump to that site.

## Workflow 2 — Watch the year and what is coming (director)

Screen: **Executive view**. Brief: Outputs 3, 4 and 6.

1. Read the usage tiles: score out of 100 per usage, grid label, change against the previous period, share below 65, coverage.
2. Read the product line × usage matrix to find the degraded combinations. A usage that is not observed for a line shows "n.e.".
3. Press play on the timeline. The national score runs over the year with event tags; the map follows.
4. Read the band after the last observed day: the 4-week forecast with its range.
5. Click an event tag to open its before / after panel. The gap is labelled "associated with the event".
6. Read the predictive tiles: predicted complaint rate, repeat rate and churn, each next to the observed value and the model's test score.
7. Read the action plan table: zones ranked by the displayed rule, proposed action, status.

## Workflow 3 — Understand one customer (customer care, marketing)

Screen: **Customers**. Brief: Output 1, Objectives 2, 5 and 6.

1. Type a customer reference in the search box (or arrive from a site's customer list).
2. The scorecard opens:
   - Global score, grid label and state (measured, partial, not evaluated).
   - The three parts with their weights: behaviour 0.4, QoS 0.2, QoE 0.4.
   - QoE per usage, each with its dimensions and the counts behind them.
   - Promise gap: what was sold against what was received.
   - Triage verdict (network, device, customer side or undetermined) with its evidence.
   - Churn risk and its top reasons, variable by variable.
   - Segment, trajectory profile, lifetime, new-customer flag.
   - Complaints, each with its "confirmed by measurement" label.
   - Priority in dinars, recommended action and its owner.
3. Click any part of the score to see how it was computed.
4. Take the action shown for the verdict:

| Verdict | Owner | Action |
|---|---|---|
| Network | Radio team | Open the site in the digital twin (workflow 5) |
| Device | Commercial | Device or box replacement offer, configuration help |
| Customer side | Customer care | Call back, adapted top-up or plan offer, Maxbox diagnostic visit |
| Undetermined | — | None proposed; the card says what data is missing |

## Workflow 4 — Build a target list (marketing analyst)

Screen: **Customers**, list tab. Brief: Objective 6, Deliverable 2 "Actions".

1. Set the filters: score range, verdict, segment, value, offer, zone, new-customer flag.
2. The list updates, ranked by the customer priority rule shown above the table: `value over 12 months × churn probability × (1 + gravity)`.
3. Or start from a ready-made list:
   - High-value customers with QoE below 65 and a "device" verdict.
   - Customers receiving less than half of their plan speed.
   - Customers whose global score fell by 15 points in a month.
   - New customers with a bad first month.
   - Silent sufferers: bad measured experience, no complaint in 3 months, high churn risk.
4. Click **Export**. A preview shows the row count, the filters and the first rows.
5. Confirm. The CSV downloads and the export is written to the audit log.

## Workflow 5 — Test a fix before touching the network (radio engineer)

Screen: **Priorities**, twin panel. Brief: M9.

1. Open a degraded site (from the map, the priority list or a customer card).
2. Read its current state: customers below 65, probable cause, recurrence, the split of triage verdicts.
3. Pick a fix from the catalog: load rebalancing, neighbour optimisation, tilt, add band, add sector. The engine's recommended fix is preselected.
4. Adjust the fix cost if needed (costs are editable assumptions).
5. Press **Simulate**. The panel shows before and after, each as a range:
   - Customers below 65, and how many of the unhappy customers this fix can help (those with a network verdict).
   - Expected churners and dinars at risk, when the churn link passed its test; otherwise the value of the customers brought above 65.
   - Payback against the fix cost.
6. Every result carries the label "simulation, hypothesis".
7. Press **Create action**. A preview shows the site, the fix, the expected effect and the owner.
8. Confirm. The action enters the plan with the status "to validate".

## Workflow 6 — Decide what to fix first (director)

Screen: **Priorities**. Brief: M10, Output 3.

1. Read the two displayed rules: the customer rule and the site rule `P = N × G × (1 + Rec)`.
2. Read the top-10 sites: customers below 65, gravity, recurrence, probable cause, recommended action.
3. Switch to the dinar view to rank by value at stake.
4. Open any row to see its customers or to simulate its fix.
5. Move actions through their statuses: to validate → in progress → done. A person validates; the app never does.

## Workflow 7 — Follow complaints and silent pain (customer care lead)

Screen: **Irritants and impacts**. Brief: Objectives 1, 3 and 4, M5.

1. Read complaint volumes by family (technical, commercial, termination) and the rate per 1,000 customers.
2. Read the multi-complainers (3 or more contacts of the same type in a month) and the unresolved (same typology two months running).
3. Read "the customer was right": technical complaints confirmed, not confirmed or not measurable against the 7 days before.
4. Read the silent sufferers count and switch on its map layer.
5. Open the journey tab:
   - **Bad starts:** new customers whose first weeks went wrong, with the reason.
   - **Trajectories:** the named profiles, their sizes, and customers whose pattern broke, with the month of the break.

## Workflow 8 — Ask the agent (everyone)

Available on every screen. Brief: Deliverable 3.

**Explain**
1. Type a question, in English or French: "Pourquoi Kasserine est rouge ?"
2. The agent answers in English with figures.
3. Under the answer, the trace lists each tool called, its filters and the number of rows.
4. Click a figure to open its proof card.

**Act**
1. Type an instruction: "Export high-value customers at churn risk in Sfax."
2. The agent sets the filters, and the map and list move to match.
3. A preview appears with an **Approve** button.
4. Press Approve. The file downloads; the audit log records it.

**Validate**
1. Ask a business question: "How many Maxbox customers in Sousse are below 65 this week?"
2. The agent answers from a tool result and shows its proof.
3. Ask for a certainty: "What exactly will churn be in January?" The agent declines to give a single figure and gives a range with the model's test-period error.

What the agent will not do: act without approval, give a number that did not come from a tool, read complaint text, or state a cause where the data shows an association.

## Workflow 9 — Check the numbers (jury)

Screen: **Trust**. Brief: M1 and the rules on traceability.

1. **Data quality:** volumes, missing values, duplicates, and the match rate of every join in both directions.
2. **Formulas:** each score formula with its weights and the threshold table. Thresholds proposed by the team are marked as such.
3. **Models:** for each model, the split dates, the test-period score, the calibration curve and the features used.
4. **Audit:** every confirmed export and action, with time and content.

---

## Demo path

The ten-minute story in `plan.md` walks these workflows in this order: 9 (briefly, the engine) → 2 (timeline) → 1 (drill-down and quadrant) → 8 (agent explains) → 3 (scorecard) → 5 (twin) → 6 and 4 (priorities and export) → 7 (journeys) → 9 (trust).
