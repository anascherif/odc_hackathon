"""D14 · Priority rules (plan Part F5, M10), displayed on screen.

Customer: P = value_month × 12 × churn_p × (1 + gravity), gravity from QoE: 0 (≥ 80), 0.5 (65–80),
          1 (50–65), 2 (< 50); 0 and labelled when QoE is not measured.  → ``customer_priority``
Site:     P = N × G × (1 + Rec), N = measured customers below 65 whose most-used site it is,
          G = their mean gravity on the global grid (1 for 50–65, 2 below 50), Rec = recurrence
          (degraded weeks among the last 4).  Dinar view: Σ P_customer × (1 + Rec). → ``priority_sites``
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, step, write


def main() -> dict[str, int]:
    con = connect()
    pg = thresholds()["priority"]
    cg, sg, months = pg["customer_gravity"], pg["site_gravity"], pg["value_months"]["value"]
    out = {}
    with step("marts/customer_priority"):
        out["customer_priority"] = write(con, f"""
            SELECT msisdn,
                   CASE WHEN qoe IS NULL THEN 0 WHEN qoe >= 80 THEN {cg['qoe_ge_80']} WHEN qoe >= 65 THEN {cg['qoe_65_80']}
                        WHEN qoe >= 50 THEN {cg['qoe_50_65']} ELSE {cg['qoe_lt_50']} END AS gravity,
                   qoe IS NULL AS gravity_qoe_missing,
                   round(value_month * {months} * churn_p * (1 + CASE WHEN qoe IS NULL THEN 0 WHEN qoe >= 80 THEN {cg['qoe_ge_80']}
                        WHEN qoe >= 65 THEN {cg['qoe_65_80']} WHEN qoe >= 50 THEN {cg['qoe_50_65']} ELSE {cg['qoe_lt_50']} END), 1) AS priority_tnd
            FROM read_parquet('{paths.mart('customer_scores')}')""", paths.mart("customer_priority"))
    with step("marts/priority_sites"):
        out["priority_sites"] = write(con, f"""
            WITH top AS (
                SELECT msisdn, site_code FROM read_parquet('{paths.mart('customer_cells')}') WHERE site_code IS NOT NULL
                GROUP BY 1, 2 QUALIFY row_number() OVER (PARTITION BY msisdn ORDER BY sum(usage_share) DESC) = 1),
            low AS (
                SELECT t.site_code, c.msisdn, CASE WHEN c.global < 50 THEN {sg['global_lt_50']} ELSE {sg['global_50_65']} END AS g,
                       p.priority_tnd
                FROM read_parquet('{paths.mart('customer_scores')}') c JOIN top t USING (msisdn)
                JOIN read_parquet('{paths.mart('customer_priority')}') p USING (msisdn)
                WHERE c.state = 'measured' AND c.global < 65),
            rec AS (SELECT site_code, arg_max(rec, week_start) AS rec FROM read_parquet('{paths.mart('qos_site_week')}') GROUP BY 1),
            cause AS (SELECT site_code, mode(probable_cause) FILTER (WHERE probable_cause <> 'none') AS cause, round(avg(qos), 1) AS qos_30d
                      FROM read_parquet('{paths.mart('qos_site_day')}') WHERE date >= DATE '2026-11-11' GROUP BY 1)
            SELECT l.site_code, count(*) AS n, round(avg(g), 2) AS g, coalesce(r.rec, 0) AS rec,
                   round(count(*) * avg(g) * (1 + coalesce(r.rec, 0)), 2) AS p,
                   round(sum(priority_tnd) * (1 + coalesce(r.rec, 0)), 1) AS p_tnd,
                   coalesce(c.cause, 'none') AS cause, c.qos_30d
            FROM low l LEFT JOIN rec r USING (site_code) LEFT JOIN cause c USING (site_code)
            GROUP BY l.site_code, r.rec, c.cause, c.qos_30d ORDER BY p DESC""", paths.mart("priority_sites"))
    print(con.execute(f"SELECT * FROM read_parquet('{paths.mart('priority_sites')}') LIMIT 10").df().to_string())
    return out


if __name__ == "__main__":
    main()
