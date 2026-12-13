"""D6 · Data-quality report: join rates and coverage the Trust screen shows (``marts/quality_report``).

One row per check: name, value (a share or a count), the population it is measured on, a status
(ok ≥ 0.95, watch ≥ 0.80, low otherwise, info for counts) and a note.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.db import connect, step, write

UP = paths.SLIM / "up_agg"
VO = paths.SLIM / "voice_agg"


def main() -> dict[str, int]:
    con = connect()
    m, s = paths.mart, paths.slim
    checks = [
        ("BSS home site found in the inventory", "share",
         f"SELECT avg((d.site_code IS NOT NULL)::INT), count(*) FROM read_parquet('{m('dim_customer')}') c LEFT JOIN read_parquet('{m('dim_site')}') d ON d.site_code = c.home_site WHERE c.home_site IS NOT NULL",
         "customers with a home site"),
        ("Sites matched to a delegation", "share",
         f"SELECT avg((deleg_id IS NOT NULL)::INT), count(*) FROM read_parquet('{m('dim_site')}')", "inventory sites"),
        ("Daily KPI cells matched to the inventory", "share",
         f"SELECT avg((site_match = 'inventory')::INT), count(*) FROM read_parquet('{paths.SLIM / 'kpi_daily'}/*/*.parquet', hive_partitioning = true)", "cell-days"),
        ("User-plane customers found in BSS (mobile)", "share",
         f"SELECT avg((d.msisdn IS NOT NULL)::INT), count(*) FROM (SELECT DISTINCT msisdn FROM read_parquet('{UP}/up_counts/product=mobile/*.parquet')) u LEFT JOIN read_parquet('{m('dim_customer')}') d USING (msisdn)",
         "distinct mobile msisdn in SmartCare"),
        ("User-plane boxes found in BSS (Maxbox)", "share",
         f"SELECT avg((d.msisdn IS NOT NULL)::INT), count(*) FROM (SELECT DISTINCT msisdn FROM read_parquet('{UP}/up_counts/product=maxbox/*.parquet')) u LEFT JOIN read_parquet('{m('dim_customer')}') d USING (msisdn)",
         "distinct Maxbox msisdn in SmartCare"),
        ("Voice customers found in BSS", "share",
         f"SELECT avg((d.msisdn IS NOT NULL)::INT), count(*) FROM (SELECT DISTINCT msisdn FROM read_parquet('{VO}/voice_counts.parquet')) u LEFT JOIN read_parquet('{m('dim_customer')}') d USING (msisdn)",
         "distinct msisdn in voice CDR"),
        ("Cells used matched to a site", "share",
         f"SELECT sum(n_events) FILTER (WHERE site_code IS NOT NULL) / sum(n_events), count(*) FROM read_parquet('{m('customer_cells')}')", "customer × cell rows, weighted by events"),
        ("November customers with a measured global score", "share",
         f"SELECT avg((state = 'measured')::INT), count(*) FROM read_parquet('{m('customer_scores')}')", "November base"),
        ("November customers with a QoS", "share",
         f"SELECT avg((qos IS NOT NULL)::INT), count(*) FROM read_parquet('{m('customer_scores')}')", "November base"),
        ("Complaints with a family (not unclassified)", "share",
         f"SELECT avg((family <> 'unclassified')::INT), count(*) FROM read_parquet('{m('complaints')}')", "contacts"),
        ("Complaint customers found in BSS", "share",
         f"SELECT avg((d.msisdn IS NOT NULL)::INT), count(*) FROM read_parquet('{m('complaints')}') k LEFT JOIN read_parquet('{m('dim_customer')}') d USING (msisdn)", "contacts"),
        ("KPI days in the history", "count",
         f"SELECT count(DISTINCT date), count(*) FROM read_parquet('{m('qos_site_day')}')", "site-days"),
    ]
    rows = []
    for name, kind, sql, pop in checks:
        try:
            v, n = con.execute(sql).fetchone()
        except Exception as e:  # noqa: BLE001 — a missing input is reported, not fatal
            v, n, pop = None, None, f"not computed: {type(e).__name__}"
        status = "info" if kind == "count" else ("missing" if v is None else "ok" if v >= 0.95 else "watch" if v >= 0.80 else "low")
        rows.append((name, kind, None if v is None else float(v), None if n is None else int(n), pop, status))
        print(f"  {status:7s} {name}: {v if v is None or kind == 'count' else f'{v:.1%}'} (n={n})")
    con.execute("CREATE TEMP TABLE q (check_name VARCHAR, kind VARCHAR, value DOUBLE, population BIGINT, population_note VARCHAR, status VARCHAR)")
    con.executemany("INSERT INTO q VALUES (?, ?, ?, ?, ?, ?)", rows)
    with step("marts/quality_report"):
        n = write(con, "SELECT * FROM q", m("quality_report"))
    return {"quality_report": n}


if __name__ == "__main__":
    main()
