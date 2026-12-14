# T3 · The QoE score

One score per customer, from 0 to 100. The hub reads it against churn in November on a hidden set of matched
customers (linear and rank correlation). This page describes the file chosen as final on 14 December,
`t3_avg50.csv` (public linear 0.6962), and the simpler levels it is built on.

- Configuration (every term, threshold, weight and reason): `config/qoe_formula.yaml`
- Rebuild the final file exactly: see "Reproduce" at the end.
- Every step tried, including the ones that failed: `docs/findings.md`.

## Four levels

Each level contains the one before. The first two train nothing.

| Level | Configuration | What it adds | Public linear |
|---|---|---|---|
| 1. SmartCare formula | `qoe_formula_f5.yaml` | completion of calls and sessions, timing of use; fixed thresholds and weights | 0.3038 |
| 2. + BSS state | `qoe_formula_h12.yaml` | the customer's October state crossed with November silence; still fixed weights, no model | 0.6327 |
| 3. + two trained models | `qoe_formula_h30.yaml` | T1 churn model on the October row; SmartCare signature of the inactive state | 0.6875 |
| 4. Final | `qoe_formula.yaml` | level 3 averaged, half and half, with one model trained on both sources | 0.6962 |

If the jury wants a formula with no trained model, level 2 is the one to read: every term is a threshold on a
measured quantity and every weight is written in the file.

## The formula (levels 1 to 3)

```
note(term)  = 100 at the "good" value or better, 0 at the "bad" value or worse, straight line in between
score       = sum(weight x note) / sum(weight)        over the terms measured for the customer
```

- A term is measured when the customer has at least 5 data sessions (data terms) or 3 calls (voice terms) in the
  SmartCare window. A term that is not measured gives its weight to the others. Nothing measured: neutral score, 50.
- Shares are read with caution when attempts are few:
  `share used = (failures + 20 x average share of the product) / (attempts + 20)`.
- "Position" terms take the customer's rank among the customers of the same product (0 to 100) in place of a fixed
  threshold, because the two products do not live on the same scale.
- A customer who cannot churn in November (mobile line already inactive in October, box not billed in October) is
  placed at the top of the scale: the score is read against November churn, which cannot happen to them.
- Maxbox scores are spread 1.5 times wider around their mean and set 10 points below mobile, as measured on the
  labelled rehearsal described below.

## Terms and weights of level 3

Total weight 3,046. By block:

| Block | Weight | Share | Terms |
|---|---|---|---|
| Quality and use seen in SmartCare | 176 | 5.8 % | outgoing calls failing on the customer's side (22) and in the network (18); calls ended by the network platform (26); connected hours and sessions that deliver something (13, 10); requests that get an answer (10); volume per connected hour (10); packet loss (5); session duration (3); staying on the same cells (3); days seen between first and last day (28); hours seen per day and share of days seen, mobile (14, 14) |
| Timing inside the window | 80 | 2.6 % | share of calls, outgoing calls and data sessions made in November (12, 18, 15); day of the first outgoing call (9); first day with data (18); days the box was seen (8) |
| October state crossed with November silence | 960 | 31.5 % | mobile, active in October and then: no completed call and no real data session in November (300), few such days (150), few days with a successful outgoing call (150), no outgoing call (60), few days with data (60), no call at all (40), nothing in November but back in December (100); Maxbox, billed in October and box only seen after the first December days (100) |
| Contacts in November, Maxbox | 230 | 7.6 % | a cancellation contact (150); contacts that are not technical (80) |
| T1 churn model | 600 | 19.7 % | the T1 panel model applied to the October row: note = 100 x (1 - p^(1/4)), p = probability of churning in November |
| SmartCare signature of the inactive state | 1,000 | 32.8 % | a classifier on SmartCare parameters only, trained to tell lines whose October state is known to be inactive from active ones; note = 100 x (1 - signature) |

What the blocks say, plainly: network quality as SmartCare measures it explains little of November churn (level 1,
0.30). What explains it is whether the line is still in use, and the three large blocks are three ways of reading
that: fixed rules, the churn model on BSS, and a learnt pattern on SmartCare.

## The second half of the final score

`models/qoe_formula/joint.py` trains one model per product on both sources together, on a complete labelled
rehearsal one month earlier:

- the customers of the T3 list are the T1 training customers, so for each we know the BSS state at the end of
  September, the SmartCare records, and whether they churned in October;
- inputs: 181 BSS columns of the row, the T1 churn score, 109 SmartCare parameters, and counts of customer-service
  contacts during the month in question;
- it is then applied one month later (October row, churn in November). Every customer is scored only by models that
  never saw that customer, since the rehearsal customers and the scored customers are the same people;
- note = 100 x (1 - risk^(1/4)), with the same Maxbox alignment as the formula.

Nothing in this half was chosen on the hub. Alone it scores 0.6719 to 0.6742 in public.

```
final score = 0.5 x formula score (level 3) + 0.5 x joint-model score
```

## Checks

Rehearsal, scored the way the hub scores (churners matched one to one with non-churners of the same product, offer,
tenure band and traffic bands; 61,024 customers able to churn and seen in SmartCare, 827 churned in October; linear
correlation on out-of-fold predictions, mean of 20 matchings):

| Score | All | Mobile | Maxbox |
|---|---|---|---|
| T1 churn score alone | 0.596 | 0.646 | 0.404 |
| Churn score + SmartCare signature, fixed weights (stand-in for the formula) | 0.632 | 0.689 | 0.410 |
| Joint model | 0.639 | 0.690 | 0.468 |
| Half and half | 0.646 | 0.698 | 0.462 |

The share of one half is the top of a flat curve (0.642 at one quarter, 0.645 at three quarters).

Public scores of the files around the final: `t3_avg35` 0.6983, `t3_avg50` 0.6962, `t3_h32` 0.6948. One public
score moves by about 0.02 by chance, so these three are equal; the half-and-half file was chosen because it leans
least on the half whose weights were adjusted across hub uploads.

## Limits, stated plainly

- Most of the signal is "is this line still used", not "is the experience good". A score read against churn rewards
  that. The quality terms are kept and documented, with a small weight, because their link with churn is small.
- Levels 3 and 4 contain trained models. The organisers' message of 14 December allows every source and method;
  level 2 remains available as the formula with no model.
- The weights of level 3 were adjusted with public scores (about thirty uploads). The joint model and the share of
  each half were not.
- In the rehearsal SmartCare is seen one to two months after the churn month; in the real task, during and just
  after it. The patterns of a line that stopped are the same kind, only fresher.
- Maxbox is the weak side (0.40 to 0.47 on the rehearsal against 0.65 to 0.70 for mobile).

## Reproduce

```bash
$PY -m models.qoe_formula.params          # parameters per customer
$PY -m models.churn.predict               # T1 panel model on the October row
$PY -m models.qoe_formula.signature       # SmartCare signature of the inactive state
$PY -m models.qoe_formula.joint           # joint model -> features/qoe_joint2.parquet
$PY -m models.qoe_formula.score --name t3_final   # config/qoe_formula.yaml -> identical to t3_avg50.csv
```

The last command also writes the table `marts/qoe_formula_score.parquet`: one row per customer with the note of
every term, `formula_score`, `joint_score` and the final `score`.
