"""D7 · Cells each customer really used, with usage shares (plan Part C, F2 step 5).

Events = user-plane sessions + voice calls (initial and last cell) over the SmartCare window.
Site: inventory first, else the 8-character prefix of a standard cell name.
Also reports how often the most-used site differs from the BSS home site.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.db import connect, step, write

UP = paths.SLIM / "up_agg"
VO = paths.SLIM / "voice_agg"


def main() -> dict[str, int]:
    con = connect()
    out = {}
    with step("marts/customer_cells"):
        out["customer_cells"] = write(con, f"""
            WITH ev AS (
                SELECT msisdn, cell, sum(sessions) AS n FROM read_parquet('{UP}/up_cells/*/*.parquet', hive_partitioning = true) GROUP BY 1, 2
                UNION ALL
                SELECT msisdn, cell, sum(calls) FROM read_parquet('{VO}/voice_cells.parquet') GROUP BY 1, 2),
            c AS (SELECT msisdn, cell AS cell_name, sum(n) AS n_events FROM ev GROUP BY 1, 2)
            SELECT c.msisdn, c.cell_name,
                   coalesce(d.site_code, CASE WHEN regexp_matches(c.cell_name, '^Z[0-9]{{2}}_[0-9]{{4}}') THEN left(c.cell_name, 8) END) AS site_code,
                   d.techno, c.n_events, c.n_events / sum(c.n_events) OVER (PARTITION BY c.msisdn) AS usage_share
            FROM c LEFT JOIN read_parquet('{paths.mart('dim_cell')}') d USING (cell_name)""", paths.mart("customer_cells"))
    stats = con.execute(f"""
        WITH s AS (SELECT msisdn, site_code, sum(usage_share) AS share FROM read_parquet('{paths.mart('customer_cells')}')
                   WHERE site_code IS NOT NULL GROUP BY 1, 2 QUALIFY row_number() OVER (PARTITION BY msisdn ORDER BY share DESC) = 1)
        SELECT count(*) AS customers_with_cells, count(d.msisdn) AS in_bss, count(d.home_site) AS with_home_site,
               count_if(d.home_site IS NOT NULL AND d.home_site <> s.site_code) / nullif(count(d.home_site), 0) AS top_site_differs_from_home
        FROM s LEFT JOIN read_parquet('{paths.mart('dim_customer')}') d USING (msisdn)""").df()
    print(stats.to_string())
    stats.to_parquet(paths.MARTS / "customer_cells_stats.parquet")
    return out


if __name__ == "__main__":
    main()
