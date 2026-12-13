"""Site KPI digest over the last 30 KPI days, the input of the recommended-action engine (task B5).

Per site: radio load, user throughput, CQI and users of 4G/5G cells (traffic-weighted), 2G/3G
congestion, and how many cells are congested on at least 3 days (the reference engine's
site-wide saturation guard: ≥ 60 % of the cells, ≥ 3 days).
Congested cell-day (reference ``is_congested``): PRB ≥ 90, or PRB ≥ 80 and throughput < 4 Mbps,
or users > 4 and PRB ≥ 70, or throughput < 4 Mbps and PRB ≥ 70.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.db import connect, step, write

FROM = "2026-11-11"


def main() -> dict[str, int]:
    con = connect()
    k = paths.SLIM / "kpi_daily"
    with step("marts/site_kpis_30d"):
        n = write(con, f"""
        WITH lte AS (
            SELECT site_code, cell, techno, traffic, dl_prb_load_pct AS prb, dl_user_thr_mbps * 1000 AS thr_kbps, avg_cqi AS cqi,
                   avg_rrc_users AS users
            FROM read_parquet('{k}/techno=4g/part.parquet') WHERE date >= DATE '{FROM}'
            UNION ALL
            SELECT site_code, cell, techno, traffic, dl_prb_load_pct, dl_user_thr_kbps, avg_cqi, avg_nsa_users
            FROM read_parquet('{k}/techno=5g/part.parquet') WHERE date >= DATE '{FROM}'),
        cd AS (
            SELECT *, (prb >= 90 OR (prb >= 80 AND thr_kbps < 4000) OR (users > 4 AND prb >= 70) OR (thr_kbps < 4000 AND prb >= 70)) AS congested
            FROM lte),
        cells AS (SELECT site_code, cell, count_if(congested) AS congested_days FROM cd GROUP BY 1, 2),
        legacy AS (
            SELECT site_code, avg(radio_congestion_pct) AS g3_radio_congestion, avg(code_congestion_pct) AS g3_code_congestion,
                   avg(hsdpa_user_thr_kbps) AS g3_thr_kbps
            FROM read_parquet('{k}/techno=3g/part.parquet') WHERE date >= DATE '{FROM}' GROUP BY 1),
        g2 AS (SELECT site_code, avg(tch_blocking_pct) AS g2_tch_blocking, avg(drop_rate_speech_pct) AS g2_drop
               FROM read_parquet('{k}/techno=2g/part.parquet') WHERE date >= DATE '{FROM}' GROUP BY 1),
        s AS (
            SELECT site_code,
                   round(sum(prb * traffic) / nullif(sum(traffic) FILTER (WHERE prb IS NOT NULL), 0), 1) AS prb_load,
                   round(max(prb), 1) AS prb_max,
                   round(sum(thr_kbps * traffic) / nullif(sum(traffic) FILTER (WHERE thr_kbps IS NOT NULL), 0)) AS thr_kbps,
                   round(avg(cqi), 2) AS cqi, round(avg(users), 2) AS users,
                   round(avg(congested::INT), 4) AS congested_share
            FROM cd GROUP BY 1)
        SELECT s.*, c.cells, c.congested_cells, round(c.congested_cells / c.cells, 3) AS congested_cell_ratio,
               l.g3_radio_congestion, l.g3_code_congestion, l.g3_thr_kbps, g.g2_tch_blocking, g.g2_drop
        FROM s
        LEFT JOIN (SELECT site_code, count(*) AS cells, count_if(congested_days >= 3) AS congested_cells FROM cells GROUP BY 1) c USING (site_code)
        LEFT JOIN legacy l USING (site_code) LEFT JOIN g2 g USING (site_code)
        WHERE s.site_code IS NOT NULL""", paths.mart("site_kpis_30d"))
    return {"site_kpis_30d": n}


if __name__ == "__main__":
    main()
