"""D5 · Dimensions: dim_site, dim_cell, dim_customer.

dim_customer is the customer's latest BSS month (offer, home site, lifetime) plus a
short stable display reference ``customer_ref`` (``C-`` + 6 digits, from a hash of the
msisdn so it never changes between runs). Value columns are added by the behaviour
stage (plan Part F3).
"""

from __future__ import annotations

import pandas as pd

from pipeline.common import paths
from pipeline.common.db import connect, step, write
from pipeline.joins.geo import DelegationMatcher


def build_dim_site(con) -> int:
    sites = con.execute(f"SELECT * FROM read_parquet('{paths.slim('inv_sites')}')").df()
    m = DelegationMatcher()
    matched = pd.DataFrame([
        m.match(r.gouvernorat, r.ville, None if pd.isna(r.latitude) else r.latitude, None if pd.isna(r.longitude) else r.longitude)
        for r in sites.itertuples()
    ])
    dim = pd.concat([sites[["site_code", "latitude", "longitude", "gouvernorat", "ville", "technos", "bandes",
                            "cellules_2g", "cellules_3g", "cellules_4g", "cellules_5g"]], matched], axis=1)
    # The registry spelling is the display name; the inventory spelling is kept in `gouvernorat`.
    dim["gov_name"] = dim["gov_name"].fillna(dim["gouvernorat"])
    con.register("dim_site_df", dim)
    n = write(con, "SELECT * FROM dim_site_df", paths.mart("dim_site"))
    print(dim["deleg_match"].value_counts().to_string())
    return n


def main() -> dict[str, int]:
    con = connect()
    out = {}
    with step("marts/dim_site"):
        out["dim_site"] = build_dim_site(con)
    with step("marts/dim_cell"):
        out["dim_cell"] = write(con, f"""
            SELECT cell_name, site_code, node_name, techno, bande, bande_passante, active,
                   latitude, longitude, azimut, tilt_elec
            FROM read_parquet('{paths.slim('inv_cells')}')""", paths.mart("dim_cell"))
    with step("marts/dim_customer"):
        out["dim_customer"] = write(con, f"""
            WITH last AS (
                SELECT * FROM read_parquet('{paths.slim('bss_month')}')
                QUALIFY row_number() OVER (PARTITION BY msisdn ORDER BY month DESC) = 1),
            first AS (SELECT msisdn, min(month) AS first_month FROM read_parquet('{paths.slim('bss_month')}') GROUP BY 1),
            refs AS (
                SELECT msisdn, 'C-' || lpad(CAST(row_number() OVER (ORDER BY hash(msisdn), msisdn) AS VARCHAR), 6, '0') AS customer_ref
                FROM last)
            SELECT l.msisdn, r.customer_ref, l.product, l.ligne_pdt, l.type_offre, l.offer_name, l.prgname,
                   l.life_time, l.site AS home_site, l.localisation, l.month AS last_month, f.first_month,
                   l.contract_status, l.life_time <= 3 AS is_new
            FROM last l JOIN refs r USING (msisdn) JOIN first f USING (msisdn)""", paths.mart("dim_customer"))
    for k, v in out.items():
        print(f"    {k}: {v:,d} rows")
    return out


if __name__ == "__main__":
    main()
