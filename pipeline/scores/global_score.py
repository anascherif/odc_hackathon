"""D12. The central table: one row per customer with the three scores and the global score (plan Part F4).

    python -m pipeline.scores.global_score

Global = 0.4 behaviour + 0.2 QoS + 0.4 QoE.
State:  measured      all three parts exist
        partial       QoE not measured: (0.4 behaviour + 0.2 QoS) / 0.6, never mixed into averages
        not_evaluated behaviour missing, or two parts missing
Customers seen in SmartCare but absent from the BSS files are kept and marked `in_bss = 0`.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, write_log

LAST_MONTH = 202611
QOS_FROM, QOS_TO = "2026-11-12", "2026-12-10"      # the SmartCare window


def main() -> None:
    T = thresholds()
    g, gw = T["grid"], T["global_weights"]
    con = connect()
    t0 = time.time()
    M = paths.MARTS
    # network score of each cell and site over the SmartCare window
    con.execute(f"""CREATE TEMP TABLE cellq AS SELECT cell, avg(qos) AS qos FROM '{M}/qos_cell_day.parquet'
                    WHERE date BETWEEN DATE '{QOS_FROM}' AND DATE '{QOS_TO}' GROUP BY 1""")
    con.execute(f"""CREATE TEMP TABLE siteq AS SELECT site_code, avg(qos) AS qos, avg(availability) AS availability,
                           avg(saturation) AS saturation, avg(coverage) AS coverage
                    FROM '{M}/qos_site_day.parquet' WHERE date BETWEEN DATE '{QOS_FROM}' AND DATE '{QOS_TO}' GROUP BY 1""")
    # customer QoS: cells really used, weighted by sessions
    con.execute(f"""
      CREATE TEMP TABLE cq AS
      SELECT s.msisdn, sum(s.sessions * q.qos) / nullif(sum(s.sessions) FILTER (q.qos IS NOT NULL), 0) AS qos_cells,
             sum(s.sessions) FILTER (q.qos IS NOT NULL) * 1.0 / sum(s.sessions) AS qos_cell_coverage,
             arg_max(c.site_code, s.sessions) AS main_site, count(DISTINCT c.site_code) AS sites_used
      FROM '{M}/customer_cell_sessions.parquet' s
      LEFT JOIN cellq q USING (cell) LEFT JOIN '{M}/dim_cell.parquet' c ON c.cell_name = s.cell
      GROUP BY 1""")
    con.execute(f"""
      CREATE TEMP TABLE ids AS
      SELECT msisdn FROM '{M}/dim_customer.parquet' UNION SELECT msisdn FROM '{M}/customer_qoe.parquet'""")
    label = (f"CASE WHEN s IS NULL THEN 'not evaluated' WHEN s >= {g['very_good']} THEN 'very good' WHEN s >= {g['satisfactory']} THEN 'satisfactory' "
             f"WHEN s >= {g['degraded']} THEN 'degraded' WHEN s >= {g['strongly_degraded']} THEN 'strongly degraded' ELSE 'critical' END")
    out = paths.mart("customer_scores")
    con.execute(f"""
      COPY (
        WITH j AS (
          SELECT ids.msisdn, c.customer_ref, coalesce(c.product, q.product) AS product, (c.msisdn IS NOT NULL)::INT AS in_bss,
                 c.type_offre, c.offer_name, c.prgname, c.life_time, c.is_new, c.contract_status, c.last_month,
                 c.home_site, cq.main_site, cq.sites_used, c.value_month,
                 b.behaviour, b.b_activity, b.b_usage, b.b_recharge, b.b_sos, b.b_options, b.b_complaints,
                 b.multi_complainer, b.repeat_months, b.contacts_3,
                 coalesce(cq.qos_cells, hs.qos) AS qos,
                 CASE WHEN cq.qos_cells IS NOT NULL THEN 'cells used' WHEN hs.qos IS NOT NULL THEN 'home site' END AS qos_source,
                 q.qoe, q.qoe_data, q.qoe_video, q.qoe_voice, q.qoe_access,
                 q.data_throughput, q.data_latency, q.data_reliability, q.data_continuity, q.video_throughput, q.video_no_stall,
                 q.voice_setup, q.voice_delay, q.voice_no_drop, q.access_availability, q.access_stability,
                 q.data_sessions, q.video_sessions, q.calls, q.data_days,
                 pr.promise_ratio AS promise_gap, pr.median_kbps AS received_median_kbps, pr.reference_kbps AS reference_kbps
          FROM ids
          LEFT JOIN '{M}/dim_customer.parquet' c USING (msisdn)
          LEFT JOIN '{M}/customer_qoe.parquet' q USING (msisdn)
          LEFT JOIN '{M}/behaviour_month.parquet' b ON b.msisdn = ids.msisdn AND b.month = {LAST_MONTH}
          LEFT JOIN cq ON cq.msisdn = ids.msisdn
          LEFT JOIN siteq hs ON hs.site_code = c.home_site
          LEFT JOIN '{M}/customer_promise.parquet' pr ON pr.msisdn = ids.msisdn
        ), k AS (
          SELECT j.*,
                 CASE WHEN behaviour IS NOT NULL AND qos IS NOT NULL AND qoe IS NOT NULL THEN 'measured'
                      WHEN behaviour IS NOT NULL AND qos IS NOT NULL THEN 'partial' ELSE 'not_evaluated' END AS state
          FROM j
        ), s AS (
          SELECT k.*,
                 CASE state WHEN 'measured' THEN {gw['behaviour']} * behaviour + {gw['qos']} * qos + {gw['qoe']} * qoe
                            WHEN 'partial' THEN ({gw['behaviour']} * behaviour + {gw['qos']} * qos) / {gw['behaviour'] + gw['qos']} END AS s
          FROM k
        )
        SELECT s.* EXCLUDE (s), s.s AS global, {label} AS grid_label,
               coalesce(s.main_site, s.home_site) AS site_code
        FROM s
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    res = con.execute(f"""SELECT product, state, in_bss, count(*), round(avg(global), 1), round(avg(behaviour), 1), round(avg(qos), 1), round(avg(qoe), 1),
                                 round(100 * avg((global < 65)::INT), 1)
                          FROM '{out}' GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""").fetchall()
    grid = con.execute(f"SELECT product, grid_label, count(*) FROM '{out}' WHERE state = 'measured' GROUP BY 1, 2 ORDER BY 1, 3 DESC").fetchall()
    write_log("customer_scores", {"by_product_state": res, "grid_measured": grid, "seconds": round(time.time() - t0, 1)})
    print("product, state, in_bss, customers, global, behaviour, qos, qoe, % under 65")
    for r in res:
        print("  ", r)
    print("grid (measured):", grid)


if __name__ == "__main__":
    main()
