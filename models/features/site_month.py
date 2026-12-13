"""Network history of each site, month by month, for the models (churn, contact reason, segmentation).

    python -m models.features.site_month

One row per site and month. Daily KPIs cover 14 February to 10 December; hourly KPIs (with the
organisers' root-cause code) cover August to November. A cell is attached to its site through
the inventory, else through the first 8 characters of its name.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.db import connect, write_log


def main() -> None:
    con = connect()
    t0 = time.time()
    S = paths.SLIM
    con.execute(f"""
      CREATE TEMP TABLE cell_site AS
      SELECT cell_name AS cell, any_value(site_code) AS site_code FROM '{S}/inv_cells.parquet'
      WHERE site_code IS NOT NULL GROUP BY 1""")
    site = "coalesce(cs.site_code, CASE WHEN regexp_matches(k.cell, '^Z[0-9]{{2}}_[0-9]{{4}}') THEN left(k.cell, 8) END)"
    mi = "year(k.date) * 12 + month(k.date)"
    con.execute(f"""
      CREATE TEMP TABLE g4 AS
      SELECT {site} AS site_code, {mi} AS mi,
             avg(dl_prb_load_pct) AS s4_prb, quantile_cont(dl_prb_load_pct, 0.9) AS s4_prb_p90,
             avg((dl_prb_load_pct > 70)::INT) AS s4_prb_hi_share,
             avg(dl_user_thr_mbps) AS s4_thr, avg((dl_user_thr_mbps < 5)::INT) AS s4_thr_low_share,
             avg(drop_rate_pct) AS s4_drop, avg(cssr_pct) AS s4_cssr, avg(avg_cqi) AS s4_cqi,
             avg(dl_radio_delay_ms) AS s4_delay, avg(avg_ue_queued_dl) AS s4_queue,
             sum(avg_rrc_users) / count(DISTINCT k.date) AS s4_users, sum(dl_volume_gb) AS s4_volume_gb,
             count(DISTINCT k.cell) AS s4_cells, avg((integrity_pct < 100)::INT) AS s4_integrity_bad_share
      FROM '{S}/kpi_daily/kpi_radio_4g_daily.parquet' k LEFT JOIN cell_site cs USING (cell) GROUP BY 1, 2""")
    con.execute(f"""
      CREATE TEMP TABLE g5 AS
      SELECT {site} AS site_code, {mi} AS mi,
             avg(dl_prb_load_pct) AS s5_prb, avg(dl_user_thr_kbps) / 1000 AS s5_thr,
             avg(drb_drop_rate_pct) AS s5_drop, avg(sgnb_add_sr_pct) AS s5_access, avg(avg_cqi) AS s5_cqi,
             sum(avg_nsa_users) / count(DISTINCT k.date) AS s5_users, sum(dl_volume_gb) AS s5_volume_gb
      FROM '{S}/kpi_daily/kpi_radio_5g_daily.parquet' k LEFT JOIN cell_site cs USING (cell) GROUP BY 1, 2""")
    con.execute(f"""
      CREATE TEMP TABLE g3 AS
      SELECT {site} AS site_code, {mi} AS mi,
             avg(radio_congestion_pct) AS s3_congestion, avg(hsdpa_user_thr_kbps) / 1000 AS s3_thr
      FROM '{S}/kpi_daily/kpi_radio_3g_daily.parquet' k LEFT JOIN cell_site cs USING (cell) GROUP BY 1, 2""")
    con.execute(f"""
      CREATE TEMP TABLE g2 AS
      SELECT {site} AS site_code, {mi} AS mi,
             avg(cssr_speech_pct) AS s2_cssr, avg(drop_rate_speech_pct) AS s2_drop, avg(tch_blocking_pct) AS s2_blocking
      FROM '{S}/kpi_daily/kpi_radio_2g_daily.parquet' k LEFT JOIN cell_site cs USING (cell) GROUP BY 1, 2""")
    # hourly: the organisers' root-cause code. rca 1 is NORMAL in both dictionaries.
    con.execute(f"""
      CREATE TEMP TABLE gh AS
      SELECT {site} AS site_code, {mi} AS mi,
             avg((rca_id <> 1)::INT) AS h_not_normal_share, avg(degradation_flag) AS h_degraded_share,
             avg(site_down_flag) AS h_site_down_share, sum(site_down_flag) AS h_site_down_hours,
             avg(dl_prb_load_pct) FILTER (busy_hour = 1) AS h_busy_prb,
             avg(dl_user_thr_mbps) FILTER (busy_hour = 1) AS h_busy_thr
      FROM read_parquet('{S}/kpi_hourly/*.parquet', union_by_name = true) k LEFT JOIN cell_site cs USING (cell) GROUP BY 1, 2""")
    out = paths.FEATURES / "site_month.parquet"
    con.execute(f"""
      COPY (
        SELECT * FROM g4 FULL JOIN g5 USING (site_code, mi) FULL JOIN g3 USING (site_code, mi)
                 FULL JOIN g2 USING (site_code, mi) FULL JOIN gh USING (site_code, mi)
        WHERE site_code IS NOT NULL
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    rows, sites, months = con.execute(f"SELECT count(*), count(DISTINCT site_code), count(DISTINCT mi) FROM '{out}'").fetchone()
    write_log("site_month", {"rows": rows, "sites": sites, "months": months, "seconds": round(time.time() - t0, 1)})
    print(f"site_month rows={rows:,} sites={sites:,} months={months} {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
