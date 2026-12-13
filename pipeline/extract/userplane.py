"""D2. One pass over the SmartCare user-plane files, keeping only what the scores need.

    python -m pipeline.extract.userplane [mobile|maxbox] [--workers 4]

Output: SLIM/up/product=<p>/day=<YYYY-MM-DD>.parquet, one file per raw file.
A file already extracted is skipped, so the job can be restarted.
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from pipeline.common import paths
from pipeline.common.db import connect, write_log
from pipeline.extract._csv import columns, copy_csv_to_parquet, typed_select

KEEP = {
    "start_time": "TIMESTAMP", "end_time": "TIMESTAMP",
    "msisdn": "VARCHAR", "device_brand": "VARCHAR", "device_model": "VARCHAR", "device_os": "VARCHAR",
    "service_type": "VARCHAR", "protocol_category": "VARCHAR", "app_name": "VARCHAR",
    "l4_protocol": "VARCHAR", "rat": "VARCHAR", "cell": "VARCHAR",
    "ul_traffic_kb": "DOUBLE", "dl_traffic_kb": "DOUBLE", "dl_thr_kbps": "DOUBLE",
    "dl_packet_loss_pct": "DOUBLE", "dl_delay_ms": "DOUBLE", "dl_rtt_us": "DOUBLE",
    "dl_tcp_retrans_pct": "DOUBLE", "dl_jitter_ms": "DOUBLE",
    "page_response_delay_ms": "DOUBLE",
    "streaming_success": "DOUBLE", "initial_buffer_delay_ms": "DOUBLE",
    "stall_count": "DOUBLE", "stall_duration_ms": "DOUBLE", "low_def_duration_ms": "DOUBLE",
}


def _one(product: str, src_str: str) -> dict:
    src = Path(src_str)
    day = src.name.split("_")[-1].replace(".csv.gz", "")
    out = paths.SLIM / "up" / f"product={product}" / f"day={day}.parquet"
    t0 = time.time()
    con = connect(threads=2, memory="8GB")
    if not out.exists():
        select = typed_select(columns(con, src), KEEP, default=None, keep=list(KEEP))
        copy_csv_to_parquet(con, src, out, select)
    stats = con.execute(
        f"""SELECT count(*), count(DISTINCT msisdn), min(start_time), max(start_time),
                   count(streaming_success), count(stall_count), count(initial_buffer_delay_ms),
                   count(*) FILTER (service_type <> 'Browsing'), count(*) FILTER (cell IS NULL)
            FROM '{out}'"""
    ).fetchone()
    return {
        "product": product, "day": day, "rows": stats[0], "customers": stats[1],
        "first": stats[2], "last": stats[3],
        "streaming_success_filled": stats[4], "stall_count_filled": stats[5], "initial_buffer_filled": stats[6],
        "not_browsing": stats[7], "cell_missing": stats[8],
        "mb": round(out.stat().st_size / 1e6, 1), "seconds": round(time.time() - t0, 1),
    }


def main(argv: list[str]) -> None:
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
    products = [a for a in argv if a in ("mobile", "maxbox")] or ["mobile", "maxbox"]
    jobs = []
    for product in products:
        folder = paths.raw_path(paths.LOT + f"smartcare_userplane/{product}/")
        jobs += [(product, str(p)) for p in sorted(folder.glob("up_*.csv.gz"), key=lambda p: p.stat().st_size)]
    print(f"{len(jobs)} files, {workers} workers", flush=True)
    results = []
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_one, product, src) for product, src in jobs]
        for fut in as_completed(futures):
            r = fut.result()
            results.append(r)
            print(f"{r['product']:7s} {r['day']} rows={r['rows']:>12,} customers={r['customers']:>8,} "
                  f"{r['mb']:>8,.0f} MB {r['seconds']:>6,.0f}s", flush=True)
    results.sort(key=lambda r: (r["product"], r["day"]))
    write_log("extract_userplane_" + "_".join(products), {
        "files": results, "rows": sum(r["rows"] for r in results),
        "seconds": round(time.time() - t0, 1),
    })
    print(f"done: {sum(r['rows'] for r in results):,} rows in {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
