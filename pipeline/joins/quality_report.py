"""D6. Data quality report: volumes, missing keys, duplicates, and every join rate in both directions.

    python -m pipeline.joins.quality_report

Unmatched rows are counted, never dropped: downstream they become "not evaluated".
"""
from __future__ import annotations

import json
import time

import pandas as pd

from pipeline.common import paths
from pipeline.common.db import connect, write_log


def main() -> None:
    con = connect(threads=3)
    t0 = time.time()
    S, M = paths.SLIM, paths.MARTS
    up = f"read_parquet('{S}/up/*/*.parquet', hive_partitioning = true)"
    rows: list[dict] = []

    def add(section, check, total, matched=None, note=""):
        rows.append({"section": section, "check": check, "total": int(total) if total is not None else None,
                     "matched": int(matched) if matched is not None else None,
                     "rate_pct": round(100.0 * matched / total, 2) if matched is not None and total else None, "note": note})

    q = lambda sql: con.execute(sql).fetchone()

    # ---- volumes
    for name, sql in {
        "BSS rows (customer x month)": f"SELECT count(*) FROM '{S}/bss_month.parquet'",
        "BSS customers": f"SELECT count(DISTINCT msisdn) FROM '{S}/bss_month.parquet'",
        "Contacts with customer care": f"SELECT count(*) FROM '{S}/complaints_meta.parquet'",
        "Voice calls (session data)": f"SELECT count(*) FROM '{S}/voice.parquet'",
        "Data sessions (user plane)": f"SELECT count(*) FROM {up}",
        "Daily KPI rows (cell x day, 2G to 5G)": f"SELECT count(*) FROM read_parquet('{S}/kpi_daily/*.parquet', union_by_name = true)",
        "Hourly KPI rows (cell x hour, 4G and 5G)": f"SELECT count(*) FROM read_parquet('{S}/kpi_hourly/*.parquet', union_by_name = true)",
        "Incidents x sites": f"SELECT count(*) FROM '{S}/incidents_sites.parquet'",
        "Sites in the inventory": f"SELECT count(*) FROM '{S}/inv_sites.parquet'",
        "Cells in the inventory": f"SELECT count(*) FROM '{S}/inv_cells.parquet'",
    }.items():
        add("volumes", name, q(sql)[0])

    # ---- missing keys and duplicates
    n, miss = q(f"SELECT count(*), count(*) FILTER (site IS NULL) FROM '{S}/bss_month.parquet' WHERE src_file = 'mobile'")
    add("missing", "BSS mobile rows without a home site", n, miss)
    n, miss = q(f"SELECT count(*), count(*) FILTER (site IS NULL) FROM '{S}/bss_month.parquet' WHERE src_file = 'maxbox'")
    add("missing", "BSS Maxbox rows without a home site", n, miss)
    n, miss = q(f"SELECT count(*), count(*) FILTER (cell IS NULL) FROM {up}")
    add("missing", "Data sessions without a cell", n, miss)
    n, miss = q(f"SELECT count(*), count(*) FILTER (type_reclamation IS NULL) FROM '{S}/complaints_meta.parquet'")
    add("missing", "Contacts without a type in the CRM columns", n, miss, "types come from the task labels and the contact-reason model")
    n, d = q(f"SELECT count(*), count(*) - count(DISTINCT (msisdn, month)) FROM '{S}/bss_month.parquet'")
    add("duplicates", "BSS rows repeating a (customer, month)", n, d)
    n, d = q(f"SELECT count(*), count(*) - count(DISTINCT contact_id) FROM '{S}/complaints_meta.parquet'")
    add("duplicates", "Contacts repeating a contact_id", n, d)
    n, d = q(f"SELECT count(*), count(*) - count(DISTINCT cell_name) FROM '{S}/inv_cells.parquet'")
    add("duplicates", "Inventory rows repeating a cell name", n, d)

    # ---- joins, both directions
    con.execute(f"CREATE TEMP TABLE inv AS SELECT DISTINCT cell_name AS cell FROM '{S}/inv_cells.parquet'")
    con.execute(f"CREATE TEMP TABLE upc AS SELECT cell, count(*) AS n FROM {up} WHERE cell IS NOT NULL GROUP BY 1")
    n, m, sn, sm = q("SELECT count(*), count(i.cell), sum(u.n), sum(u.n) FILTER (i.cell IS NOT NULL) FROM upc u LEFT JOIN inv i USING (cell)")
    add("join", "User-plane cells -> inventory (distinct cells)", n, m)
    add("join", "User-plane sessions -> inventory (sessions)", sn, sm)
    n, m = q("SELECT count(*), count(u.cell) FROM inv i LEFT JOIN upc u USING (cell)")
    add("join", "Inventory cells -> seen in the user plane", n, m, "cells of 2G/3G and unused cells are expected to be missing")
    n, m = q(f"SELECT count(*), count(i.cell) FROM (SELECT DISTINCT initial_cell AS cell FROM '{S}/voice.parquet' WHERE initial_cell IS NOT NULL) v LEFT JOIN inv i USING (cell)")
    add("join", "Voice cells -> inventory", n, m)
    for techno in ("2g", "3g", "4g", "5g"):
        n, m = q(f"SELECT count(*), count(i.cell) FROM (SELECT DISTINCT cell FROM '{S}/kpi_daily/kpi_radio_{techno}_daily.parquet') k LEFT JOIN inv i USING (cell)")
        add("join", f"Daily KPI cells {techno.upper()} -> inventory", n, m)
    n, m = q(f"SELECT count(*), count(i.cell) FROM (SELECT DISTINCT cell FROM read_parquet('{S}/kpi_hourly/*.parquet', union_by_name = true)) k LEFT JOIN inv i USING (cell)")
    add("join", "Hourly KPI cells -> inventory", n, m)
    n, m = q(f"SELECT count(*), count(k.cell) FROM (SELECT cell_name AS cell FROM '{M}/dim_cell.parquet' WHERE techno = '4G') i LEFT JOIN (SELECT DISTINCT cell FROM '{S}/kpi_daily/kpi_radio_4g_daily.parquet') k USING (cell)")
    add("join", "Inventory 4G cells -> daily KPI", n, m)
    n, m = q(f"SELECT count(*), count(*) FILTER (site_from_name = 0) FROM '{M}/dim_cell.parquet'")
    add("join", "Cell -> site through the inventory", n, m, "the others take the first 8 characters of the cell name")

    for prod in ("mobile", "maxbox"):
        n, m = q(f"SELECT count(*), count(d.site_code) FROM '{M}/dim_customer.parquet' c LEFT JOIN '{M}/dim_site.parquet' d ON d.site_code = c.home_site WHERE c.product = '{prod}'")
        add("join", f"BSS {prod} customers -> home site in the inventory", n, m)
        n, m = q(f"SELECT count(*), count(c.msisdn) FROM '{M}/customer_qoe.parquet' qe LEFT JOIN '{M}/dim_customer.parquet' c USING (msisdn) WHERE qe.product = '{prod}'")
        add("join", f"session data {prod} customers -> BSS", n, m, "Maxbox: about half of the boxes seen in session data have no BSS row in the lot" if prod == "maxbox" else "")
        n, m = q(f"SELECT count(*), count(qe.msisdn) FROM '{M}/dim_customer.parquet' c LEFT JOIN '{M}/customer_qoe.parquet' qe USING (msisdn) WHERE c.product = '{prod}' AND c.last_month = 202611")
        add("join", f"BSS {prod} customers active in November -> session data", n, m, "the others have no measured QoE: partial score")
    n, m = q(f"SELECT count(*), count(c.msisdn) FROM (SELECT DISTINCT msisdn FROM '{S}/complaints_meta.parquet') x LEFT JOIN '{M}/dim_customer.parquet' c USING (msisdn)")
    add("join", "Customers with a contact -> BSS", n, m)
    n, m = q(f"SELECT count(*), count(d.site_code) FROM (SELECT DISTINCT site_code FROM '{S}/incidents_sites.parquet') i LEFT JOIN '{M}/dim_site.parquet' d USING (site_code)")
    add("join", "Incident sites -> inventory", n, m)
    n, m = q(f"SELECT count(*), count(i.site_code) FROM '{M}/dim_site.parquet' d LEFT JOIN (SELECT DISTINCT home_site AS site_code FROM '{M}/dim_customer.parquet') i USING (site_code)")
    add("join", "Inventory sites -> home site of at least one BSS customer", n, m)

    # ---- geography
    for method, k in con.execute(f"SELECT geo_method, count(*) FROM '{M}/dim_site.parquet' GROUP BY 1 ORDER BY 2 DESC").fetchall():
        add("geography", f"Sites attached to a delegation by: {method}", q(f"SELECT count(*) FROM '{M}/dim_site.parquet'")[0], k)
    n, m = q(f"SELECT count(*), count(*) FILTER (gov_id IS NOT NULL) FROM '{M}/dim_site.parquet'")
    add("geography", "Sites with a governorate", n, m)

    # ---- home site against the site really used
    n, m = q(f"SELECT count(*), count(*) FILTER (main_site = home_site) FROM '{M}/customer_scores.parquet' WHERE main_site IS NOT NULL AND home_site IS NOT NULL")
    add("consistency", "Customers whose most-used site is their BSS home site", n, m, "the score uses the cells really used; the home site is the fallback")

    # ---- score coverage
    for prod, state, k in con.execute(f"SELECT product, state, count(*) FROM '{M}/customer_scores.parquet' WHERE in_bss = 1 GROUP BY 1, 2 ORDER BY 1, 2").fetchall():
        tot = q(f"SELECT count(*) FROM '{M}/customer_scores.parquet' WHERE in_bss = 1 AND product = '{prod}'")[0]
        add("coverage", f"{prod} BSS customers with a {state.replace('_', ' ')} global score", tot, k)

    df = pd.DataFrame(rows)
    df.to_parquet(paths.mart("quality_report"), index=False)
    write_log("quality_report", {"checks": len(df), "seconds": round(time.time() - t0, 1)})
    pd.set_option("display.width", 220); pd.set_option("display.max_colwidth", 70); pd.set_option("display.max_rows", 200)
    print(df[["section", "check", "total", "matched", "rate_pct"]].to_string(index=False))


if __name__ == "__main__":
    main()
