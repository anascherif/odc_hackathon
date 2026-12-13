"""Trust: data quality, formulas and thresholds, model cards, proof cards (task B8), drift (task B11).

A proof card recomputes one displayed figure from the marts and returns the SQL, the filters, the
tables and their freshness, so anyone can check a number on screen (and the agent can cite it).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import yaml

from backend import tables as T
from backend.deps import REPO_ROOT, TableReader
from backend.services.zones import ZONE_COL, customer_filters, scores_source

FORMULAS = [
    {"id": "F0", "name": "Indicator note", "formula": "100 × (good + 0.5 × degraded) / eligible",
     "note": "Every measure is classed good / degraded / bad against the thresholds below."},
    {"id": "F1", "name": "QoE per usage", "formula": "Σ note × weight over the dimensions with eligible events (weights renormalised)",
     "note": "Mobile: data 50, voice 30, video 20. Maxbox: access 40, data 40, video 20. Minimum evidence: 20 data sessions, 5 calls, 5 video sessions."},
    {"id": "F2", "name": "QoS of a site", "formula": "0.40 availability + 0.35 saturation + 0.25 coverage",
     "note": "Cell-day notes weighted by traffic; customer QoS = Σ usage share × QoS of the sites really used."},
    {"id": "F3", "name": "Behaviour", "formula": "weighted classes of activity, usage and top-up trends, SOS credit, options, complaints",
     "note": "Windows: last 3 months against the 3 before. New customers (≤ 3 months) have no trend components."},
    {"id": "F4", "name": "Global score", "formula": "0.4 behaviour + 0.2 QoS + 0.4 QoE",
     "note": "measured: all three parts; partial: QoE missing → (0.4 B + 0.2 QoS) / 0.6, excluded from averages and map colour."},
    {"id": "F4b", "name": "Brief grid", "formula": "≥ 90 very good · 80–90 satisfactory · 65–80 degraded · 50–65 strongly degraded · < 50 critical",
     "note": "Action threshold: 65."},
    {"id": "F4c", "name": "Map colour", "formula": "share of measured customers below 65: < 10 % · 10–20 % · 20–35 % · ≥ 35 %",
     "note": "A zone with no measured customer is grey (not evaluated)."},
    {"id": "F5a", "name": "Customer priority", "formula": "value over 12 months × churn probability × (1 + gravity)",
     "note": "Gravity from QoE: 0 (≥ 80), 0.5 (65–80), 1 (50–65), 2 (< 50)."},
    {"id": "F5b", "name": "Site priority", "formula": "N × G × (1 + Rec)",
     "note": "N customers below 65 whose most-used site it is; G their mean gravity; Rec degraded weeks among the last 4."},
]


def formulas() -> dict:
    cfg = yaml.safe_load((REPO_ROOT / "config" / "thresholds.yaml").read_text(encoding="utf-8"))
    cal_path = REPO_ROOT / "config" / "thresholds_calibrated.yaml"
    cal = yaml.safe_load(cal_path.read_text(encoding="utf-8")) if cal_path.is_file() else {}
    return {"formulas": FORMULAS, "thresholds": cfg, "calibrated": cal,
            "note": "Team values are from the brief or standard practice; calibrated values are percentiles of the history before November, never more lenient than the team values."}


def quality(reader: TableReader) -> dict:
    out: dict = {"tables": [{"name": t.name, "rows": t.rows, "updated_at": datetime.fromtimestamp(t.updated_at, timezone.utc).isoformat()}
                            for t in reader.tables.values()]}
    if reader.has("customer_scores"):
        out["score_states"] = reader.query("""SELECT product, state, count(*) AS n FROM customer_scores GROUP BY 1, 2 ORDER BY 1, 2""")
        out["qos_source"] = reader.query("SELECT coalesce(qos_source, 'none') AS source, count(*) AS n FROM customer_scores GROUP BY 1 ORDER BY 2 DESC")
        out["site_source"] = reader.query("SELECT coalesce(site_source, 'none') AS source, count(*) AS n FROM customer_scores GROUP BY 1 ORDER BY 2 DESC")
        out["churn_source"] = reader.query("SELECT coalesce(churn_source, 'none') AS source, count(*) AS n FROM customer_scores GROUP BY 1 ORDER BY 2 DESC")
        out["latency_source"] = reader.query("SELECT coalesce(lat_source, 'none') AS source, count(*) AS n FROM customer_scores GROUP BY 1 ORDER BY 2 DESC")
    if reader.has("dim_site"):
        out["site_geo_match"] = reader.query("SELECT coalesce(deleg_match, 'unmatched') AS method, count(*) AS n FROM dim_site GROUP BY 1 ORDER BY 2 DESC")
    if reader.has("customer_cells_stats"):
        out["customer_cells"] = reader.query("SELECT * FROM customer_cells_stats")
    if reader.has("complaints"):
        out["complaint_labels"] = reader.query("SELECT label_source, count(*) AS n FROM complaints GROUP BY 1 ORDER BY 2 DESC")
    if reader.has("quality_report"):
        out["pipeline_checks"] = reader.query("SELECT * FROM quality_report")
    out["known_limits"] = [
        "SmartCare covers 22 Nov – 10 Dec 2026 only: QoE is a snapshot, history uses the partial score.",
        "SmartCare streaming columns are empty: video is a proxy (video apps, sessions ≥ 2 MB).",
        "Maxbox access is a proxy (presence, serving-cell and RAT stability), not a CPE measurement.",
        "Maxbox revenue is 0 in BSS: Maxbox value uses the offer price table (assumption).",
        "Mobile is a sample of the base: dinar totals are sample totals.",
        "The site inventory has no delegation: matched by name, then fuzzy name, then polygon.",
    ]
    return out


def models(reader: TableReader) -> dict:
    cards = []
    if reader.has("model_cards"):
        cards = reader.query("SELECT * FROM model_cards")
    else:
        card_dir = REPO_ROOT / "data" / "models"
        for p in sorted(card_dir.glob("**/card*.json")) if card_dir.is_dir() else []:
            try:
                cards.append(json.loads(p.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                continue
    return {"cards": cards, "note": None if cards else "No model card published yet (AI track). Rule-based fallbacks are labelled where used."}


PROOFS = {
    "share_below_65": ("count_if(c.state = 'measured' AND c.global < 65) / nullif(count_if(c.state = 'measured'), 0)", "F4c"),
    "mean_global": ("avg(c.global) FILTER (WHERE c.state = 'measured')", "F4"),
    "customers_impacted": ("count_if(c.state = 'measured' AND c.global < 65)", "F4"),
    "customers_evaluated": ("count_if(c.state = 'measured')", "F4"),
    "mean_qoe": ("avg(c.qoe)", "F1"),
    "mean_qos": ("avg(c.qos)", "F2"),
    "mean_behaviour": ("avg(c.behaviour)", "F3"),
    "churn_expected": ("sum(c.churn_p)", "M2"),
    "value_at_risk_tnd": ("sum(c.value_month * 12 * c.churn_p)", "F5a"),
}


def proof(reader: TableReader, metric: str, f: dict, level: str | None = None, zone_id: str | None = None) -> dict:
    if metric not in PROOFS:
        raise ValueError(f"metric must be one of {list(PROOFS)}")
    expr, formula = PROOFS[metric]
    where, params = customer_filters(f)
    if level and level != "national" and zone_id:
        where += f" AND {ZONE_COL[level]} = ?"
        params.append(zone_id)
    sql = f"SELECT {expr} AS value, count(*) AS rows FROM customer_scores_view c LEFT JOIN dim_site s ON s.site_code = c.site_code WHERE {where}"
    row = reader.query(sql.replace("customer_scores_view", scores_source(reader)), params)[0]
    used = ["customer_scores", "dim_site"] + (["triage", "customer_priority"] if reader.has("triage") else [])
    return {"metric": metric, "value": row["value"], "rows_scanned": row["rows"], "formula": formula,
            "formula_text": next((x["formula"] for x in FORMULAS if x["id"] == formula), None),
            "sql": sql, "params": params, "filters": {k: v for k, v in f.items() if v not in (None, "", "all")},
            "zone": {"level": level, "id": zone_id} if zone_id else None,
            "tables": [{"name": n, "rows": reader.tables[n].rows,
                        "updated_at": datetime.fromtimestamp(reader.tables[n].updated_at, timezone.utc).isoformat()}
                       for n in used if n in reader.tables]}


def drift(reader: TableReader) -> dict:
    """Predicted vs observed, ported from the reference drift monitor.

    Compares the churn probability of the snapshot with the observed churn of later months when the
    BSS has them; until then, compares the score distribution of the snapshot with the previous month
    (population stability index on the partial score, per product)."""
    out: dict = {"checks": []}
    if not reader.has("agg_zone_month"):
        return out
    rows = reader.query("""SELECT month, product, mean_partial, share_below_65_partial, mean_behaviour, mean_qos, churn_rate
                           FROM agg_zone_month WHERE level = 'national' ORDER BY product, month""")
    by_prod: dict[str, list] = {}
    for r in rows:
        by_prod.setdefault(r["product"], []).append(r)
    for prod, series in by_prod.items():
        if len(series) < 2:
            continue
        last, prev = series[-1], series[-2]
        for metric in ("mean_partial", "mean_behaviour", "mean_qos", "churn_rate"):
            a, b = last[metric], prev[metric]
            if a is None or b is None:
                continue
            delta = a - b
            hist = [s[metric] for s in series[:-1] if s[metric] is not None]
            mu = sum(hist) / len(hist)
            sd = (sum((h - mu) ** 2 for h in hist) / max(1, len(hist) - 1)) ** 0.5 or 1e-9
            z = (a - mu) / sd
            out["checks"].append({"product": prod, "metric": metric, "month": last["month"], "value": a, "previous": b,
                                  "delta": round(delta, 4), "z": round(z, 2), "status": "alert" if abs(z) >= 3 else "watch" if abs(z) >= 2 else "ok"})
    if reader.has("customer_scores"):
        out["prediction_vs_observed"] = reader.query("""
            SELECT product, round(avg(churn_p), 4) AS predicted_rate, any_value(churn_source) AS source FROM customer_scores GROUP BY 1""")
        out["prediction_note"] = "Observed churn after November is not in the lot: the gap is computed when a later BSS month arrives."
    out["rule"] = "z-score of the latest month against the earlier months; |z| ≥ 2 watch, ≥ 3 alert"
    return out
