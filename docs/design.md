# Design

Visual and interaction rules for the NetVision interface. The goal is an app that looks like an Orange internal tool and matches the mock-ups in the brief: white page, black top bar, one orange primary button.

## 1. Principles

1. **Black and white first.** Orange is a highlight, used for one primary action per screen, the active tab and the selected zone.
2. **Colour carries meaning.** Green, yellow, orange and red are reserved for score levels. They are never decoration.
3. **Grey is honest.** "Not evaluated" is grey everywhere and is never mixed into an average.
4. **Every number can be opened.** A figure is a link to its proof card.
5. **Flat and square.** No gradients, no shadows, square corners, as in Boosted.
6. **English only.** Labels, tooltips, agent answers.

## 2. Foundation

**Framework.** Boosted 5.3 (Orange's Bootstrap build). Use its components before writing a custom one.

**Type.** `"Helvetica Neue", Helvetica, Arial, sans-serif`. The Orange Helvetica webfont is licensed for Orange brand use only, so the Arial fallback is the safe default.

| Use | Size | Weight |
|---|---|---|
| Page title | 1.5 rem | 700 |
| Panel title | 1.125 rem | 700 |
| Body | 0.875 rem | 400 |
| Large figure (tile) | 2 rem | 700 |
| Caption, source line | 0.75 rem | 400, grey `#666` |

**Spacing.** Bootstrap's scale. Panels use 16 px padding; tiles use 12 px.

**Theme.** Light. The map may use a light neutral base map so the bucket colours stay readable.

## 3. Colour

**Base tokens (Boosted)**

| Role | Token | Hex |
|---|---|---|
| Brand orange: primary button, active tab, selection | `$brand-orange` | `#ff7900` |
| Orange text on white | `$accessible-orange` | `#f16e00` |
| Top bar, text | `$black` | `#000` |
| Page background | `$white` | `#fff` |
| Information | `$functional-blue` | `#527edb` |
| Greys | `$gray-300` … `$gray-900` | `#eee`, `#ddd`, `#ccc`, `#999`, `#666`, `#333` |

**Score grid (the brief's five levels)** — used for score chips, matrix cells and tiles.

| Level | Range | Colour | Text on it |
|---|---|---|---|
| Very good | ≥ 90 | `#32c832` (functional green) | Black |
| Satisfactory | 80 to < 90 | `#50be87` (supporting green) | Black |
| Degraded | 65 to < 80 | `#fc0` (functional yellow) | Black |
| Strongly degraded | 50 to < 65 | `#ff7900` (brand orange) | Black |
| Critical | < 50 | `#cd3c14` (functional red) | White |
| Not evaluated | — | `#ccc` | Black |

**Map buckets (share of measured customers below 65)**

| Bucket | Colour |
|---|---|
| < 10 % | `#32c832` |
| 10–20 % | `#fc0` |
| 20–35 % | `#ff7900` |
| ≥ 35 % | `#cd3c14` |
| Not evaluated | `#ccc` |

**Triage verdicts** — neutral series colours, so they are not read as good or bad.

| Verdict | Colour |
|---|---|
| Network | `#4bb4e6` |
| Device | `#a885d8` |
| Customer side | `#ffb4e6` |
| Undetermined | `#ccc` |

**Chart series.** Orange's supporting colours in this order: `#4bb4e6`, `#50be87`, `#a885d8`, `#ffd200`, `#ffb4e6`. Observed values are a solid black line; predicted values are a dashed line with a light grey band for the range.

**Do not rely on colour alone.** Every score chip shows its number and label; every map zone has a tooltip with the figure.

## 4. Layout

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ NetVision   Executive · Zones · Customers · Priorities · Irritants · Trust │  black bar
│                                               [Mock data]   [search]  [Ask]│
├────────────────────────────────────────────────────────────────────────────┤
│ Period: [Day|Week|Month] ▾   Product ▾   Offer ▾   Segment ▾   Usage ▾     │  filter bar
├────────────────────────────────────────────────────────────────────────────┤
│ National › Kasserine › Sbeitla                                             │  breadcrumb
├───────────────────────────────────────────┬────────────────────────────────┤
│                                           │                                │
│   main area (map, table, tiles)           │   side panel (zone, site,      │
│                                           │   customer) — 420 px           │
│                                           │                                │
└───────────────────────────────────────────┴────────────────────────────────┘
                                                      agent drawer slides over
                                                      the side panel
```

- **Top bar.** Black, white text. The active tab has an orange underline. The **Ask** button opens the agent drawer.
- **Filter bar.** White, one row, always visible. Changing a filter updates every view.
- **Breadcrumb.** Always visible. Each level is clickable.
- **Side panel.** Opens on click of a zone, site or customer. Closing it returns to the full-width main area.
- **Minimum width.** 1280 px. The demo runs on a laptop and a projector; no mobile layout.

## 5. Components

**Score tile** (executive view)
- Usage name, large figure "/100", grid chip, change against the previous period with an arrow, share below 65, coverage line.
- A usage that is a proxy carries a small "proxy" tag.

**Score chip**
- Coloured square with the score and, where space allows, the grid label.
- State variants: measured (solid), partial (striped grey, label "partial"), not evaluated (grey, "n.e.").

**Map**
- Polygons filled by bucket, thin white borders, the selected zone outlined in black with a 2 px orange inner line.
- Hover tooltip: name, share below 65, customers impacted.
- Sites as circles sized by customers impacted, coloured by bucket. Sites that share coordinates are spread around their point.
- Legend bottom-left, layer switch top-right, both collapsible.

**Zone and site panel**
- Header: name, bucket chip, period and filters in grey.
- Four figures: customers evaluated, customers impacted, mean score, coverage.
- Trend against the previous period.
- "Why critical" bullets.
- Degraded KPIs, probable cause, recurrence ("3 weeks of 4").
- Buttons: See customers (secondary), Export (secondary), Create action (primary, orange).
- Source line at the bottom: tables and period.

**Customer card**
- Header: customer reference, product line, offer, segment, value segment.
- Global score chip with a three-segment bar: behaviour 0.4, QoS 0.2, QoE 0.4.
- QoE per usage as small rows; each expands to its dimensions and counts.
- Promise gap as a bar: received against sold.
- Verdict block: verdict chip, evidence lines, owner, action.
- Churn block: probability with its range label, top reasons as horizontal bars (direction shown by side, not colour).
- Timeline strip: behaviour and QoS by month; QoE only inside the SmartCare window, with a note.
- Complaints list with the "confirmed by measurement" tag.

**Tables** (target list, priority list, action plan)
- Boosted table, compact rows, sticky header, sortable columns.
- The rule used for ranking is written above the table.
- Row click opens the side panel. Numeric columns are right-aligned.

**Digital twin**
- Fix picker as radio cards; the recommended fix is marked.
- Before / after as paired bars, with the range drawn as a thin line.
- A grey banner across the result: "Simulation, hypothesis".
- Editable cost field with the label "assumption".

**Agent drawer**
- User message right-aligned on grey; answer left-aligned on white.
- Under each answer, a collapsed "Trace (n tools)" line. Open, it lists tool, filters, rows, time.
- Figures in the answer are underlined links to proof cards.
- A pending action appears as a bordered card with a preview and two buttons: Approve (orange), Cancel.
- When a recorded answer is replayed, a small "recorded" tag is shown.

**Proof card** (popover)
- Figure and its name, formula reference, source table, filters, period, row count, thresholds used.

**Timeline**
- Solid line for observed, dashed for forecast, grey band for the range, a dotted horizontal line at 65.
- Event tags above the line; clicking one opens the before / after panel.
- Play, pause and speed controls on the left.

**Quadrant**
- Scatter: network score on x, customer pain on y, lines at the thresholds.
- Quadrant names in the corners in grey. Points sized by customers impacted.

**Badges**
- "Mock data" (orange outline) in the top bar when not on real data.
- "Proxy", "Partial", "Hypothesis", "Team threshold", "Sample" (for mobile totals): grey outline, small caps.

## 6. States

| State | What the user sees |
|---|---|
| Loading | Boosted placeholder bars in the shape of the content; the map keeps its previous colours |
| Empty | One sentence saying why, and what to change (for example, "No customer matches these filters") |
| Not evaluated | Grey chip "n.e." with a tooltip naming the missing data |
| Error | A red-bordered alert with the failing request and a Retry button; the rest of the screen stays usable |
| LLM unreachable | The drawer says so and offers the recorded prompts |

## 7. Wording

- "Associated with", never "caused by". "Followed", never "led to".
- "Probable" before every verdict and cause.
- Forecasts and simulations are always given as a range.
- Scores are written "72/100". Shares are written "38 %". Dinars are written "12,400 TND".
- Customers are shown by reference (`C-004821`), never by hash.
- "Not evaluated" in full in panels, "n.e." in tight cells.
- Mobile counts are labelled "sample".

## 8. Charts

- One message per chart; the title states it.
- Axes start at zero for bars. Score axes run from 0 to 100.
- No 3D, no pie with more than four slices, no dual axes.
- Direct labels are preferred to a legend when there are four series or fewer.
- Every chart has a source line.

## 9. References

- Boosted colours: https://boosted.orange.com/docs/5.1/guidelines/colors/
- Boosted introduction: https://boosted.orange.com/docs/5.3/getting-started/introduction
- Orange chart colours: https://charts.unified-design-system.orange.com/0.5/colors
- The brief's mock-ups: `CX_PULSE_Cahier_des_charges.pdf`, section 7
