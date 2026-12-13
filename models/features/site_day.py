"""Network state of each site, day by day, with its own recent baseline.

    python -m models.features.site_day

One row per site and day (14 February to 10 December). Columns ending in `_d7` are the mean of
the 7 days before that day, so a model can see whether a day is unusual for the site.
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
    con.execute(f"""
      CREATE TEMP TABLE d4 AS
      SELECT {site} AS site_code, k.date,
             avg(dl_prb_load_pct) AS d4_prb, max(dl_prb_load_pct) AS d4_prb_max, avg(dl_user_thr_mbps) AS d4_thr,
             min(dl_user_thr_mbps) AS d4_thr_min, avg(drop_rate_pct) AS d4_drop, avg(cssr_pct) AS d4_cssr,
             avg(avg_cqi) AS d4_cqi, sum(avg_rrc_users) AS d4_users, sum(dl_volume_gb) AS d4_volume_gb,
             avg((integrity_pct < 100)::INT) AS d4_integrity_bad, count(*) AS d4_cells
      FROM '{S}/kpi_daily/kpi_radio_4g_daily.parquet' k LEFT JOIN cell_site cs USING (cell) GROUP BY 1, 2""")
    con.execute(f"""
      CREATE TEMP TABLE d5 AS
      SELECT {site} AS site_code, k.date, avg(dl_prb_load_pct) AS d5_prb, avg(dl_user_thr_kbps) / 1000 AS d5_thr,
             avg(drb_drop_rate_pct) AS d5_drop, avg(sgnb_add_sr_pct) AS d5_access, sum(avg_nsa_users) AS d5_users,
             avg((integrity_pct < 100)::INT) AS d5_integrity_bad
      FROM '{S}/kpi_daily/kpi_radio_5g_daily.parquet' k LEFT JOIN cell_site cs USING (cell) GROUP BY 1, 2""")
    con.execute(f"""
      CREATE TEMP TABLE dh AS
      SELECT {site} AS site_code, k.date, avg((rca_id <> 1)::INT) AS dh_not_normal, sum(site_down_flag) AS dh_site_down_hours,
             avg(degradation_flag) AS dh_degraded, max(dl_prb_load_pct) FILTER (busy_hour = 1) AS dh_busy_prb
      FROM read_parquet('{S}/kpi_hourly/*.parquet', union_by_name = true) k LEFT JOIN cell_site cs USING (cell) GROUP BY 1, 2""")
    con.execute("""
      CREATE TEMP TABLE j AS
      SELECT * FROM d4 FULL JOIN d5 USING (site_code, date) FULL JOIN dh USING (site_code, date) WHERE site_code IS NOT NULL""")
    base = ["d4_prb", "d4_thr", "d4_drop", "d4_cssr", "d4_cqi", "d4_users", "d5_prb", "d5_thr", "d5_drop", "dh_not_normal"]
    w = "PARTITION BY site_code ORDER BY date RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING"
    d7 = ", ".join(f"avg({c}) OVER ({w}) AS {c}_d7" for c in base)
    out = paths.FEATURES / "site_day.parquet"
    con.execute(f"COPY (SELECT j.*, {d7} FROM j) TO '{out}' (FORMAT parquet, COMPRESSION zstd)")
    rows, sites, days = con.execute(f"SELECT count(*), count(DISTINCT site_code), count(DISTINCT date) FROM '{out}'").fetchone()
    write_log("site_day", {"rows": rows, "sites": sites, "days": days, "seconds": round(time.time() - t0, 1)})
    print(f"site_day rows={rows:,} sites={sites:,} days={days} {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
