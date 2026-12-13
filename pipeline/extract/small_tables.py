"""D1. Small tables to Parquet: BSS, complaints, incidents, inventory, dictionaries, task files.

    python -m pipeline.extract.small_tables

Complaint text is written to its own table. Only models/complaints may read it.
"""
from __future__ import annotations

import time

from pipeline.common import paths, s3io
from pipeline.common.db import connect, write_log

LOT, SLIM = paths.LOT, paths.SLIM

AUTO = {  # name -> key, read with full-file type detection
    "bss_mobile": LOT + "bss/bss_mobile_2026.csv",
    "bss_maxbox": LOT + "bss/bss_maxbox_2026.csv",
    "incidents": LOT + "incidents/incidents_2026.csv",
    "incidents_sites": LOT + "incidents/incidents_sites_2026.csv",
    "inv_sites": LOT + "inventaire/inventaire_sites.csv",
    "inv_cells": LOT + "inventaire/inventaire_cellules.csv",
    "dict_kpi_hourly": LOT + "kpi_radio_hourly/kpi_hourly_dictionnaire.csv",
    "dict_voice": LOT + "smartcare/smartcare_voix_dictionnaire.csv",
}
COMPLAINTS = {
    "mobile": LOT + "reclamations/reclamations_mobile_2026.csv",
    "maxbox": LOT + "reclamations/reclamations_maxbox_2026.csv",
}


def _copy(con, sql: str, name: str) -> int:
    out = SLIM / f"{name}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY ({sql}) TO '{out}' (FORMAT parquet, COMPRESSION zstd)")
    return con.execute(f"SELECT count(*) FROM '{out}'").fetchone()[0]


def main() -> None:
    con = connect()
    s3 = s3io.client()
    counts: dict[str, int] = {}
    t0 = time.time()

    for name, key in AUTO.items():
        src = s3io.download(key, s3=s3)
        counts[name] = _copy(con, f"SELECT * FROM read_csv('{src}', header=true, sample_size=-1)", name)
        print(f"{name:28s} {counts[name]:>12,}", flush=True)

    # One BSS table for both product lines. `src_file` says which file a row came from.
    counts["bss_month"] = _copy(
        con,
        f"""SELECT 'mobile' AS src_file, * FROM '{SLIM}/bss_mobile.parquet'
            UNION ALL BY NAME
            SELECT 'maxbox' AS src_file, * FROM '{SLIM}/bss_maxbox.parquet'""",
        "bss_month",
    )

    # Complaints: metadata and CRM labels in one table, free text in another.
    parts = []
    for product, key in COMPLAINTS.items():
        src = s3io.download(key, s3=s3)
        parts.append(f"SELECT '{product}' AS product, * FROM read_csv('{src}', header=true, all_varchar=true)")
    con.execute("CREATE OR REPLACE TEMP TABLE complaints_raw AS " + " UNION ALL BY NAME ".join(parts))
    have = {r[0] for r in con.execute("DESCRIBE complaints_raw").fetchall()}
    # The organisers removed `motif` and `description` from these files on 13 December.
    # Free text now exists only in the complaint task files. Handle both layouts.
    text_cols = [c for c in ("motif", "description") if c in have]
    flags = ", ".join(f"{c} IS NOT NULL AS has_{c}" for c in text_cols)
    counts["complaints_meta"] = _copy(
        con,
        f"""SELECT contact_id, product, msisdn,
                  TRY_CAST(creation_date AS TIMESTAMP) AS creation_date,
                  TRY_CAST(mois_crm AS INTEGER) AS mois_crm,
                  TRY_CAST(plusieurs_lignes AS INTEGER) AS plusieurs_lignes,
                  site_mentionne, typologie, type_reclamation{', ' + flags if flags else ''}
           FROM complaints_raw""",
        "complaints_meta",
    )
    if text_cols:
        counts["complaints_text"] = _copy(
            con, f"SELECT contact_id, product, {', '.join(text_cols)} FROM complaints_raw", "complaints_text"
        )
    counts["complaints_text_columns"] = len(text_cols)
    for product in COMPLAINTS:
        n = con.execute("SELECT count(*) FROM complaints_raw WHERE product = ?", [product]).fetchone()[0]
        counts[f"complaints_{product}"] = n
        print(f"{'complaints_' + product:28s} {n:>12,}", flush=True)

    # Task files, numbered as in the organisers' guide. READMEs are copied as they are.
    for task, prefix in paths.TASKS.items():
        for key, size in s3io.list_keys(prefix, s3):
            src = s3io.download(key, size, s3)
            if not key.endswith(".csv"):
                continue
            name = f"task_{task}_{src.stem}"
            counts[name] = _copy(con, f"SELECT * FROM read_csv('{src}', header=true, sample_size=-1)", name)
            print(f"{name:28s} {counts[name]:>12,}", flush=True)

    write_log("extract_small_tables", {"rows": counts, "seconds": round(time.time() - t0, 1)})
    print(f"done in {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
