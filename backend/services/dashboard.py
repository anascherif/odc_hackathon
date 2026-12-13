"""Dashboard tiles, heartbeat timeline, KPI blind-spot quadrant, insights and compare (task B4).

Every figure is computed from the marts at request time with the active filters, and each block
names the tables and the rule it used so the proof card can reproduce it.
"""

from __future__ import annotations

from backend import tables as T
from backend.deps import TableReader
from backend.services.zones import SNAPSHOT_NOTE, customer_filters, scores_source, zone_name, zone_panel

COMPLAINT_WINDOW = ("2026-09-01", "2026-11-30")  # "last 3 months" at the snapshot
EVENTS = [  # tagged on the timeline; dates are public calendar facts, the effect is only observed
    {"id": "ramadan", "label": "Ramadan", "start": "2026-02-18", "end": "2026-03-19"},
    {"id": "eid_fitr", "label": "Eid al-Fitr", "start": "2026-03-20", "end": "2026-03-22"},
    {"id": "eid_adha", "label": "Eid al-Adha", "start": "2026-05-27", "end": "2026-05-29"},
    {"id": "summer", "label": "Summer season", "start": "2026-07-01", "end": "2026-08-31"},
    {"id": "smartcare", "label": "SmartCare window (QoE measured)", "start": "2026-11-22", "end": "2026-12-10"},
]


def _src(reader: TableReader) -> str:
    return f"{scores_source(reader)} c LEFT JOIN dim_site s ON s.site_code = c.site_code"


def dashboard(reader: TableReader, f: dict) -> dict:
    where, params = customer_filters(f)
    src = _src(reader)
    tiles = reader.query(f"""
        SELECT count(*) AS customers, count_if(c.state = 'measured') AS measured, count_if(c.state = 'partial') AS partial,
               count_if(c.state = 'not_evaluated') AS not_evaluated,
               round(avg(c.global) FILTER (WHERE c.state = 'measured'), 1) AS mean_global,
               count_if(c.state = 'measured' AND c.global < {T.ACTION_THRESHOLD}) AS below_65,
               round(avg(c.qoe), 1) AS mean_qoe, round(avg(c.qos), 1) AS mean_qos, round(avg(c.behaviour), 1) AS mean_behaviour,
               round(sum(c.churn_p), 0) AS churn_expected,
               round(sum(c.value_month * 12 * c.churn_p), 0) AS value_at_risk_tnd,
               count_if(c.state = 'measured' AND c.global < {T.ACTION_THRESHOLD} AND coalesce(c.complaints_3m, 0) = 0) AS silent_below_65,
               count_if(coalesce(c.complaints_3m, 0) > 0) AS complainers_3m
        FROM {src} WHERE {where}""", params)[0]
    m = tiles["measured"]
    tiles["share_below_65"] = round(tiles["below_65"] / m, 4) if m else None
    tiles["coverage"] = round(m / tiles["customers"], 3) if tiles["customers"] else None
    grid = reader.query(f"""SELECT c.grid_label AS id, count(*) AS n FROM {src} WHERE {where} AND c.state = 'measured' GROUP BY 1""", params)
    order = {key: i for i, (_, key, _) in enumerate(T.GRID)}
    grid.sort(key=lambda g: order.get(g["id"], 99))
    by_product = reader.query(f"""
        SELECT c.product, count(*) AS customers, count_if(c.state = 'measured') AS measured,
               round(avg(c.global) FILTER (WHERE c.state = 'measured'), 1) AS mean_global,
               round(count_if(c.state = 'measured' AND c.global < {T.ACTION_THRESHOLD}) / nullif(count_if(c.state = 'measured'), 0), 4) AS share_below_65,
               round(avg(c.qoe), 1) AS mean_qoe, round(avg(c.qos), 1) AS mean_qos, round(avg(c.behaviour), 1) AS mean_behaviour
        FROM {src} WHERE {where} GROUP BY 1 ORDER BY 1""", params)
    verdicts = reader.query(f"""SELECT c.verdict, count(*) AS n FROM {src} WHERE {where} AND c.verdict IS NOT NULL GROUP BY 1 ORDER BY 2 DESC""", params)
    worst_govs = reader.query(f"""
        SELECT s.gov_id AS zone_id, count_if(c.state = 'measured') AS measured,
               round(count_if(c.state = 'measured' AND c.global < {T.ACTION_THRESHOLD}) / nullif(count_if(c.state = 'measured'), 0), 4) AS share_below_65
        FROM {src} WHERE {where} AND s.gov_id IS NOT NULL GROUP BY 1 HAVING count_if(c.state = 'measured') >= 30
        ORDER BY share_below_65 DESC LIMIT 5""", params)
    for g in worst_govs:
        g["zone_name"] = zone_name("governorate", g["zone_id"])
    sites_below = reader.scalar("""SELECT count(*) FROM (SELECT site_code, avg(qos) q FROM qos_site_day
                                   WHERE date >= (SELECT max(date) FROM qos_site_day) - INTERVAL 29 DAY GROUP BY 1) WHERE q < 65""") if reader.has("qos_site_day") else None
    ratio = round(tiles["silent_below_65"] / max(1, tiles["below_65"] - tiles["silent_below_65"]), 1) if tiles["below_65"] else None
    return {"tiles": {**tiles, "sites_below_65_30d": sites_below, "silent_per_complaining": ratio},
            "grid": grid, "by_product": by_product, "verdicts": verdicts, "worst_governorates": worst_govs,
            "period": {"value": "2026-11", "note": SNAPSHOT_NOTE}, "filters": {k: v for k, v in f.items() if v not in (None, "", "all")},
            "source": {"tables": ["customer_scores", "triage", "customer_priority", "dim_site"],
                       "rules": {"share_below_65": "measured customers with global < 65 / measured customers",
                                 "value_at_risk_tnd": "Σ value_month × 12 × churn_p",
                                 "silent_below_65": "measured, global < 65, no complaint in Sep–Nov"}}}


