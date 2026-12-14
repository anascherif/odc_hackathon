"""DuckDB connection with the limits every job must respect."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import duckdb

from . import paths


def connect(threads: int | None = None, memory: str | None = None) -> duckdb.DuckDBPyConnection:
    paths.ensure_dirs()
    con = duckdb.connect()
    con.execute(f"SET threads={threads or int(os.environ.get('NV_DUCKDB_THREADS', os.cpu_count() or 2))}")
    con.execute(f"SET memory_limit='{memory or os.environ.get('NV_DUCKDB_MEMORY', '16GB')}'")
    con.execute(f"SET temp_directory='{paths.TMP}'")
    con.execute("SET preserve_insertion_order=false")
    return con


def write_log(job: str, payload: dict) -> Path:
    """One JSON file per job run, so counts and timings can be shown in the quality report."""
    paths.LOGS.mkdir(parents=True, exist_ok=True)
    out = paths.LOGS / f"{job}.json"
    payload = {"job": job, "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"), **payload}
    out.write_text(json.dumps(payload, indent=2, default=str))
    return out
