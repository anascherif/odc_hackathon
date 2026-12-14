"""D15. Silent sufferers, "the customer was right", and the green-but-angry quadrant.

    python -m pipeline.insights.insights

silent_sufferers   bad measured QoE, no contact in the last 3 months, churn risk in the top third
complaint_check    each typed technical contact against the measurements of the 7 days before:
                   confirmed by measurement / not confirmed / not measurable
site_quadrant      each site by network score (x) and share of its measured customers with QoE below 65 (y)
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, write_log


def main() -> None:
    T = thresholds()
    I, D = T["insights"], T["qoe"]["data"]["weights"]
    con = connect()
    t0 = time.time()
    M, F = paths.MARTS, paths.FEATURES

    # ---- silent sufferers
    con.execute(f"""
      COPY (
        SELECT s.msisdn, s.customer_ref, s.product, s.site_code, s.qoe, s.qos, s.global, s.offer_name,
               p.value_month_tnd, c.churn_p, c.churn_rank_pct, t.verdict, p.priority_tnd
        FROM '{M}/customer_scores.parquet' s
        JOIN '{M}/churn_scores.parquet' c USING (msisdn)
        LEFT JOIN '{M}/priority_customers.parquet' p USING (msisdn)
        LEFT JOIN '{M}/triage.parquet' t USING (msisdn)
        WHERE s.qoe < {I['confirmed_qoe_below']} AND coalesce(s.contacts_3, 0) = 0 AND c.churn_rank_pct >= {I['silent_churn_rank_pct']}
      ) TO '{M}/silent_sufferers.parquet' (FORMAT parquet)""")
    silent = con.execute(f"SELECT product, count(*), round(sum(12 * value_month_tnd * churn_p)) FROM '{M}/silent_sufferers.parquet' GROUP BY 1 ORDER BY 1").fetchall()
    bad_total = con.execute(f"SELECT product, count(*) FILTER (qoe < 65), count(*) FILTER (qoe < 65 AND coalesce(contacts_3, 0) = 0) FROM '{M}/customer_scores.parquet' WHERE in_bss = 1 GROUP BY 1 ORDER BY 1").fetchall()

    # ---- the customer was right: technical contacts against the 7 days before
    note = lambda g, d, e: f"100.0 * (sum({g}) + 0.5 * sum({d})) / nullif(sum({e}), 0)"
    parts = {"throughput": note("thr_g", "thr_d", "thr_e"), "latency": note("lat_g", "lat_d", "lat_e"),
             "reliability": note("rel_g", "rel_d", "rel_e"), "continuity": note("con_g", "con_d", "con_e")}
    num = " + ".join(f"coalesce({parts[k]} * {w}, 0)" for k, w in D.items())
    den = " + ".join(f"(CASE WHEN {parts[k]} IS NOT NULL THEN {w} ELSE 0 END)" for k, w in D.items())
    lb = I["complaint_lookback_days"]
    con.execute(f"""
      CREATE TEMP TABLE tech AS
      SELECT c.contact_id, c.msisdn, c.product, c.creation_date, f.family_source, cs.home_site, cs.site_code
      FROM '{paths.SLIM}/complaints_meta.parquet' c JOIN '{F}/contact_family.parquet' f USING (contact_id)
      LEFT JOIN '{M}/customer_scores.parquet' cs USING (msisdn)
      WHERE f.family = 'technique'""")
    con.execute(f"""
      CREATE TEMP TABLE q7 AS
      SELECT t.contact_id, ({num}) / nullif({den}, 0) AS qoe_7d, sum(d.sessions) AS sessions_7d
      FROM tech t JOIN '{M}/qoe_data_daily.parquet' d
        ON d.msisdn = t.msisdn AND d.usage = 'data' AND d.day < t.creation_date::DATE AND d.day >= t.creation_date::DATE - INTERVAL {lb} DAY
      GROUP BY 1""")
    con.execute(f"""
      CREATE TEMP TABLE s7 AS
      SELECT t.contact_id, avg(q.qos) AS qos_7d, min(q.qos) AS qos_min_7d, sum(q.incident_min) AS incident_min_7d
      FROM tech t JOIN '{M}/qos_site_day.parquet' q
        ON q.site_code = coalesce(t.home_site, t.site_code) AND q.date < t.creation_date::DATE AND q.date >= t.creation_date::DATE - INTERVAL {lb} DAY
      GROUP BY 1""")
    con.execute(f"""
      COPY (
        SELECT t.contact_id, t.msisdn, t.product, t.creation_date, t.family_source, q7.qoe_7d, q7.sessions_7d, s7.qos_7d, s7.qos_min_7d, s7.incident_min_7d,
               CASE WHEN q7.qoe_7d < {I['confirmed_qoe_below']} OR s7.qos_min_7d < {I['confirmed_qos_below']} OR s7.incident_min_7d > 60 THEN 'confirmed by measurement'
                    WHEN q7.qoe_7d IS NULL AND s7.qos_7d IS NULL THEN 'not measurable'
                    ELSE 'not confirmed' END AS check_result,
               CASE WHEN q7.qoe_7d < {I['confirmed_qoe_below']} THEN 'customer QoE' WHEN s7.incident_min_7d > 60 THEN 'incident on the site'
                    WHEN s7.qos_min_7d < {I['confirmed_qos_below']} THEN 'network score of the site' END AS confirmed_by
        FROM tech t LEFT JOIN q7 USING (contact_id) LEFT JOIN s7 USING (contact_id)
      ) TO '{M}/complaint_check.parquet' (FORMAT parquet)""")
    check = con.execute(f"SELECT product, check_result, count(*) FROM '{M}/complaint_check.parquet' GROUP BY 1, 2 ORDER BY 1, 3 DESC").fetchall()
    by = con.execute(f"SELECT confirmed_by, count(*) FROM '{M}/complaint_check.parquet' WHERE check_result = 'confirmed by measurement' GROUP BY 1 ORDER BY 2 DESC").fetchall()

    # ---- quadrant
    Qd = I["quadrant"]
    con.execute(f"""
      COPY (
        WITH a AS (
          SELECT s.site_code, count(s.qoe) AS measured, count(*) FILTER (s.qoe < 65) AS bad,
                 count(*) FILTER (s.qoe < 65) * 1.0 / nullif(count(s.qoe), 0) AS pain_share, avg(s.qoe) AS mean_qoe,
                 count(*) FILTER (t.verdict = 'network') AS v_network, count(*) FILTER (t.verdict = 'customer_side') AS v_customer_side,
                 count(*) FILTER (t.verdict = 'device') AS v_device, count(*) FILTER (ss.msisdn IS NOT NULL) AS silent
          FROM '{M}/customer_scores.parquet' s LEFT JOIN '{M}/triage.parquet' t USING (msisdn)
          LEFT JOIN '{M}/silent_sufferers.parquet' ss USING (msisdn)
          WHERE s.site_code IS NOT NULL GROUP BY 1
        )
        SELECT a.*, p.qos_window AS qos, p.cause, d.gov_name, d.deleg_name,
               CASE WHEN a.measured < {Qd['min_customers']} OR p.qos_window IS NULL THEN 'not evaluated'
                    WHEN p.qos_window >= {Qd['qos_green_from']} AND a.pain_share >= {Qd['pain_share_from']} THEN 'green but angry'
                    WHEN p.qos_window < {Qd['qos_green_from']} AND a.pain_share >= {Qd['pain_share_from']} THEN 'red and angry'
                    WHEN p.qos_window < {Qd['qos_green_from']} THEN 'red but calm' ELSE 'green and calm' END AS quadrant
        FROM a LEFT JOIN '{M}/priority_sites.parquet' p USING (site_code) LEFT JOIN '{M}/dim_site.parquet' d USING (site_code)
      ) TO '{M}/site_quadrant.parquet' (FORMAT parquet)""")
    quad = con.execute(f"SELECT quadrant, count(*), sum(bad), sum(silent) FROM '{M}/site_quadrant.parquet' GROUP BY 1 ORDER BY 2 DESC").fetchall()
    hero = con.execute(f"""SELECT site_code, gov_name, deleg_name, measured, bad, round(100 * pain_share, 1), round(qos, 1), silent, v_network, v_customer_side, v_device
                           FROM '{M}/site_quadrant.parquet' WHERE quadrant = 'green but angry' ORDER BY bad DESC LIMIT 8""").fetchall()
    write_log("insights", {"silent": silent, "bad_qoe_total_and_no_contact": bad_total, "complaint_check": check, "confirmed_by": by,
                           "quadrant": quad, "hero_candidates": hero, "seconds": round(time.time() - t0, 1)})
    print("silent sufferers (product, customers, value at churn risk TND/year):", silent)
    print("bad QoE: (product, total, never called in 3 months):", bad_total)
    print("complaint check:", check); print("confirmed by:", by)
    print("quadrant (name, sites, customers with bad QoE, silent sufferers):", quad)
    print("green-but-angry candidates (site, gov, deleg, measured, bad, %, QoS, silent, network, customer side, device):")
    for r in hero:
        print("  ", r)


if __name__ == "__main__":
    main()
