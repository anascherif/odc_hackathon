"""Priorities, quadrant, complaints and data quality."""
from ..deps import available_tables, query, query_one
from .common import Filters

QOS_GREEN = 80        # network score above which a site counts as "green"
PAIN_ANGRY = 20       # share (%) of measured customers below 65 above which a site is "angry"


def _site_scope(f: Filters):
    """Zone filters for the site-level real tables (they have no product, offer or verdict)."""
    parts, params = ["1=1"], []
    for col, val in [("d.gov_id", f.gov), ("d.deleg_id", f.deleg), ("s.site_code", f.site)]:
        if val:
            parts.append(f"{col} = ?"); params.append(val)
    return " AND ".join(parts), params


def priority_sites(f: Filters, limit=20, by="p"):
    """Site rule P = N × G × (1 + Rec). Real mode reads priority_sites (D14), which has the recurrence."""
    if "m_priority_sites" in available_tables():
        where, params = _site_scope(f)
        rows = query(f"""
            SELECT s.site_code, d.gouvernorat, d.ville, s.n, round(s.g, 2) AS g, s.rec, round(s.p, 1) AS p,
                   round(s.p_tnd, 0) AS p_tnd, s.cause,
                   (SELECT round(avg(qos), 1) FROM customer_scores c WHERE c.home_site = s.site_code) AS qos,
                   CASE greatest(s.verdict_network, s.verdict_device, s.verdict_customer_side)
                        WHEN 0 THEN NULL WHEN s.verdict_network THEN 'network' WHEN s.verdict_device THEN 'device'
                        ELSE 'customer_side' END AS main_verdict
            FROM m_priority_sites s LEFT JOIN dim_site d USING (site_code)
            WHERE {where} AND s.n > 0
            ORDER BY {'s.p_tnd DESC NULLS LAST, s.p DESC NULLS LAST' if by == 'tnd' else 's.p DESC NULLS LAST, s.p_tnd DESC NULLS LAST'},
                     s.site_code LIMIT ?""", params + [limit])  # ties broken the same way every time: the top N never shuffles
        return {"rule": "P = N × G × (1 + Rec)",
                "rec_note": "Rec = recurrence: share of the last 4 weeks the site was degraded (qos_site_week).",
                "rows": rows}
    where, params = f.where()
    rows = query(f"""
        SELECT home_site AS site_code, any_value(gouvernorat) AS gouvernorat, any_value(ville) AS ville,
               count(*) FILTER (WHERE state = 'measured' AND global < 65) AS n,
               round(avg(CASE WHEN global < 50 THEN 2 WHEN global < 65 THEN 1 END)
                     FILTER (WHERE state = 'measured' AND global < 65), 2) AS g,
               round(avg(qos), 1) AS qos,
               mode(verdict) FILTER (WHERE verdict IS NOT NULL) AS main_verdict,
               round(sum(priority_tnd), 0) AS p_tnd
        FROM customer_scores WHERE {where}
        GROUP BY home_site HAVING n > 0 ORDER BY home_site""", params)  # stable input: equal P keep one order
    for r in rows:
        r["rec"] = None
        r["p"] = round(r["n"] * (r["g"] or 0), 1)
    rows.sort(key=lambda r: r["p_tnd" if by == "tnd" else "p"], reverse=True)
    return {"rule": "P = N × G × (1 + Rec)", "rec_note": "Recurrence needs qos_site_week (not yet built): counted as 0.",
            "rows": rows[:limit]}


