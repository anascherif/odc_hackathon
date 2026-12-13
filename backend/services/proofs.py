"""Proof card behind a figure: what it counts, from which table, with which filters, over how many rows."""
from ..deps import DATA_MODE, config, query_one
from .common import Filters

M = "state = 'measured'"
GRID = "Grid: ≥ 90 very good · ≥ 80 satisfactory · ≥ 65 degraded · ≥ 50 strongly degraded · < 50 critical."

# metric -> (label, SQL aggregate over customer_scores, formula shown, unit, rows counted, note)
METRICS = {
    "share_below_65": ("Measured customers below 65",
                       f"round(100.0 * count(*) FILTER (WHERE {M} AND global < 65) / nullif(count(*) FILTER (WHERE {M}), 0), 1)",
                       "100 × customers with global < 65 / measured customers", "%", f"count(*) FILTER (WHERE {M})",
                       "Partial and not-evaluated customers are left out of the denominator."),
    "below_65": ("Customers below 65 (impacted)", f"count(*) FILTER (WHERE {M} AND global < 65)",
                 "count of measured customers with global < 65", "", f"count(*) FILTER (WHERE {M})", GRID),
    "measured": ("Customers evaluated", f"count(*) FILTER (WHERE {M})",
                 "count of customers with a measured QoE (state = measured)", "", "count(*)",
                 "A customer without QoE in the window is partial: never averaged, never shown green."),
    "not_evaluated": ("Customers not evaluated", f"count(*) FILTER (WHERE NOT {M})",
                      "count of customers whose QoE was not measured", "", "count(*)", "Shown grey everywhere."),
    "mean_score": ("Mean global score", f"round(avg(global) FILTER (WHERE {M}), 1)",
                   "mean of global = 0.4 × behaviour + 0.2 × QoS + 0.4 × QoE, measured customers only", "/100",
                   f"count(*) FILTER (WHERE {M})", GRID),
    "qoe": ("Mean QoE", f"round(avg(qoe) FILTER (WHERE {M}), 1)",
            "mean QoE; QoE = weighted usage notes, note = 100 × (good + 0.5 × degraded) / eligible", "/100",
            f"count(*) FILTER (WHERE {M})", "Usage weights: mobile data .5 voice .3 video .2; Maxbox access .4 data .4 video .2."),
    "qos": ("Mean QoS", "round(avg(qos), 1)", "mean of the home-site network score: 0.40 availability + 0.35 saturation + 0.25 coverage",
            "/100", "count(qos)", "Site QoS weights are a team proposal (Trust › Formulas)."),
    "behaviour": ("Mean behaviour", "round(avg(behaviour), 1)", "mean behaviour score: usage, recharges, stability",
                  "/100", "count(behaviour)", ""),
    "coverage": ("Coverage", f"round(100.0 * count(*) FILTER (WHERE {M}) / nullif(count(*), 0), 1)",
                 "100 × measured customers / customers", "%", "count(*)", ""),
    "value_at_risk": ("Value at risk", "round(sum(priority_tnd), 0)",
                      "Σ value over 12 months × churn probability × (1 + gravity)", "TND", "count(priority_tnd)",
                      "Gravity from QoE: ≥ 80 → 0 · ≥ 65 → 0.5 · ≥ 50 → 1 · < 50 → 2."),
    "churn_expected": ("Expected churners", "round(sum(churn_p), 0)", "Σ churn probability over the customers in scope",
                       "", "count(churn_p)", "An expected count, not a list of names."),
}


def proof(metric: str, f: Filters):
    if metric not in METRICS:
        return None
    label, agg, formula, unit, rows, note = METRICS[metric]
    where, params = f.where()
    r = query_one(f"SELECT {agg} AS value, {rows} AS rows FROM customer_scores WHERE {where}", params)
    return {
        "metric": metric, "label": label, "value": r["value"], "unit": unit, "formula": formula,
        "source": "customer_scores" + (" (mock)" if DATA_MODE != "real" else ""),
        "filters": {k: v for k, v in f.as_dict().items() if v not in (None, "")},
        "rows": r["rows"], "note": note,
        "thresholds_source": "config/thresholds.yaml" if config("thresholds") else None,
    }
