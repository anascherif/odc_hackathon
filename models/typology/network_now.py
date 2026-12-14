"""T2: the state of the network at the moment of the contact (home site).

    python -m models.typology.network_now

Under the first rule only the days before the contact were used. After the organisers' message of 14 December
("everything is allowed") the same day, the same hour and what follows can be used too, and it is the physically
meaningful information for the three large technical codes (connection failure, slowness, disconnection):
  - daily KPIs of the home site on the day of the contact and the day after, against the site's own previous week;
  - hourly 4G and 5G KPIs of the home site in the hour of the contact and the three hours before and after
    (hourly files exist for August to November only);
  - incidents on the home site: ongoing at the contact, opened in the following 6 and 24 hours, and the family,
    criticality and size of the nearest one.
No label of any contact is used, so there is nothing here a training contact has and a test contact lacks.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.db import connect, write_log

DAY = ["d4_prb", "d4_prb_max", "d4_thr", "d4_thr_min", "d4_drop", "d4_cssr", "d4_cqi", "d4_users", "d4_integrity_bad",
       "d5_prb", "d5_thr", "d5_drop", "d5_access", "d5_users", "d5_integrity_bad",
       "dh_not_normal", "dh_site_down_hours", "dh_degraded", "dh_busy_prb"]
H4 = {"prb": "avg(dl_prb_load_pct)", "prb_max": "max(dl_prb_load_pct)", "thr": "avg(dl_user_thr_mbps)", "thr_min": "min(dl_user_thr_mbps)",
      "drop": "avg(drop_rate_pct)", "rrc": "avg(rrc_sr_pct)", "erab": "avg(erab_sr_pct)", "degraded": "avg(degradation_flag)",
      "down": "max(site_down_flag)", "not_normal": "avg((rca_id <> 1)::INT)", "congested": "avg(congested_cell_rate_pct)",
      "users": "sum(avg_rrc_users)", "delay": "avg(dl_radio_delay_ms)"}
H5 = {"prb": "avg(dl_prb_load_pct)", "thr": "avg(dl_user_thr_mbps)", "congestion": "avg(congestion_flag)", "access": "avg(sgnb_add_sr_pct)",
      "drop": "avg(nsa_drb_drop_rate_pct)", "degraded": "avg(degradation_flag)", "down": "max(site_down_flag)",
      "not_normal": "avg((rca_id <> 1)::INT)", "users": "sum(avg_rrc_users)", "delay": "avg(service_delay_ms)"}


def main() -> None:
    con = connect()
    t0 = time.time()
    S, F = paths.SLIM, paths.FEATURES
    con.execute(f"""
      CREATE TEMP TABLE c AS
      SELECT contact_id, home_site, ts, es, (es // 3600) * 3600 AS hs0
      FROM '{F}/contact_context.parquet' WHERE in_task = 1 AND home_site IS NOT NULL""")
    # 1. daily
    sd = f"'{F}/site_day.parquet'"
    day_cols = ", ".join(f"d0.{k} AS d0_{k}, d1.{k} AS d1_{k}" for k in DAY)
    con.execute(f"""
      CREATE TEMP TABLE f_day AS
      SELECT c.contact_id, {day_cols},
             d0.d4_prb - d0.d4_prb_d7 AS d0_prb_jump, d0.d4_thr / nullif(d0.d4_thr_d7, 0) AS d0_thr_ratio,
             d0.d4_users / nullif(d0.d4_users_d7, 0) AS d0_users_ratio, d0.d4_drop - d0.d4_drop_d7 AS d0_drop_jump,
             d0.d5_prb - d0.d5_prb_d7 AS d0_prb5_jump, d0.d5_thr / nullif(d0.d5_thr_d7, 0) AS d0_thr5_ratio,
             d0.dh_not_normal - d0.dh_not_normal_d7 AS d0_not_normal_jump,
             d1.d4_thr / nullif(d0.d4_thr, 0) AS d1_vs_d0_thr, d1.d4_prb - d0.d4_prb AS d1_vs_d0_prb
      FROM c LEFT JOIN {sd} d0 ON d0.site_code = c.home_site AND d0.date = c.ts::DATE
             LEFT JOIN {sd} d1 ON d1.site_code = c.home_site AND d1.date = c.ts::DATE + INTERVAL 1 DAY""")
    # 2. hourly, per site and hour
    con.execute(f"""
      CREATE TEMP TABLE cell_site AS
      SELECT cell_name AS cell, any_value(site_code) AS site_code FROM '{S}/inv_cells.parquet' WHERE site_code IS NOT NULL GROUP BY 1""")
    site = "coalesce(cs.site_code, CASE WHEN regexp_matches(k.cell, '^Z[0-9]{2}_[0-9]{4}') THEN left(k.cell, 8) END)"
    for tag, spec in (("4g", H4), ("5g", H5)):
        cols = ", ".join(f"{expr} AS {k}" for k, expr in spec.items())
        con.execute(f"""
          CREATE TEMP TABLE h{tag[0]} AS
          SELECT {site} AS site_code, (epoch(k.date::TIMESTAMP) + k.hour * 3600)::BIGINT AS hs, {cols}
          FROM read_parquet('{S}/kpi_hourly/kpi_{tag}_hourly_*.parquet', union_by_name = true) k LEFT JOIN cell_site cs USING (cell)
          GROUP BY 1, 2""")
        g = tag[0]
        exact = ", ".join(f"max(h.{k}) FILTER (h.hs = c.hs0) AS n{g}_{k}_h0" for k in spec)
        around = ", ".join(
            [f"avg(h.{k}) FILTER (h.hs < c.hs0) AS n{g}_{k}_before, avg(h.{k}) FILTER (h.hs > c.hs0) AS n{g}_{k}_after" for k in ("prb", "thr", "degraded", "not_normal")]
            + [f"max(h.down) AS n{g}_down_any", f"max(h.prb) AS n{g}_prb_peak", f"min(h.thr) AS n{g}_thr_low", f"count(*) AS n{g}_hours"])
        con.execute(f"""
          CREATE TEMP TABLE f_h{g} AS
          SELECT c.contact_id, {exact}, {around}
          FROM c JOIN h{g} h ON h.site_code = c.home_site AND h.hs BETWEEN c.hs0 - 10800 AND c.hs0 + 10800 GROUP BY 1""")
    # 3. incidents around the contact
    con.execute(f"""
      CREATE TEMP TABLE inc AS
      SELECT s.site_code, epoch(s.date_debut) AS s0, epoch(s.date_fin) AS e0, i.type, i.famille, i.sous_famille, i.criticite,
             i.nb_sites, i.duree_min
      FROM '{S}/incidents_sites.parquet' s LEFT JOIN '{S}/incidents.parquet' i USING (incident_id) WHERE s.date_debut IS NOT NULL""")
    con.execute("""
      CREATE TEMP TABLE f_inc AS
      SELECT c.contact_id,
             count(*) FILTER (i.s0 <= c.es AND (i.e0 IS NULL OR i.e0 >= c.es)) AS inc_now,
             count(*) FILTER (i.s0 > c.es AND i.s0 <= c.es + 21600) AS inc_next_6h,
             count(*) FILTER (i.s0 > c.es AND i.s0 <= c.es + 86400) AS inc_next_24h,
             count(*) FILTER (i.e0 < c.es AND i.e0 >= c.es - 21600) AS inc_ended_6h_before,
             min(abs(i.s0 - c.es)) AS inc_nearest_secs,
             arg_min(i.famille, abs(i.s0 - c.es)) AS inc_nearest_famille, arg_min(i.sous_famille, abs(i.s0 - c.es)) AS inc_nearest_sous_famille,
             arg_min(i.criticite, abs(i.s0 - c.es)) AS inc_nearest_criticite, arg_min(i.type, abs(i.s0 - c.es)) AS inc_nearest_type,
             arg_min(i.nb_sites, abs(i.s0 - c.es)) AS inc_nearest_nb_sites, arg_min(i.duree_min, abs(i.s0 - c.es)) AS inc_nearest_minutes,
             max(i.nb_sites) FILTER (i.s0 <= c.es AND (i.e0 IS NULL OR i.e0 >= c.es)) AS inc_now_nb_sites
      FROM c JOIN inc i ON i.site_code = c.home_site AND i.s0 BETWEEN c.es - 604800 AND c.es + 172800 GROUP BY 1""")
    out = F / "typology_network.parquet"
    con.execute(f"""
      COPY (SELECT c.contact_id, f_day.* EXCLUDE (contact_id), f_h4.* EXCLUDE (contact_id), f_h5.* EXCLUDE (contact_id), f_inc.* EXCLUDE (contact_id)
            FROM c LEFT JOIN f_day USING (contact_id) LEFT JOIN f_h4 USING (contact_id) LEFT JOIN f_h5 USING (contact_id) LEFT JOIN f_inc USING (contact_id))
      TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    r = con.execute(f"""SELECT count(*), avg((d0_d4_prb IS NOT NULL)::INT), avg((n4_prb_h0 IS NOT NULL)::INT), avg((n5_prb_h0 IS NOT NULL)::INT),
                               avg((inc_nearest_secs IS NOT NULL)::INT), avg((inc_now > 0)::INT), avg((inc_next_24h > 0)::INT) FROM '{out}'""").fetchone()
    cols = len(con.execute(f"DESCRIBE SELECT * FROM '{out}'").fetchall()) - 1
    write_log("typology_network", {"rows": r[0], "columns": cols, "with_day": r[1], "with_hour_4g": r[2], "with_hour_5g": r[3],
                                   "with_incident_within_a_week": r[4], "seconds": round(time.time() - t0, 1)})
    print(f"typology_network rows={r[0]:,} columns={cols} | same-day KPIs {r[1]:.2f} | hour 4G {r[2]:.2f} | hour 5G {r[3]:.2f} | "
          f"incident within a week {r[4]:.2f} | incident ongoing {r[5]:.3f} | incident in next 24 h {r[6]:.3f} | {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
