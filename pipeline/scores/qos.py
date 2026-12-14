"""D9. Network score (QoS) per cell, site and customer (plan Part F2).

    python -m pipeline.scores.qos

Each KPI of each cell-day is classed good / degraded / bad with the thresholds of config/thresholds.yaml.
Family note = 100 x (good + 0.5 x degraded) / eligible, each cell weighted by its users.
Site QoS = 0.40 availability + 0.35 saturation + 0.25 coverage (a family with no KPI gives its weight to the others).
One method for all days, so months are comparable. The organisers' hourly root-cause code refines the cause.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, write_log

FAMS = ("availability", "saturation", "coverage")
# hourly root-cause labels grouped into the brief's three families
RCA_FAMILY = {
    "saturation": ["CONGESTION", "DL_PRB", "UL_PRB", "LOW_THROUGHPUT", "LOW_UL_THROUGHPUT", "HIGH_DELAY", "CAPACITY"],
    "availability": ["SITE_DOWN", "SITE_TRAFFIC_COLLAPSE", "S1_ACCESS", "RRC_ACCESS", "ERAB_SETUP", "RACH_ACCESS", "DRB_SETUP", "SGNB_ADDITION", "TRANSPORT"],
    "coverage": ["RADIO_QUALITY", "MOBILITY", "DROP_RATE", "DRB_DROP", "ABNORMAL_RELEASE", "RADIO_OTHER", "UE_CAPABILITY"],
}


def fam_score(prefix: str = "") -> str:
    w = thresholds()["qos"]["family_weights"]
    num = " + ".join(f"coalesce({prefix}{f} * {w[f]}, 0)" for f in FAMS)
    den = " + ".join(f"(CASE WHEN {prefix}{f} IS NOT NULL THEN {w[f]} ELSE 0 END)" for f in FAMS)
    return f"({num}) / nullif({den}, 0)"


def main() -> None:
    Q = thresholds()["qos"]
    con = connect()
    t0 = time.time()
    S = paths.SLIM
    con.execute(f"CREATE TEMP TABLE cs AS SELECT cell_name AS cell, site_code FROM '{paths.mart('dim_cell')}'")
    parts = []
    for techno, spec in Q["kpis"].items():
        f = f"'{S}/kpi_daily/kpi_radio_{techno}_daily.parquet'"
        for fam, col, good, deg, higher in spec["rules"]:
            if higher:
                cls = f"CASE WHEN {col} >= {good} THEN 1.0 WHEN {col} >= {deg} THEN 0.5 ELSE 0.0 END"
            else:
                cls = f"CASE WHEN {col} <= {good} THEN 1.0 WHEN {col} <= {deg} THEN 0.5 ELSE 0.0 END"
            parts.append(f"SELECT cell, date, '{techno}' AS techno, '{fam}' AS family, '{col}' AS kpi, "
                         f"greatest(coalesce({spec['weight']}, 0), 1.0) AS w, {cls} AS cls FROM {f} WHERE {col} IS NOT NULL")
    con.execute("CREATE TEMP TABLE ind AS " + " UNION ALL ".join(parts))
    fam_cols = ", ".join(f"100.0 * sum(w * cls) FILTER (family = '{f}') / nullif(sum(w) FILTER (family = '{f}'), 0) AS {f}" for f in FAMS)
    con.execute(f"""
      CREATE TEMP TABLE cell_day AS
      SELECT i.cell, i.date, any_value(i.techno) AS techno,
             coalesce(cs.site_code, CASE WHEN regexp_matches(i.cell, '^Z[0-9]{{2}}_[0-9]{{4}}') THEN left(i.cell, 8) END) AS site_code,
             max(w) AS w, {fam_cols}
      FROM ind i LEFT JOIN cs USING (cell) GROUP BY 1, 2, 4""")
    con.execute(f"COPY (SELECT *, {fam_score()} AS qos FROM cell_day) TO '{paths.mart('qos_cell_day')}' (FORMAT parquet, COMPRESSION zstd)")

    # incident minutes per site and day (an incident can span several days)
    inc = Q["incident_minutes"]
    con.execute(f"""
      CREATE TEMP TABLE inc_day AS
      WITH i AS (SELECT site_code, TRY_CAST(date_debut AS TIMESTAMP) AS s,
                        coalesce(TRY_CAST(date_fin AS TIMESTAMP), TRY_CAST(date_debut AS TIMESTAMP)) AS e
                 FROM '{S}/incidents_sites.parquet'),
           d AS (SELECT site_code, s, e, unnest(generate_series(s::DATE, least(e::DATE, s::DATE + 60), INTERVAL 1 DAY))::DATE AS date
                 FROM i WHERE s IS NOT NULL AND e >= s)
      SELECT site_code, date, count(*) AS incidents,
             sum(date_diff('minute', greatest(s, date::TIMESTAMP), least(e, date::TIMESTAMP + INTERVAL 1 DAY))) AS incident_min
      FROM d GROUP BY 1, 2""")
    # worst KPIs of the day, for the side panel
    con.execute(f"""
      CREATE TEMP TABLE kpi_site AS
      SELECT coalesce(cs.site_code, left(i.cell, 8)) AS site_code, i.date, i.family, i.kpi,
             100.0 * sum(i.w * i.cls) / sum(i.w) AS note
      FROM ind i LEFT JOIN cs USING (cell) GROUP BY 1, 2, 3, 4""")
    con.execute(f"""
      CREATE TEMP TABLE site_day AS
      WITH a AS (
        SELECT c.site_code, c.date,
               {", ".join(f"sum(c.w * c.{f}) / nullif(sum(c.w) FILTER (c.{f} IS NOT NULL), 0) AS {f}_kpi" for f in FAMS)},
               sum(c.w) AS users, count(*) AS cells
        FROM cell_day c WHERE c.site_code IS NOT NULL GROUP BY 1, 2
      ), b AS (
        SELECT a.site_code, a.date, a.users, a.cells, coalesce(i.incidents, 0) AS incidents, coalesce(i.incident_min, 0) AS incident_min,
               -- the incident indicator counts as one more availability KPI of the site
               (coalesce(a.availability_kpi, 100) * 2 + CASE WHEN coalesce(i.incident_min, 0) <= {inc['good']} THEN 100.0
                    WHEN i.incident_min <= {inc['degraded']} THEN 50.0 ELSE 0.0 END) / 3.0 AS availability,
               a.saturation_kpi AS saturation, a.coverage_kpi AS coverage
        FROM a LEFT JOIN inc_day i USING (site_code, date)
      )
      SELECT b.*, {fam_score('b.')} AS qos FROM b""")
    cause_below = Q["cause_below"]
    con.execute(f"""
      COPY (
        SELECT s.*,
               CASE WHEN least(availability, coalesce(saturation, 100), coalesce(coverage, 100)) >= {cause_below} THEN 'none'
                    WHEN availability <= coalesce(saturation, 100) AND availability <= coalesce(coverage, 100) THEN 'availability'
                    WHEN coalesce(saturation, 100) <= coalesce(coverage, 100) THEN 'saturation' ELSE 'coverage' END AS probable_cause,
               k.degraded_kpis
        FROM site_day s
        LEFT JOIN (SELECT site_code, date, string_agg(kpi, ', ' ORDER BY note) FILTER (note < {cause_below}) AS degraded_kpis
                   FROM kpi_site GROUP BY 1, 2) k USING (site_code, date)
      ) TO '{paths.mart('qos_site_day')}' (FORMAT parquet, COMPRESSION zstd)""")

    # recurrence: a week is degraded when at least N days are under the threshold
    con.execute(f"""
      COPY (
        WITH w AS (
          SELECT site_code, date_trunc('week', date)::DATE AS week, avg(qos) AS qos,
                 count(*) FILTER (qos < {Q['degraded_below']}) AS bad_days, count(*) AS days
          FROM site_day GROUP BY 1, 2
        )
        SELECT *, (bad_days >= {Q['degraded_days_per_week']})::INT AS degraded,
               avg((bad_days >= {Q['degraded_days_per_week']})::INT) OVER (PARTITION BY site_code ORDER BY week ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) AS rec
        FROM w
      ) TO '{paths.mart('qos_site_week')}' (FORMAT parquet, COMPRESSION zstd)""")

    # hourly root cause (August to November): hours per family and site-day, for the cause label
    like = lambda words: " OR ".join(f"d.libelle LIKE '{w}%'" for w in words)
    con.execute(f"""
      COPY (
        WITH d AS (SELECT techno, code::INT AS code, libelle FROM '{S}/dict_kpi_hourly.parquet' WHERE colonne = 'rca_id'),
        h AS (
          SELECT k.cell, k.date, k.rca_id, CASE WHEN k.cell LIKE '%\\_DB%' ESCAPE '\\' THEN '5G' ELSE '4G' END AS techno_guess
          FROM read_parquet('{S}/kpi_hourly/kpi_4g_hourly_*.parquet') k WHERE k.rca_id <> 1
        )
        SELECT coalesce(cs.site_code, left(h.cell, 8)) AS site_code, h.date,
               count(*) AS bad_hours,
               count(*) FILTER ({like(RCA_FAMILY['saturation'])}) AS saturation_hours,
               count(*) FILTER ({like(RCA_FAMILY['availability'])}) AS availability_hours,
               count(*) FILTER ({like(RCA_FAMILY['coverage'])}) AS coverage_hours,
               mode(d.libelle) AS main_rca
        FROM h JOIN d ON d.techno = '4G' AND d.code = h.rca_id LEFT JOIN cs USING (cell)
        GROUP BY 1, 2
      ) TO '{paths.mart('rca_site_day')}' (FORMAT parquet, COMPRESSION zstd)""")

    res = con.execute(f"""SELECT date_trunc('month', date)::DATE AS m, count(*), round(avg(qos), 1),
                                 round(100 * avg((qos < 65)::INT), 2), round(100 * avg((qos < 80)::INT), 2)
                          FROM '{paths.mart('qos_site_day')}' GROUP BY 1 ORDER BY 1""").fetchall()
    causes = con.execute(f"SELECT probable_cause, count(*) FROM '{paths.mart('qos_site_day')}' GROUP BY 1 ORDER BY 2 DESC").fetchall()
    write_log("qos", {"by_month": res, "causes": causes, "seconds": round(time.time() - t0, 1)})
    print("month, site-days, mean QoS, % under 65, % under 80")
    for r in res:
        print("  ", r)
    print("causes:", causes, f"{time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