def timeline(reader: TableReader, level: str = "national", zone_id: str = "TN", product: str = "all") -> dict:
    months = reader.query("""SELECT month, customers, evaluated, mean_partial, share_below_65_partial, mean_behaviour, mean_qos, churn_rate,
                                    complaints_per_1000 FROM agg_zone_month WHERE level = ? AND zone_id = ? AND product = ? ORDER BY month""",
                          [level, zone_id, product]) if reader.has("agg_zone_month") else []
    weeks = reader.query("""SELECT period AS week, mean_qos, sites, sites_below_65, share_sites_below_65, main_cause, incident_minutes
                            FROM agg_zone_qos WHERE level = ? AND zone_id = ? AND period_type = 'week' ORDER BY period""",
                         [level, zone_id]) if reader.has("agg_zone_qos") else []
    days = reader.query("""SELECT period AS day, mean_qos, sites_below_65 FROM agg_zone_qos
                           WHERE level = ? AND zone_id = ? AND period_type = 'day' ORDER BY period""",
                        [level, zone_id]) if reader.has("agg_zone_qos") else []
    return {"level": level, "zone_id": zone_id, "zone_name": zone_name(level, zone_id, reader), "product": product,
            "months": months, "weeks": weeks, "days": days, "events": EVENTS,
            "forecast": None, "forecast_note": "The degradation forecast (M7) comes from the AI track; not available yet.",
            "notes": ["Monthly history uses the partial score (behaviour + QoS): QoE exists only for the SmartCare window.",
                      "Events are tagged, not learned: the gap is observed, not attributed."]}


def quadrant(reader: TableReader, f: dict, min_customers: int = 20) -> dict:
    """Sites by network health (QoS, last 30 KPI days) against customer pain (share of measured customers below 65)."""
    where, params = customer_filters(f)
    rows = reader.query(f"""
        WITH top AS (SELECT msisdn, site_code FROM customer_cells WHERE site_code IS NOT NULL
                     GROUP BY 1, 2 QUALIFY row_number() OVER (PARTITION BY msisdn ORDER BY sum(usage_share) DESC) = 1),
        q AS (SELECT site_code, round(avg(qos), 1) AS qos, mode(probable_cause) FILTER (WHERE probable_cause <> 'none') AS cause
              FROM qos_site_day WHERE date >= (SELECT max(date) FROM qos_site_day) - INTERVAL 29 DAY GROUP BY 1),
        p AS (SELECT t.site_code, count(*) AS measured, count_if(c.global < {T.ACTION_THRESHOLD}) AS below_65,
                     round(avg(c.qoe), 1) AS mean_qoe, round(avg(c.churn_p), 4) AS churn_rate,
                     round(1000.0 * sum(coalesce(c.complaints_3m, 0)) / count(*), 1) AS complaints_per_1000
              FROM {scores_source(reader)} c JOIN top t USING (msisdn) LEFT JOIN dim_site s ON s.site_code = t.site_code
              WHERE {where} AND c.state = 'measured' GROUP BY 1)
        SELECT p.*, round(p.below_65 / p.measured, 4) AS pain, q.qos, q.cause, ds.gov_name, ds.deleg_name, ds.ville
        FROM p JOIN q USING (site_code) LEFT JOIN dim_site ds USING (site_code)
        WHERE p.measured >= ?""", params + [min_customers])
    pains = sorted(r["pain"] for r in rows)
    pain_cut = pains[int(0.75 * len(pains))] if pains else None  # top quartile of pain = "angry"
    for r in rows:
        green, angry = r["qos"] >= T.ACTION_THRESHOLD, pain_cut is not None and r["pain"] >= pain_cut
        r["quadrant"] = ("green_angry" if green and angry else "red_angry" if angry else "red_calm" if not green else "green_calm")
    counts = {q: sum(1 for r in rows if r["quadrant"] == q) for q in ("green_angry", "red_angry", "red_calm", "green_calm")}
    ga = sorted((r for r in rows if r["quadrant"] == "green_angry"), key=lambda r: -r["below_65"])
    ra = sorted((r for r in rows if r["quadrant"] == "red_angry"), key=lambda r: -r["below_65"])
    hero = (ga or ra or [None])[0]
    return {"sites": rows, "counts": counts, "cuts": {"qos": T.ACTION_THRESHOLD, "pain": pain_cut},
            "hero": hero, "hero_rule": "green-but-angry site with the most customers below 65; else the worst red-and-angry site",
            "rule": f"x = site QoS over the last 30 KPI days (red below {T.ACTION_THRESHOLD}); y = share of the site's measured customers "
                    f"below 65 (angry = top quartile); sites with at least {min_customers} measured customers",
            "framing": "KPI blind spots"}