def quadrant(f: Filters):
    if "m_site_quadrant" in available_tables():
        where, params = _site_scope(f)
        rows = query(f"""
            SELECT s.site_code, d.gouvernorat, round(s.qos, 1) AS qos, s.measured, s.bad AS below_65,
                   round(100.0 * s.pain_share, 1) AS pain, s.quadrant AS quadrant_raw
            FROM m_site_quadrant s LEFT JOIN dim_site d USING (site_code)
            WHERE {where} AND s.measured >= 3 AND s.qos IS NOT NULL""", params)
        names = {"green but angry": "green_angry", "red and angry": "red_angry",
                 "red but calm": "red_calm", "green and calm": "green_calm"}
        rows = [dict(r, quadrant=names[r["quadrant_raw"]]) for r in rows if r["quadrant_raw"] in names]
        for r in rows:
            r.pop("quadrant_raw")
        counts = {q: sum(r["quadrant"] == q for r in rows) for q in ["green_angry", "red_angry", "red_calm", "green_calm"]}
        # D15 thresholds: network green from 85, angry from 15 % of measured customers below 65.
        return {"thresholds": {"qos_green": 85, "pain_angry": 15}, "counts": counts, "points": rows}
    where, params = f.where()
    rows = query(f"""
        SELECT home_site AS site_code, any_value(gouvernorat) AS gouvernorat, round(avg(qos), 1) AS qos,
               count(*) FILTER (WHERE state = 'measured') AS measured,
               count(*) FILTER (WHERE state = 'measured' AND global < 65) AS below_65
        FROM customer_scores WHERE {where} GROUP BY home_site HAVING measured >= 3""", params)
    for r in rows:
        r["pain"] = round(100 * r["below_65"] / r["measured"], 1)
        green, angry = r["qos"] >= QOS_GREEN, r["pain"] >= PAIN_ANGRY
        r["quadrant"] = {(True, True): "green_angry", (False, True): "red_angry",
                         (False, False): "red_calm", (True, False): "green_calm"}[(green, angry)]
    counts = {q: sum(r["quadrant"] == q for r in rows) for q in ["green_angry", "red_angry", "red_calm", "green_calm"]}
    return {"thresholds": {"qos_green": QOS_GREEN, "pain_angry": PAIN_ANGRY}, "counts": counts, "points": rows}


