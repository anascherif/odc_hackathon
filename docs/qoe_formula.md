# T3 · The QoE formula

One score per customer, from 0 (very bad experience) to 100 (very good), computed from SmartCare
measurements with fixed thresholds and fixed weights. No model is trained.

- Configuration (every threshold, weight and reason): `config/qoe_formula.yaml`
- Parameters per customer: `python -m models.qoe_formula.params`
- Score and submission file: `python -m models.qoe_formula.score`

Both commands read only the organisers' files and rebuild the uploaded file exactly.

## The formula

```
note(parameter) = 100                                   at the "good" value or better
                = 0                                     at the "bad" value or worse
                = straight line between the two         otherwise

QoE = sum(weight x note) / sum(weight)                  over the parameters measured for the customer
```

A parameter is measured when the customer has at least 5 data sessions (data parameters) or 3 calls
(voice parameters) in the observation window. A parameter that is not measured gives its weight to the
others. A customer with nothing measured gets the neutral score, 50.

Shares are read with caution when there are few attempts:

```
share used = (failures + 20 x average share of the product) / (attempts + 20)
```

so one failure in two calls does not weigh more than thirty failures in three hundred.

## Parameters and weights

| # | Parameter | What is measured | Good (100) | Bad (0) | Weight | Thresholds from |
|---|---|---|---|---|---|---|
| 1 | Outgoing calls that connect | Share of the customer's outgoing calls that did not connect | 5 % | 60 % | 30 | data |
| 2 | Data sessions that deliver something | Share of sessions that brought back less than 10 KB | 10 % | 60 % | 20 | data |
| 3 | Requests that get an answer | Share of sessions where more was sent than received | 5 % | 50 % | 20 | data |
| 4 | Packet loss | Mean downlink packet loss of the sessions | 0.02 % | 0.30 % | 8 | data |
| 5 | Download speed | Median throughput of sessions of 500 KB or more | 5,000 kbit/s | 1,000 kbit/s | 6 | organisers' dictionary |
| 6 | Response time of the network | Median round-trip time | 50 ms | 150 ms | 6 | brief |
| 7 | Calls not cut | Share of connected calls cut by the radio | 1.5 % | 3 % | 5 | organisers' dictionary |
| 8 | Time to ring | Median time before the called phone rings | 4,500 ms | 5,000 ms | 5 | organisers' dictionary |

Parameters 1 to 3 answer "does the service work at all" and carry 70 % of the weight.
Parameters 4 to 8 answer "how good is it when it works" and carry 30 %.
A Maxbox has no voice calls, so its score comes from parameters 2 to 6.

## Why these weights

**Success first, quality second.** This is the structure of ETSI TR 103 559 (best-practice scoring of mobile
network quality): the success ratio of a service carries half of its score, access time and quality share the
rest. A page that never loads matters more than a page that loads slowly.

**On this data, completion is what separates churners.** We measured each parameter on its own against
November churn, one at a time, through the hub's public score (the only place where November churn can be
seen). Results, for a parameter turned into a 0–100 position within the product, higher = better:

| Parameter | Linear correlation with staying |
|---|---|
| Failed outgoing calls | +0.118 |
| Sessions sending more than they receive | +0.109 |
| Near-empty sessions | +0.091 |
| Packet loss | +0.056 |
| Call setup failure (all calls) | +0.046 |
| Page response time | −0.023 |
| Home-site network score (radio KPIs and incidents) | −0.028 |
| Call drop rate | −0.040 |
| Retransmission | −0.047 |
| Stalls | −0.056 |
| Round-trip time | −0.070 |
| Throughput | −0.076 |

Customers who left in November were not the customers with the slowest network. At equal product, offer,
tenure and traffic, their throughput and latency were no worse than those of customers who stayed. What they
had more of is calls that do not connect and sessions that open and bring nothing back.

**Quality parameters stay in the score, in their natural direction, at a small weight.** A slower network is
never scored as better. Their thresholds are the organisers' and the brief's, not ours, and most customers
pass them, which is itself a finding: on the official thresholds, radio quality is good for most customers
and does not tell churners apart.

## What the score says to each team

- **Customer care**: a low score with low notes on parameters 1 to 3 is a line that does not work for the
  customer, whatever the radio shows. These are the customers to call first.
- **Network**: notes 4 to 8 are the radio part. A site whose customers are low on these and fine on 1 to 3 has
  a quality problem; the reverse points away from the radio (credit, barring, device, configuration).
- **Marketing**: the completion parameters are partly commercial. A prepaid line without credit fails its
  outgoing calls; a suspended box opens sessions that return nothing. The score therefore sees the customer's
  experience of the service as a whole, not only of the radio. This is stated, not hidden: it is the part of
  the experience that precedes churn.

## Results

| Version | Linear (Pearson) | Rank (Spearman) | Note |
|---|---|---|---|
| v1: table above, evidence from 20 sessions or 5 calls, shares as measured | 0.1485 | 0.1463 | |
| **v2: cautious shares, evidence from 5 sessions or 3 calls** | **0.1458** | **0.1549** | selected as final |
| v2 turned into a position within product and usage band | 0.1168 | 0.1247 | rejected |

Public part of the hub (30 % of the hidden set). v2 is the version in the repository.

## Limits, stated plainly

- **How the weights were informed.** November churn is not in our data. The direction and rough size of each
  parameter's link with churn come from single-parameter uploads to the hub, listed in `docs/findings.md`.
  The weights are round numbers set once from that reading and from the ETSI structure; they were not
  optimised. The private 70 % of the hidden set has not been seen.
- **Small effects.** The best single parameter correlates at 0.12 and the formula at 0.15. Experience measured
  on the network explains a small part of churn. This is consistent with our churn model, where the network
  history of the home site adds nothing to the prediction.
- **Coverage.** 50 % of the 109,465 customers have enough SmartCare evidence to be scored from measurements
  (Maxbox 76 %, mobile 44 %). The others get the neutral score.
- **Window.** Data sessions exist from 22 November to 10 December and calls from 12 November to 9 December.
  For a customer who churned in November, part of what is measured comes after the churn month.
