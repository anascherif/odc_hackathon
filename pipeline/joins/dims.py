"""D5b. Reference tables: cells and customers.

    python -m pipeline.joins.dims

dim_cell     : one row per cell of the inventory, with its site
dim_customer : one row per customer of the BSS files, described by their latest month,
               with a short stable reference for the UI and the agent (never the hash)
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
      COPY (
        SELECT cell_name,
               coalesce(any_value(site_code), CASE WHEN regexp_matches(cell_name, '^Z[0-9]{{2}}_[0-9]{{4}}') THEN left(cell_name, 8) END) AS site_code,
               any_value(techno) AS techno, any_value(bande) AS bande, max(active) AS active,
               (any_value(site_code) IS NULL)::INT AS site_from_name
        FROM '{S}/inv_cells.parquet' GROUP BY 1
      ) TO '{paths.mart("dim_cell")}' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"""
      COPY (
        WITH b AS (
          SELECT *, row_number() OVER (PARTITION BY msisdn ORDER BY month DESC) AS rn,
                 TRY_CAST(revenu_total AS DOUBLE) AS rev, TRY_CAST(flag_30 AS DOUBLE) AS f30
          FROM '{S}/bss_month.parquet'
        ), agg AS (
          SELECT msisdn, min(month) AS first_month, max(month) AS last_month, count(*) AS months_observed,
                 arg_max(site, month) FILTER (site IS NOT NULL) AS home_site,
                 arg_max(localisation, month) FILTER (localisation IS NOT NULL) AS localisation,
                 -- value: mean monthly revenue over the last 3 months with any revenue (mobile); Maxbox revenue is empty in the lot
                 avg(rev) FILTER (rn <= 3) AS value_month_3
          FROM b GROUP BY 1
        )
        SELECT 'C-' || lpad(CAST(row_number() OVER (ORDER BY b.msisdn) AS VARCHAR), 6, '0') AS customer_ref,
               b.msisdn, CASE WHEN b.ligne_pdt = 'Mobile' THEN 'mobile' ELSE 'maxbox' END AS product,
               b.ligne_pdt, b.type_offre, b.offer_name, b.prgname, b.entity_type_name,
               TRY_CAST(b.life_time AS DOUBLE) AS life_time, b.contract_status, b.f30 AS flag_30,
               agg.home_site, agg.localisation, agg.first_month, agg.last_month, agg.months_observed,
               agg.value_month_3 AS value_month,
               (TRY_CAST(b.life_time AS DOUBLE) <= 3)::INT AS is_new
        FROM b JOIN agg USING (msisdn) WHERE b.rn = 1
      ) TO '{paths.mart("dim_customer")}' (FORMAT parquet, COMPRESSION zstd)""")
    cells, from_name = con.execute(f"SELECT count(*), sum(site_from_name) FROM '{paths.mart('dim_cell')}'").fetchone()
    cust = con.execute(f"SELECT product, count(*), count(home_site) FROM '{paths.mart('dim_customer')}' GROUP BY 1 ORDER BY 1").fetchall()
    write_log("dims", {"cells": cells, "cells_site_from_name": from_name, "customers_by_product": cust, "seconds": round(time.time() - t0, 1)})
    print(f"dim_cell rows={cells:,} (site from name: {from_name})  dim_customer {cust}")


if __name__ == "__main__":
    main()