def complaints(f: Filters):
    where, params = f.where()
    scope = f"msisdn IN (SELECT msisdn FROM customer_scores WHERE {where})"
    by_family = query(f"""SELECT family, count(*) AS n FROM complaints WHERE {scope}
                          GROUP BY family ORDER BY n DESC, family""", params)
    per_1000 = query(f"""
        SELECT s.product, count(c.contact_id) AS contacts, count(DISTINCT s.msisdn) AS customers,
               round(1000.0 * count(c.contact_id) / nullif(count(DISTINCT s.msisdn), 0), 1) AS per_1000
        FROM customer_scores s LEFT JOIN complaints c USING (msisdn)
        WHERE {where} GROUP BY s.product ORDER BY s.product DESC""", params)  # mobile, then maxbox: a stable order
    confirmed = query(f"""SELECT confirmed, count(*) AS n FROM complaints
                          WHERE {scope} AND family = 'technical' GROUP BY confirmed
                          ORDER BY CASE confirmed WHEN 'confirmed' THEN 0 WHEN 'not_confirmed' THEN 1 ELSE 2 END""", params)
    multi = query_one(f"""SELECT count(*) AS n FROM (
                            SELECT msisdn, family, date_trunc('month', creation_date) m FROM complaints
                            WHERE {scope} GROUP BY ALL HAVING count(*) >= 3)""", params)["n"]
    if "m_silent_sufferers" in available_tables():  # D15: bad QoE, no contact in 3 months, churn in the top third
        silent = query_one(f"""SELECT count(*) AS n FROM m_silent_sufferers
                               WHERE msisdn IN (SELECT msisdn FROM customer_scores WHERE {where})""", params)["n"]
    else:
        silent = query_one(f"""SELECT count(*) AS n FROM customer_scores WHERE {where}
                               AND qoe < 65 AND complaints_3m = 0
                               AND churn_p >= (SELECT quantile_cont(churn_p, 2/3) FROM customer_scores)""", params)["n"]
    complainers = query_one(f"""SELECT count(*) AS n FROM customer_scores WHERE {where}
                                AND qoe < 65 AND complaints_3m > 0""", params)["n"]
    bad_starts = query_one(f"SELECT count(*) AS n FROM customer_scores WHERE {where} AND is_new AND global < 65",
                           params)["n"]
    monthly = query(f"""SELECT strftime(date_trunc('month', creation_date), '%Y-%m') AS month, family, count(*) AS n
                        FROM complaints WHERE {scope} GROUP BY ALL ORDER BY month, family""", params)
    # Unresolved: the same customer comes back with the same family the next month.
    unresolved = query_one(f"""
        WITH m AS (SELECT DISTINCT msisdn, family, date_trunc('month', creation_date) AS mo FROM complaints WHERE {scope})
        SELECT count(DISTINCT a.msisdn) AS n FROM m a JOIN m b
          ON a.msisdn = b.msisdn AND a.family = b.family AND b.mo = a.mo + INTERVAL 1 MONTH""", params)["n"]
    # Month-by-month history behind two counters, on the same definitions (sparklines on the Irritants page).
    # The other counters are snapshots of the current state: they get no invented history.
    series = {"unhappy": query(f"""
        SELECT strftime(date_trunc('month', creation_date), '%Y-%m') AS month, count(DISTINCT msisdn) AS n
        FROM complaints WHERE msisdn IN (SELECT msisdn FROM customer_scores WHERE {where} AND qoe < 65)
        GROUP BY 1 ORDER BY 1""", params)}
    scope_ids = f"msisdn IN (SELECT msisdn FROM customer_scores WHERE {where})"
    if "m_complaint_flags" not in available_tables():  # with official flags the count comes from them, not from this rule
        series["unresolved"] = query(f"""
            WITH m AS (SELECT DISTINCT msisdn, family, date_trunc('month', creation_date) AS mo FROM complaints WHERE {scope})
            SELECT strftime(a.mo, '%Y-%m') AS month, count(DISTINCT a.msisdn) AS n FROM m a JOIN m b
              ON a.msisdn = b.msisdn AND a.family = b.family AND b.mo = a.mo + INTERVAL 1 MONTH
            GROUP BY 1 ORDER BY 1""", params)
    if "m_complaint_flags" in available_tables():  # D11: official multi-complainer and unresolved flags
        fl = query_one(f"""SELECT count(DISTINCT msisdn) FILTER (WHERE multi_complainer = 1) AS multi,
                                  count(DISTINCT msisdn) FILTER (WHERE unresolved = 1) AS unresolved
                           FROM m_complaint_flags WHERE {scope_ids}""", params)
        multi, unresolved = fl["multi"], fl["unresolved"]
    journeys = None
    if "m_bad_starts" in available_tables() and "m_trajectories" in available_tables():  # M10
        bs = query_one(f"SELECT count(*) FILTER (WHERE bad_start = 1) AS n, count(*) AS new FROM m_bad_starts WHERE {scope_ids}", params)
        reasons = query(f"""SELECT CASE WHEN trim(r) LIKE '% contacts with customer care' THEN 'repeated contacts with customer care'
                                   ELSE trim(r) END AS reason, count(*) AS n FROM (
                              SELECT unnest(string_split(reasons, ';')) AS r FROM m_bad_starts WHERE bad_start = 1 AND {scope_ids})
                            GROUP BY 1 ORDER BY n DESC LIMIT 6""", params)
        profiles = query(f"""SELECT profile, count(*) AS n, count(break_month) AS broke FROM m_trajectories
                             WHERE {scope_ids} GROUP BY 1 ORDER BY n DESC""", params)
        breaks = query(f"""SELECT break_month AS month, count(*) AS n FROM m_trajectories
                           WHERE break_month IS NOT NULL AND {scope_ids} GROUP BY 1 ORDER BY 1""", params)
        bad_starts = bs["n"]
        journeys = {"bad_starts": bs["n"], "new_customers": bs["new"], "reasons": reasons,
                    "profiles": profiles, "breaks": breaks}
    loaded = "complaints" in available_tables()  # if not, an empty stand-in answered the queries above: say so
    return {"by_family": by_family, "per_1000": per_1000, "confirmed": confirmed, "monthly": monthly, "journeys": journeys,
            "contacts_available": loaded,
            "contacts_note": None if loaded else "The contacts table is not loaded: contact counts are not available.",
            "unresolved": unresolved,
            "multi_complainers": multi, "silent_sufferers": silent,
            "unhappy_complainers": complainers, "bad_starts": bad_starts, "series": series}


