"""D14. Priority rules (plan Part F5), both displayed in the app.

    python -m pipeline.scores.priority

Customer:  P = value over 12 months x churn probability x (1 + gravity)      [dinars]
           gravity from the grid applied to QoE: 0 (>= 80), 0.5 (65-80), 1 (50-65), 2 (< 50); 0 when QoE is not measured
Site:      P = N x G x (1 + Rec)
           N = measured customers with a global score below 65 on the site
           G = mean gravity of those customers (1 for 50-65, 2 below 50, on the global score)
           Rec = share of the last 4 weeks in which the site was degraded
Maxbox value uses an assumed monthly price (config/offers.yaml), because the lot has no Maxbox revenue.
"""
from __future__ import annotations

import time

import yaml

from pipeline.common import paths
from pipeline.common.db import connect, write_log


def main() -> None:
    con = connect()
    t0 = time.time()
    M = paths.MARTS
    prices = yaml.safe_load((paths.REPO / "config" / "offers.yaml").read_text())["maxbox_monthly_price_tnd"]
    price_case = "CASE " + " ".join(f"WHEN s.offer_name = '{k}' THEN {v}" for k, v in prices.items() if k != "default") + f" ELSE {prices['default']} END"
    grav_qoe = "CASE WHEN s.qoe IS NULL OR s.qoe >= 80 THEN 0.0 WHEN s.qoe >= 65 THEN 0.5 WHEN s.qoe >= 50 THEN 1.0 ELSE 2.0 END"
    out = paths.mart("priority_customers")
    con.execute(f"""
      COPY (
        SELECT s.msisdn, s.customer_ref, s.product, s.site_code, s.offer_name, s.state, s.global, s.qoe, s.qos, s.behaviour,
               CASE WHEN s.product = 'maxbox' THEN {price_case} ELSE s.value_month END AS value_month_tnd,
               (s.product = 'maxbox')::INT AS value_is_assumed,
               c.churn_p, c.at_risk, c.churn_reasons, {grav_qoe} AS gravity, t.verdict,
               12 * coalesce(CASE WHEN s.product = 'maxbox' THEN {price_case} ELSE s.value_month END, 0) * coalesce(c.churn_p, 0) * (1 + {grav_qoe}) AS priority_tnd
        FROM '{M}/customer_scores.parquet' s
        LEFT JOIN '{M}/churn_scores.parquet' c USING (msisdn)
        LEFT JOIN '{M}/triage.parquet' t USING (msisdn)
        WHERE s.in_bss = 1
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"""
      CREATE TEMP TABLE rec AS
      SELECT site_code, arg_max(rec, week) AS rec, arg_max(qos, week) AS last_week_qos
      FROM '{M}/qos_site_week.parquet' GROUP BY 1""")
    con.execute(f"""
      CREATE TEMP TABLE cause AS
      SELECT site_code, mode(probable_cause) FILTER (probable_cause <> 'none') AS cause, avg(qos) AS qos_window
      FROM '{M}/qos_site_day.parquet' WHERE date >= DATE '2026-11-12' GROUP BY 1""")
    sites = paths.mart("priority_sites")
    con.execute(f"""
      COPY (
        WITH a AS (
          SELECT p.site_code, count(*) FILTER (p.state = 'measured') AS measured,
                 count(*) FILTER (p.state = 'measured' AND p.global < 65) AS n,
                 avg(CASE WHEN p.global < 50 THEN 2.0 ELSE 1.0 END) FILTER (p.state = 'measured' AND p.global < 65) AS g,
                 sum(p.priority_tnd) AS customers_priority_tnd,
                 count(*) FILTER (p.qoe < 65) AS qoe_below_65,
                 count(*) FILTER (p.verdict = 'network') AS verdict_network,
                 count(*) FILTER (p.verdict = 'customer_side') AS verdict_customer_side,
                 count(*) FILTER (p.verdict = 'device') AS verdict_device
          FROM '{out}' p WHERE p.site_code IS NOT NULL GROUP BY 1
        )
        SELECT a.*, coalesce(r.rec, 0) AS rec, c.cause, c.qos_window,
               a.n * coalesce(a.g, 0) * (1 + coalesce(r.rec, 0)) AS p,
               a.customers_priority_tnd * (1 + coalesce(r.rec, 0)) AS p_tnd,
               d.gov_name, d.deleg_name
        FROM a LEFT JOIN rec r USING (site_code) LEFT JOIN cause c USING (site_code)
        LEFT JOIN '{M}/dim_site.parquet' d USING (site_code)
      ) TO '{sites}' (FORMAT parquet, COMPRESSION zstd)""")
    top = con.execute(f"SELECT site_code, gov_name, n, round(g, 2), round(rec, 2), round(p, 1), cause, round(qos_window, 1), verdict_network, verdict_customer_side FROM '{sites}' ORDER BY p DESC LIMIT 10").fetchall()
    tot = con.execute(f"SELECT product, count(*), round(sum(priority_tnd)), round(sum(12 * value_month_tnd * churn_p)) FROM '{out}' GROUP BY 1").fetchall()
    write_log("priority", {"top_sites": top, "totals": tot, "seconds": round(time.time() - t0, 1)})
    print("top sites (site, governorate, N, G, Rec, P, cause, QoS, network verdicts, customer-side verdicts):")
    for r in top:
        print("  ", r)
    print("totals (product, customers, priority TND, value at churn risk TND/year):", tot)


if __name__ == "__main__":
    main()
