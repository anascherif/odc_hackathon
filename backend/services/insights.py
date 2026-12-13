"""Priorities, quadrant, complaints and data quality."""
from ..deps import available_tables, query, query_one
from .common import Filters

QOS_GREEN = 80        # network score above which a site counts as "green"
PAIN_ANGRY = 20       # share (%) of measured customers below 65 above which a site is "angry"


def priority_sites(f: Filters, limit=20, by="p"):
    """Site rule P = N × G × (1 + Rec). Rec needs qos_site_week; until it exists it is shown as n.a."""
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
    return {"by_family": by_family, "per_1000": per_1000, "confirmed": confirmed, "monthly": monthly,
            "unresolved": unresolved,
            "multi_complainers": multi, "silent_sufferers": silent,
            "unhappy_complainers": complainers, "bad_starts": bad_starts}


def quality():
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