def quality():
    if "m_quality_report" in available_tables():  # D6: the pipeline's own report, on the full data
        rows = query("SELECT section, \"check\", total, matched, rate_pct, note FROM m_quality_report")
        checks = [{"section": r["section"], "check": r["check"],
                   "value": r["matched"] if r["matched"] is not None else r["total"],
                   "of": r["total"] if r["matched"] is not None else None,
                   "rate": r["rate_pct"], "note": r["note"] or None} for r in rows]
        tables = [{"table": t, "rows": query_one(f"SELECT count(*) AS n FROM {t}")["n"]}
                  for t in ("customer_scores", "dim_site", "complaints")]
        return {"tables": tables, "checks": checks, "source": "quality_report (D6), full data"}
    tables = []
    for t in available_tables():
        n = query_one(f"SELECT count(*) AS n FROM {t}")["n"]
        tables.append({"table": t, "rows": n})
    checks = []
    if "customer_scores" in available_tables():
        r = query_one("""SELECT count(*) AS n, count(*) FILTER (WHERE state = 'measured') AS measured,
                                count(*) FILTER (WHERE state = 'partial') AS partial,
                                count(*) FILTER (WHERE state = 'not_evaluated') AS not_evaluated,
                                count(*) FILTER (WHERE home_site IS NULL) AS no_site
                         FROM customer_scores""")
        checks.append({"check": "Customers measured (QoE available)", "value": r["measured"], "of": r["n"]})
        checks.append({"check": "Customers partial (QoE not measured)", "value": r["partial"], "of": r["n"]})
        checks.append({"check": "Customers without a home site", "value": r["no_site"], "of": r["n"]})
    if {"customer_scores", "dim_site"} <= set(available_tables()):
        j = query_one("""SELECT count(*) AS n, count(d.site_code) AS matched
                         FROM customer_scores s LEFT JOIN dim_site d ON s.home_site = d.site_code""")
        checks.append({"check": "Join customer home site → inventory site", "value": j["matched"], "of": j["n"]})
    if {"customer_scores", "complaints"} <= set(available_tables()):
        j = query_one("""SELECT count(*) AS n, count(s.msisdn) AS matched
                         FROM complaints c LEFT JOIN customer_scores s USING (msisdn)""")
        checks.append({"check": "Join complaint → customer (msisdn)", "value": j["matched"], "of": j["n"]})
    for c in checks:
        c["rate"] = round(100 * c["value"] / c["of"], 1) if c["of"] else None
    return {"tables": tables, "checks": checks}


PRED_KPIS = {
    "churn_rate_pct": {"label": "Churn rate", "unit": "%", "digits": 2},
    "technical_complaints_per_1000": {"label": "Technical complaints", "unit": "per 1,000", "digits": 1},
    "repeat_rate_pct": {"label": "Repeat contacts", "unit": "%", "digits": 1},
}


def predictive(f: Filters):
    """Predictive CX KPIs (M9, cx_kpi_pred): December forecast with its range, next to the last
    period the model was checked on (predicted against observed). Weighted by customers per zone."""
    if "m_cx_kpi_pred" not in available_tables():
        return {"kpis": [], "note": "Predictive KPIs arrive with the M9 model."}
    where, params = ["1=1"], []
    if f.product:
        where.append("product = ?"); params.append(f.product)
    if f.gov:
        name = query_one("SELECT any_value(gouvernorat) AS n FROM customer_scores WHERE gov_id = ?", [f.gov])
        where.append("zone = ?"); params.append(name["n"] if name else f.gov)
    w = " AND ".join(where)
    rows = query(f"""
        SELECT kpi, period, kind LIKE 'forecast%' AS is_forecast, sum(customers) AS customers,
               sum(predicted_value * customers) / sum(customers) AS predicted,
               sum(observed_value * customers) / nullif(sum(customers) FILTER (WHERE observed_value IS NOT NULL), 0) AS observed,
               sum(range_low * customers) / sum(customers) AS low, sum(range_high * customers) / sum(customers) AS high,
               avg(abs(predicted_value - observed_value)) AS mae_zone,
               avg(CASE WHEN observed_value BETWEEN range_low AND range_high THEN 1.0 ELSE 0.0 END)
                   FILTER (WHERE observed_value IS NOT NULL AND range_low IS NOT NULL) AS inside
        FROM m_cx_kpi_pred WHERE {w} GROUP BY 1, 2, 3 ORDER BY 1, 2""", params)
    out = []
    for k, meta in PRED_KPIS.items():
        fc = next((r for r in rows if r["kpi"] == k and r["is_forecast"]), None)
        bt = next((r for r in rows if r["kpi"] == k and not r["is_forecast"]), None)
        if not fc and not bt:
            continue
        rd = lambda v: None if v is None else round(v, meta["digits"])
        out.append({"kpi": k, **meta,
                    "forecast": fc and {"period": fc["period"], "value": rd(fc["predicted"]), "low": rd(fc["low"]), "high": rd(fc["high"])},
                    "backtest": bt and {"period": bt["period"], "predicted": rd(bt["predicted"]), "observed": rd(bt["observed"]),
                                        "zone_error": rd(bt["mae_zone"]), "inside_range_pct": round(100 * bt["inside"]) if bt["inside"] is not None else None}})
    return {"kpis": out, "scope": "governorate" if f.gov else "national",
            "note": "Forecast for the next month with its range; the check is the last month the model could be compared with what happened."}