def silent_sufferers(reader: TableReader, f: dict, limit: int = 100) -> dict:
    where, params = customer_filters(f)
    src = _src(reader)
    churn_cut = reader.scalar(f"SELECT quantile_cont(c.churn_p, 2/3) FROM {src} WHERE {where} AND c.churn_p IS NOT NULL", params)
    rule = f"""c.state = 'measured' AND c.qoe < {T.ACTION_THRESHOLD} AND coalesce(c.complaints_3m, 0) = 0 AND c.churn_p >= ?"""
    n = reader.scalar(f"SELECT count(*) FROM {src} WHERE {where} AND {rule}", params + [churn_cut])
    complainers = reader.scalar(f"""SELECT count(*) FROM {src} WHERE {where} AND c.state = 'measured' AND c.qoe < {T.ACTION_THRESHOLD}
                                    AND coalesce(c.complaints_3m, 0) > 0""", params)
    by_gov = reader.query(f"""SELECT s.gov_id AS zone_id, count(*) AS n FROM {src} WHERE {where} AND {rule} AND s.gov_id IS NOT NULL
                              GROUP BY 1 ORDER BY 2 DESC""", params + [churn_cut])
    for g in by_gov:
        g["zone_name"] = zone_name("governorate", g["zone_id"])
    rows = reader.query(f"""SELECT c.customer_ref, c.product, c.offer_name, c.qoe, c.global, c.churn_p, c.priority_tnd, c.verdict, s.gov_name, s.deleg_name
                            FROM {src} WHERE {where} AND {rule} ORDER BY c.priority_tnd DESC NULLS LAST LIMIT ?""",
                        params + [churn_cut, limit])
    return {"count": n, "complaining_with_bad_qoe": complainers,
            "per_complaint": round(n / complainers, 1) if complainers else None,
            "headline": f"For every complaining customer with a bad measured experience, there are {round(n / complainers, 1) if complainers else '–'} silent sufferers.",
            "churn_cut": churn_cut, "by_governorate": by_gov, "rows": rows,
            "rule": "measured QoE < 65, no complaint in September–November, churn probability in the top third"}


def customer_was_right(reader: TableReader, f: dict) -> dict:
    """Each technical complaint against the measurement of the 7 days before it (pipeline ``complaint_check``)."""
    if not reader.has("complaint_check"):
        return {"totals": {}, "by_month": [], "confirmed_share": None, "evidence": [], "rule": "complaint_check not built"}
    where, params = customer_filters(f)
    src = f"complaint_check k JOIN {scores_source(reader)} c USING (msisdn) LEFT JOIN dim_site s ON s.site_code = c.site_code"
    rows = reader.query(f"SELECT k.month, k.label, count(*) AS n FROM {src} WHERE {where} GROUP BY 1, 2 ORDER BY 1, 2", params)
    evidence = reader.query(f"""SELECT e AS evidence, count(*) AS n FROM (
                                    SELECT unnest(string_split(k.evidence, '; ')) AS e FROM {src} WHERE {where} AND k.label = 'confirmed')
                                GROUP BY 1 ORDER BY 2 DESC""", params)
    totals: dict[str, int] = {}
    for r in rows:
        totals[r["label"]] = totals.get(r["label"], 0) + r["n"]
    measurable = totals.get("confirmed", 0) + totals.get("not_confirmed", 0)
    return {"totals": totals, "by_month": rows, "evidence": evidence,
            "confirmed_share": round(totals.get("confirmed", 0) / measurable, 4) if measurable else None,
            "rule": "technical complaint; in the 7 days before: a site day below 65, an incident, a site QoS drop of 5 points or more "
                    "against its previous 30 days, or QoE below 65 inside the SmartCare window → confirmed by measurement"}


