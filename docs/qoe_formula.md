# T3 · The QoE score

One score per customer, from 0 to 100. The hub reads it against churn in November on a hidden set of matched
customers (linear and rank correlation). This page describes the formula in `config/qoe_formula.yaml`
(public linear 0.6327) and the simpler level it is built on.

- Configuration (every term, threshold, weight and reason): `config/qoe_formula.yaml`
- Rebuild the file: see "Reproduce" at the end.
- Every step tried, including the ones that failed: `docs/findings.md`.

## Two levels

The second level contains the first. Nothing is trained: every term is a threshold or a rank on a measured quantity,
and every weight is written in the file.

| Level | Configuration | What it adds | Public linear |
|---|---|---|---|
| 1. session formula | `qoe_formula_f5.yaml` | completion of calls and sessions, timing of use; fixed thresholds and weights | 0.3038 |
| 2. Final: + BSS state | `qoe_formula.yaml` | the customer's October state, alone and crossed with November silence | 0.6327 |

## The formula

```
note(term)  = 100 at the "good" value or better, 0 at the "bad" value or worse, straight line in between
score       = sum(weight x note) / sum(weight)        over the terms measured for the customer
```

- A term is measured when the customer has at least 5 data sessions (data terms) or 3 calls (voice terms) in the
  session window. A term that is not measured gives its weight to the others. Nothing measured: neutral score, 50.
- "Position" terms take the customer's rank among the customers of the same product (0 to 100) in place of a fixed
  threshold, because the two products do not live on the same scale. When lower is better, the note is 100 − rank.
- A customer who cannot churn in November (mobile line already inactive in October, box not billed in October) is
  placed at the top of the scale: the score is read against November churn, which cannot happen to them.

## Terms and weights

60 terms, total weight 1,883. By block:

| Block | Weight | Share | Terms |
|---|---|---|---|
| Quality and use seen in session data | 176 | 9.3 % | outgoing calls failing on the customer's side (22) and in the network (18); calls ended by the network platform (26); connected hours and sessions that deliver something (13, 10); requests that get an answer (10); volume per connected hour (10); packet loss (5); session duration (3); staying on the same cells (3); days seen between first and last day (28); hours seen per day and share of days seen, mobile (14, 14) |
| Timing inside the window | 80 | 4.2 % | share of calls, outgoing calls and data sessions made in November (12, 18, 15); day of the first outgoing call (9); first day with data (18); days the box was seen (8) |
| October state crossed with November silence | 960 | 51.0 % | mobile, active in October and then: no completed call and no real data session in November (300), few such days (150), few days with a successful outgoing call (150), no outgoing call (60), few days with data (60), no call at all (40), nothing in November but back in December (100); Maxbox, billed in October and box only seen after the first December days (100) |
| October BSS state | 667 | 35.4 % | the customer's BSS row of October, read by rank within the product. Mobile (400): `cs_active` (90), `active_months_6` (45), `churn_events_so_far` (45), `incoming_contacts` (45), `incoming_messages` (45), `flag_30_lag3` (22), `flag_30_lag2` (22), `recharge_cv` (22), `total_recharge` (22), `churn_events_6` (16), `total_in` (13), `flag_30_lag4` (12), `total_contacts` (1). Maxbox (267): `data_cv` (45), `pdv_customers` (45), `ms_data` (22), `suspended_share` (12), `status_switches` (12), `churn_events_so_far` (12), `billed_months_6` (11), `suspended_months_6` (11), `ms_active` (10), `flag_30` (10), `churn_events_6` (9), `flag_fact_lag4` (8), `data_months_3` (8), `flag_fact_lag3` (8), `suspended_lag3` (8), `active_months_3` (8), `data_vs_max6` (7), `churn_lag3` (7), `total_usage_data_mean6` (7), `total_usage_data_lag1` (7) |

The weights of the BSS block come from each term's measured link with next-month churn on a September → October
rehearsal among customers able to churn; the larger the link, the larger the weight.

What the blocks say, plainly: network quality as the sessions measure it explains little of November churn
(level 1, 0.30). What explains it is whether the line is still in use, and the two large blocks read that from the
October state and from November's silence.

## Limits, stated plainly

- Most of the signal is "is this line still used", not "is the experience good". A score read against churn rewards
  that. The quality terms are kept and documented, with a small weight, because their link with churn is small.
- Maxbox is the weak side: fewer terms reach it and its customers are fewer.

## Reproduce

```bash
$PY -m models.qoe_formula.params                  # parameters per customer
$PY -m models.qoe_formula.score --name t3_final   # config/qoe_formula.yaml
```

The last command also writes the table `marts/qoe_formula_score.parquet`: one row per customer with the note of
every term and the final `score`.
