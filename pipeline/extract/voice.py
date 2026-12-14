"""D3. SmartCare voice call records to Parquet.

    python -m pipeline.extract.voice
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.db import connect, write_log
from pipeline.extract._csv import columns, copy_csv_to_parquet, typed_select

TYPES = {
    "start_time": "TIMESTAMP",
    "direction": "VARCHAR", "msisdn": "VARCHAR", "service_type": "VARCHAR",
    "connection_status": "VARCHAR", "cdr_status": "VARCHAR",
    "initial_cell": "VARCHAR", "last_cell": "VARCHAR",
    "initial_access_type": "VARCHAR", "last_access_type": "VARCHAR",
    "release_direction": "VARCHAR", "wireless_drop_cause": "VARCHAR",
    "device_brand": "VARCHAR", "device_model": "VARCHAR",
    "release_phase_id": "INTEGER", "release_cause_id": "INTEGER",
}


def main() -> None:
    src = paths.raw_path(paths.LOT + "smartcare/smartcare_voix_cdr.csv")
    out = paths.SLIM / "voice.parquet"
    con = connect()
    t0 = time.time()
    if not out.exists():
        copy_csv_to_parquet(con, src, out, typed_select(columns(con, src), TYPES, default="DOUBLE"))
    rows, customers, first, last = con.execute(
        f"SELECT count(*), count(DISTINCT msisdn), min(start_time), max(start_time) FROM '{out}'"
    ).fetchone()
    status = dict(con.execute(f"SELECT connection_status, count(*) FROM '{out}' GROUP BY 1").fetchall())
    days = [str(d[0]) for d in con.execute(f"SELECT DISTINCT start_time::DATE FROM '{out}' ORDER BY 1").fetchall()]
    write_log("extract_voice", {
        "rows": rows, "customers": customers, "first": first, "last": last,
        "connection_status": status, "days": days, "seconds": round(time.time() - t0, 1),
    })
    print(f"voice rows={rows:,} customers={customers:,} {first} .. {last} days={len(days)} {time.time() - t0:,.0f}s")
    print(status)


if __name__ == "__main__":
    main()
