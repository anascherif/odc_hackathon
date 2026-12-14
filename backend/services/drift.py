"""Predicted against observed (B11): how far the network-score forecast (M8) was from what happened, per site.

Reads the M8 test weeks, `forecast_backtest_site` (site, date, lead, observed, p10, p50, p90). The alert follows
the reference drift rule (an absolute and a relative threshold, critical at twice either): here on the 0-100
network score, where 10 points is enough to move a site across a band of the brief's grid (65, 80, 90).
"""
from ..deps import available_tables, query, query_one
from .common import Filters

ABS_GAP = 10.0   # points of network score, mean absolute gap over the test days
PCT_GAP = 15.0   # % of the predicted value
TABLE = "m_forecast_backtest_site"
RULE = (f"Alert when the mean absolute gap between observed and predicted (P50) is at least {ABS_GAP:g} points "
        f"or {PCT_GAP:g} % of the prediction; critical at twice either.")


def drift(f: Filters, lead=None, alerts_only=False, limit=50):
    if TABLE not in available_tables():
        return {"available": False, "rule": RULE, "rows": [], "summary": None,
                "note": "forecast_backtest_site (M8 test weeks) is not loaded: no predicted-against-observed figures yet."}
    parts, params = ["b.observed IS NOT NULL", "b.p50 IS NOT NULL"], []
    for col, val in [("d.gov_id", f.gov), ("d.deleg_id", f.deleg), ("d.imada_id", f.imada),
                     ("d.region_id", f.region), ("d.district_id", f.district), ("b.site_code", f.site)]:
        if val:
            parts.append(f"{col} = ?"); params.append(val)
    if lead is not None:
        parts.append("b.lead = ?"); params.append(lead)
    where = " AND ".join(parts)
    per_site = f"""
        SELECT b.site_code, any_value(d.gouvernorat) AS gouvernorat, any_value(d.ville) AS ville,
               count(*) AS days, min(b.date)::DATE AS date_from, max(b.date)::DATE AS date_to,
               round(avg(b.observed), 1) AS observed, round(avg(b.p50), 1) AS predicted,
               round(avg(b.observed - b.p50), 1) AS gap,
               round(avg(abs(b.observed - b.p50)), 1) AS abs_gap,
               round(100 * avg(abs(b.observed - b.p50)) / nullif(abs(avg(b.p50)), 0), 1) AS pct_gap,
               round(100.0 * avg((b.observed BETWEEN b.p10 AND b.p90)::INT), 0) AS inside_range_pct
        FROM {TABLE} b LEFT JOIN dim_site d ON d.site_code = b.site_code
        WHERE {where} GROUP BY b.site_code"""
    sev = f"""CASE WHEN abs_gap >= {2 * ABS_GAP} OR pct_gap >= {2 * PCT_GAP} THEN 'critical'
                   WHEN abs_gap >= {ABS_GAP} OR pct_gap >= {PCT_GAP} THEN 'high' END"""
    summary = query_one(f"""
        WITH s AS ({per_site}), t AS (SELECT *, {sev} AS severity FROM s)
        SELECT count(*) AS sites, count(severity) AS alerts, count(*) FILTER (WHERE severity = 'critical') AS critical,
               round(avg(abs_gap), 1) AS mean_abs_gap, round(avg(gap), 1) AS mean_gap,
               round(avg(inside_range_pct), 0) AS inside_range_pct, min(date_from) AS date_from, max(date_to) AS date_to
        FROM t""", params)
    rows = query(f"""
        WITH s AS ({per_site}), t AS (SELECT *, {sev} AS severity FROM s)
        SELECT * FROM t {'WHERE severity IS NOT NULL' if alerts_only else ''}
        ORDER BY abs_gap DESC NULLS LAST, site_code LIMIT ?""", params + [limit])
    for r in rows:
        r["alert"] = r["severity"] is not None
    return {"available": True, "rule": RULE, "thresholds": {"abs_gap": ABS_GAP, "pct_gap": PCT_GAP},
            "lead": lead, "summary": summary, "rows": rows,
            "note": "gap = observed − predicted: negative means the site did worse than forecast."}
