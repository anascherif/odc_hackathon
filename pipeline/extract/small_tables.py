"""D1 · Small tables to Parquet: BSS, complaints, incidents, inventory, dictionaries, task files.

Complaint text is split off into ``complaints_text`` (read only by the complaint
classifier, AI track); ``complaints_meta`` carries no text.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.db import connect, step, write

L, C = paths.RAW_LOT, paths.RAW_COMP


def csv(path, **opts) -> str:
    extra = "".join(f", {k} = {v}" for k, v in opts.items())
    return f"read_csv_auto('{path}', sample_size = 50000{extra})"


def main() -> dict[str, int]:
    con = connect()
    out: dict[str, int] = {}
    jobs = {
        "bss_month": f"""
            SELECT *, CASE WHEN ligne_pdt = 'Mobile' THEN 'mobile' ELSE 'maxbox' END AS product
            FROM {csv(L / 'bss' / 'bss_*_2026.csv', union_by_name='true')}""",
        "complaints_meta": f"""
            SELECT contact_id, msisdn, creation_date, mois_crm, plusieurs_lignes, site_mentionne,
                   motif, typologie, type_reclamation,
                   CASE WHEN filename LIKE '%maxbox%' THEN 'maxbox' ELSE 'mobile' END AS product
            FROM {csv(L / 'reclamations' / 'reclamations_*_2026.csv', union_by_name='true', filename='true')}""",
        "complaints_text": f"""
            SELECT contact_id, motif, description
            FROM {csv(L / 'reclamations' / 'reclamations_*_2026.csv', union_by_name='true')}""",
        "incidents": f"SELECT * FROM {csv(L / 'incidents' / 'incidents_2026.csv')}",
        "incidents_sites": f"SELECT * FROM {csv(L / 'incidents' / 'incidents_sites_2026.csv')}",
        "inv_sites": f"SELECT * FROM {csv(L / 'inventaire' / 'inventaire_sites.csv')}",
        "inv_cells": f"SELECT * FROM {csv(L / 'inventaire' / 'inventaire_cellules.csv')}",
        "dict_kpi_hourly": f"SELECT * FROM {csv(L / 'kpi_radio_hourly' / 'kpi_hourly_dictionnaire.csv')}",
        "dict_voice": f"SELECT * FROM {csv(L / 'smartcare' / 'smartcare_voix_dictionnaire.csv')}",
        "task_churn_train": f"SELECT * FROM {csv(C / 't1_churn' / 'train.csv')}",
        "task_churn_test": f"SELECT * FROM {csv(C / 't1_churn' / 'test.csv')}",
        "task_contact_train": f"SELECT * FROM {csv(C / 't3_contact_reason' / 'train.csv')}",
        "task_contact_test": f"SELECT * FROM {csv(C / 't3_contact_reason' / 'test.csv')}",
        "task_segmentation_customers": f"SELECT * FROM {csv(C / 't4_segmentation' / 'customers.csv')}",
    }
    for name, sql in jobs.items():
        with step(f"slim/{name}"):
            out[name] = write(con, sql, paths.slim(name))
            print(f"    {out[name]:>10,d} rows")
    return out


if __name__ == "__main__":
    main()
