"""D9 · QoS per cell-day class, per site-day and per site-week (plan Part F2).

Step 1  each KPI of each cell-day → good (1) / degraded (0.5) / bad (0), thresholds from
        config/thresholds.yaml (team proposal until the organisers' dictionary arrives).
        5G ``drb_drop_rate_pct`` uses frozen national percentiles (P50, P85).
        Incident minutes per site-day (incidents_sites) count under availability.
Step 2  family note = 100 × Σ w·class / Σ w, cells weighted by their traffic relative to the
        median cell of the same technology (clipped to [0.05, 20]) so empty cells do not dominate.
        Site QoS = 0.40 availability + 0.35 saturation + 0.25 coverage (renormalised when a family is missing).
Step 3  probable cause = the lowest family if below 80, else "none".
Step 4  a site-week is degraded when QoS < 65 on at least 3 days; Rec = degraded weeks among the last 4 / 4.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.config import band_sql, thresholds
from pipeline.common.db import connect, step, write

KPI_BY_TECHNO = {
    "2g": ["integrity_pct", "cssr_speech_pct", "tch_blocking_pct", "drop_rate_speech_pct", "ho_sr_pct"],
    "3g": ["integrity_pct", "radio_congestion_pct", "code_congestion_pct"],
    "4g": ["integrity_pct", "cssr_pct", "dl_prb_load_pct", "dl_user_thr_mbps", "avg_cqi", "drop_rate_pct", "intra_ho_sr_pct"],
    "5g": ["integrity_pct", "sgnb_add_sr_pct", "dl_prb_load_pct", "dl_user_thr_kbps", "avg_cqi", "drb_drop_rate_pct"],
}


def main() -> dict[str, int]:
    con = connect()
    cfg = thresholds()["qos"]
    kpis = cfg["kpis"]
    fw = cfg["family_weights"]
    kd = f"read_parquet('{paths.SLIM}/kpi_daily/*/*.parquet', hive_partitioning = true, union_by_name = true)"

    p50, p85 = con.execute(f"""SELECT quantile_cont(drb_drop_rate_pct, 0.5), quantile_cont(drb_drop_rate_pct, 0.85)
                               FROM {kd} WHERE techno = '5g' AND drb_drop_rate_pct IS NOT NULL""").fetchone()
    print(f"    5G drb_drop_rate_pct frozen percentiles: P50={p50:.3f} P85={p85:.3f}")
    dyn = {"drb_drop_rate_pct": {"family": "coverage", "good": p50, "bad": p85, "higher_is_better": False}}

    selects = []
    for t, names in KPI_BY_TECHNO.items():
        for k in names:
            spec = dyn.get(k) or kpis[k]
            selects.append(f"SELECT date, site_code, cell, w, '{k}' AS kpi, '{spec['family']}' AS family, {band_sql(k, spec)} AS cls "
                           f"FROM cells WHERE techno = '{t}'")
    union = "\nUNION ALL ".join(selects)
    inc = kpis["incident_minutes"]

    out = {}
    with step("marts/qos_site_day"):
        con.execute(f"""
        CREATE TEMP TABLE cells AS
        SELECT k.*, greatest(0.05, least(20, traffic / nullif(median(traffic) OVER (PARTITION BY techno), 0))) AS w_raw
        FROM {kd} k WHERE site_code IS NOT NULL""")
        con.execute("ALTER TABLE cells ADD COLUMN w DOUBLE; UPDATE cells SET w = coalesce(w_raw, 1.0)")
        out["qos_site_day"] = write(con, f"""
        WITH ev AS ({union}),
        inc AS (
            SELECT s.site_code, d.day::DATE AS date,
                   sum(greatest(0, datediff('minute', greatest(s.date_debut, d.day), least(coalesce(s.date_fin, s.date_debut + INTERVAL 1 DAY), d.day + INTERVAL 1 DAY)))) AS incident_minutes
            FROM read_parquet('{paths.slim('incidents_sites')}') s,
                 LATERAL (SELECT unnest(generate_series(date_trunc('day', s.date_debut), date_trunc('day', coalesce(s.date_fin, s.date_debut)), INTERVAL 1 DAY)) AS day) d
            GROUP BY 1, 2),
        site_w AS (SELECT site_code, date, avg(w) AS w FROM cells GROUP BY 1, 2),
        inc_ev AS (
            SELECT sw.site_code, sw.date, sw.w, coalesce(i.incident_minutes, 0) AS incident_minutes,
                   {band_sql('coalesce(i.incident_minutes, 0)', inc)} AS cls
            FROM site_w sw LEFT JOIN inc i USING (site_code, date)),
        fam AS (
            SELECT site_code, date, family, 100 * sum(w * cls) / nullif(sum(w) FILTER (WHERE cls IS NOT NULL), 0) AS note,
                   count(cls) AS n_eval, count_if(cls = 0) AS n_bad
            FROM (SELECT site_code, date, w, family, cls FROM ev
                  UNION ALL SELECT site_code, date, w, 'availability', cls FROM inc_ev)
            GROUP BY 1, 2, 3),
        wide AS (
            SELECT site_code, date,
                   max(note) FILTER (WHERE family = 'availability') AS availability,
                   max(note) FILTER (WHERE family = 'saturation') AS saturation,
                   max(note) FILTER (WHERE family = 'coverage') AS coverage,
                   sum(n_eval) AS n_eval, sum(n_bad) AS n_bad
            FROM fam GROUP BY 1, 2)
        SELECT w.site_code, w.date, round(availability, 1) AS availability, round(saturation, 1) AS saturation,
               round(coverage, 1) AS coverage,
               round((coalesce({fw['availability']} * availability, 0) + coalesce({fw['saturation']} * saturation, 0) + coalesce({fw['coverage']} * coverage, 0))
                 / nullif({fw['availability']} * (availability IS NOT NULL)::INT + {fw['saturation']} * (saturation IS NOT NULL)::INT + {fw['coverage']} * (coverage IS NOT NULL)::INT, 0), 1) AS qos,
               CASE WHEN least(coalesce(availability, 101), coalesce(saturation, 101), coalesce(coverage, 101)) >= {cfg['cause_below']['value']} THEN 'none'
                    WHEN coalesce(availability, 101) <= least(coalesce(saturation, 101), coalesce(coverage, 101)) THEN 'availability'
                    WHEN coalesce(saturation, 101) <= coalesce(coverage, 101) THEN 'saturation'
                    ELSE 'coverage' END AS probable_cause,
               coalesce(i.incident_minutes, 0) AS incident_minutes, n_eval, n_bad
        FROM wide w LEFT JOIN inc_ev i USING (site_code, date)""", paths.mart("qos_site_day"))

    with step("marts/qos_site_week"):
        days = cfg["degraded_week_days_below_65"]["value"]
        nweeks = cfg["recurrence_weeks"]["value"]
        out["qos_site_week"] = write(con, f"""
        WITH w AS (
            SELECT site_code, date_trunc('week', date)::DATE AS week_start, strftime(date, '%G-W%V') AS week,
                   count(*) AS days, count_if(qos < 65) AS days_below_65, round(avg(qos), 1) AS qos,
                   mode(probable_cause) AS probable_cause
            FROM read_parquet('{paths.mart('qos_site_day')}') GROUP BY 1, 2, 3)
        SELECT *, days_below_65 >= {days} AS degraded,
               round(avg((days_below_65 >= {days})::INT) OVER (PARTITION BY site_code ORDER BY week_start ROWS BETWEEN {nweeks - 1} PRECEDING AND CURRENT ROW), 2) AS rec
        FROM w""", paths.mart("qos_site_week"))

    print(con.execute(f"""SELECT strftime(date, '%Y-%m') AS month, count(*) AS site_days, round(avg(qos), 1) AS mean_qos,
            round(count_if(qos < 65) / count(*), 3) AS share_below_65, round(avg(availability),1) av, round(avg(saturation),1) sat, round(avg(coverage),1) cov
        FROM read_parquet('{paths.mart('qos_site_day')}') GROUP BY 1 ORDER BY 1""").df().to_string())
    print(con.execute(f"SELECT probable_cause, count(*) FROM read_parquet('{paths.mart('qos_site_day')}') GROUP BY 1 ORDER BY 2 DESC").fetchall())
    return out


if __name__ == "__main__":
    main()