def bad_starts(reader: TableReader, f: dict, limit: int = 100) -> dict:
    """New customers whose behaviour trails the median of healthy customers on the same offer at the same tenure."""
    where, params = customer_filters(f)
    rows = reader.query(f"""
        WITH later AS (SELECT msisdn, month FROM customer_history WHERE contract_status = 'a'),
        ref AS (SELECT b.product, h.offer_name, least(b.life_time, 6) AS tenure, median(b.behaviour) AS ref_behaviour, count(*) AS ref_n
                FROM behaviour_month b JOIN customer_history h USING (msisdn, month)
                JOIN later l ON l.msisdn = b.msisdn AND l.month = CASE WHEN b.month % 100 > 9 THEN b.month + 88 + 3 ELSE b.month + 3 END
                WHERE b.life_time <= 6 GROUP BY 1, 2, 3 HAVING count(*) >= 30),
        nb AS (SELECT c.*, s.gov_name, s.deleg_name FROM {scores_source(reader)} c LEFT JOIN dim_site s ON s.site_code = c.site_code
               WHERE {where} AND c.is_new)
        SELECT nb.customer_ref, nb.product, nb.offer_name, nb.life_time, nb.behaviour, round(r.ref_behaviour, 1) AS ref_behaviour,
               round(nb.behaviour - r.ref_behaviour, 1) AS gap, nb.qoe, nb.qos, nb.churn_p, nb.verdict, nb.gov_name, nb.deleg_name,
               CASE WHEN nb.qoe < {T.ACTION_THRESHOLD} THEN 'bad measured experience'
                    WHEN nb.qos < {T.ACTION_THRESHOLD} THEN 'site QoS below 65'
                    WHEN nb.complaints_3m > 0 THEN 'complained already'
                    ELSE 'low activity or top-ups' END AS reason
        FROM nb JOIN ref r ON r.product = nb.product AND r.offer_name = nb.offer_name AND r.tenure = least(nb.life_time, 6)
        WHERE nb.behaviour <= r.ref_behaviour - 20
        ORDER BY gap ASC""", params)
    new_total = reader.scalar(f"SELECT count(*) FROM {_src(reader)} WHERE {where} AND c.is_new", params)
    reasons: dict[str, int] = {}
    for r in rows:
        reasons[r["reason"]] = reasons.get(r["reason"], 0) + 1
    return {"count": len(rows), "new_customers": new_total, "reasons": reasons, "rows": rows[:limit],
            "rule": "new customer (≤ 3 months) with behaviour ≥ 20 points below the median of healthy customers (still active 3 months later) on the same offer at the same tenure"}


def complaints_insight(reader: TableReader, f: dict) -> dict:
    where, params = customer_filters(f)
    fam = reader.query(f"""SELECT k.month, k.family, count(*) AS n FROM complaints k JOIN {scores_source(reader)} c USING (msisdn)
                           LEFT JOIN dim_site s ON s.site_code = c.site_code WHERE {where} GROUP BY 1, 2 ORDER BY 1, 3 DESC""", params)
    src = reader.query("SELECT label_source, count(*) AS n FROM complaints GROUP BY 1 ORDER BY 2 DESC")
    return {"by_month_family": fam, "label_sources": src,
            "note": "Families come from the CRM label, then the task labels, then the contact-reason model, then keyword rules on the motif."}


def compare(reader: TableReader, a: tuple[str, str], b: tuple[str, str], f: dict) -> dict:
    pa, pb = zone_panel(reader, a[0], a[1], f), zone_panel(reader, b[0], b[1], f)
    keys = ["customers_evaluated", "customers_impacted", "share_below_65", "mean_score", "coverage", "churn_expected"]
    rows = [{"metric": k, "a": pa.get(k), "b": pb.get(k),
             "delta": (round(pa[k] - pb[k], 4) if isinstance(pa.get(k), (int, float)) and isinstance(pb.get(k), (int, float)) else None)}
            for k in keys]
    for part in ("qoe", "qos", "behaviour"):
        va, vb = pa["parts"][part], pb["parts"][part]
        rows.append({"metric": f"mean_{part}", "a": va, "b": vb, "delta": round(va - vb, 1) if va is not None and vb is not None else None})
    return {"a": {"level": a[0], "id": a[1], "name": pa["zone_name"], "why_critical": pa["why_critical"], "usages": pa["usages"]},
            "b": {"level": b[0], "id": b[1], "name": pb["zone_name"], "why_critical": pb["why_critical"], "usages": pb["usages"]},
            "rows": rows}
