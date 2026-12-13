"""Copy the raw files from S3 to the workspace disk, once.

    python -m pipeline.extract.fetch_raw small competition      # a few groups
    python -m pipeline.extract.fetch_raw all

Later stages read these local copies, never S3. Total size is about 22 GB.
"""
from __future__ import annotations

import sys
import time

from pipeline.common import paths, s3io
from pipeline.common.db import write_log

GROUPS = {
    "small": [paths.LOT + p for p in ("bss/", "reclamations/", "incidents/", "inventaire/")],
    "competition": [paths.COMP],
    "voice": [paths.LOT + "smartcare/"],
    "kpi_daily": [paths.LOT + "kpi_radio/"],
    "kpi_hourly": [paths.LOT + "kpi_radio_hourly/"],
    "up_mobile": [paths.LOT + "smartcare_userplane/mobile/"],
    "up_maxbox": [paths.LOT + "smartcare_userplane/maxbox/"],
}
ORDER = ["small", "competition", "up_mobile", "voice", "kpi_daily", "kpi_hourly", "up_maxbox"]


def main(groups: list[str]) -> None:
    if not groups or groups == ["all"]:
        groups = ORDER
    paths.ensure_dirs()
    s3 = s3io.client()
    done = []
    for group in groups:
        keys = [kv for prefix in GROUPS[group] for kv in s3io.list_keys(prefix, s3)]
        # smallest first, so something is usable early
        for key, size in sorted(keys, key=lambda kv: kv[1]):
            t0 = time.time()
            s3io.download(key, size, s3)
            done.append({"key": key, "mb": round(size / 1e6, 1), "seconds": round(time.time() - t0, 1)})
            print(f"[{group}] {key}  {size / 1e6:,.1f} MB  {time.time() - t0:,.0f}s", flush=True)
        write_log(f"fetch_raw_{group}", {"files": [d for d in done if d["key"].startswith(tuple(GROUPS[group]))]})
    print(f"done: {len(done)} files, {sum(d['mb'] for d in done) / 1000:,.1f} GB")


if __name__ == "__main__":
    main(sys.argv[1:])
