"""D4. Network KPI files to Parquet, daily (2G/3G/4G/5G) and hourly (4G/5G).

    python -m pipeline.extract.kpi [daily|hourly] [--workers 4]

Every KPI column is kept, typed as DOUBLE. Identifier columns stay text.
Note: `site`, `nodeb`, `enodeb`, `gnodeb` hold node names, not site codes.
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from pipeline.common import paths
from pipeline.common.db import connect, write_log
from pipeline.extract._csv import columns, copy_csv_to_parquet, typed_select

TEXT = ["bsc", "site", "cell", "rnc", "nodeb", "band", "cell_state", "enodeb", "duplex", "gnodeb"]
INTS = ["hour", "local_cell_id", "busy_hour", "degradation_flag", "site_down_flag", "rca_id", "etat_id", "integrity_pct"]
TYPES = {"date": "DATE", **{c: "VARCHAR" for c in TEXT}, **{c: "INTEGER" for c in INTS}}


def _one(kind: str, src_str: str) -> dict:
    src = Path(src_str)
    name = src.name.replace(".csv.gz", "").replace(".csv", "")
    out = paths.SLIM / f"kpi_{kind}" / f"{name}.parquet"
    t0 = time.time()
    con = connect(threads=4 if kind == "daily" else 2, memory="10GB")
    if not out.exists():
        copy_csv_to_parquet(con, src, out, typed_select(columns(con, src), TYPES, default="DOUBLE"))
    rows, cells, first, last, days = con.execute(
        f"SELECT count(*), count(DISTINCT cell), min(date), max(date), count(DISTINCT date) FROM '{out}'"
    ).fetchone()
    expected = (last - first).days + 1
    return {"file": name, "rows": rows, "cells": cells, "first": first, "last": last,
            "days": days, "missing_days": expected - days,
            "mb": round(out.stat().st_size / 1e6, 1), "seconds": round(time.time() - t0, 1)}


def main(argv: list[str]) -> None:
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
    kinds = [a for a in argv if a in ("daily", "hourly")] or ["daily", "hourly"]
    for kind in kinds:
        folder = paths.raw_path(paths.LOT + ("kpi_radio/" if kind == "daily" else "kpi_radio_hourly/"))
        pattern = "kpi_radio_*_daily.csv" if kind == "daily" else "kpi_*_hourly_*.csv.gz"
        files = sorted(folder.glob(pattern), key=lambda p: p.stat().st_size)
        results = []
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=min(workers, 2 if kind == "daily" else workers)) as pool:
            for fut in as_completed([pool.submit(_one, kind, str(f)) for f in files]):
                r = fut.result()
                results.append(r)
                print(f"{r['file']:28s} rows={r['rows']:>12,} cells={r['cells']:>7,} {r['first']}..{r['last']} "
                      f"days={r['days']} missing={r['missing_days']} {r['seconds']:,.0f}s", flush=True)
        results.sort(key=lambda r: r["file"])
        write_log(f"extract_kpi_{kind}", {"files": results, "seconds": round(time.time() - t0, 1)})


if __name__ == "__main__":
    main(sys.argv[1:])
