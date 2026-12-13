"""DuckDB connection with a memory cap and an on-disk temp folder."""

from __future__ import annotations

import os
import time
from contextlib import contextmanager

import duckdb

from pipeline.common import paths


def connect() -> duckdb.DuckDBPyConnection:
    paths.ensure()
    con = duckdb.connect()
    con.execute(f"SET memory_limit = '{os.environ.get('PIPELINE_MEMORY_LIMIT', '1200MB')}'")
    con.execute(f"SET threads = {int(os.environ.get('PIPELINE_THREADS', '2'))}")
    con.execute(f"SET temp_directory = '{paths.TMP}'")
    con.execute("SET preserve_insertion_order = false")
    con.execute("SET enable_progress_bar = false")
    return con


def write(con: duckdb.DuckDBPyConnection, sql: str, out) -> int:
    """COPY a query to Parquet (zstd) and return its row count."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".parquet.tmp")
    con.execute(f"COPY ({sql}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
    tmp.replace(out)
    return con.execute(f"SELECT count(*) FROM read_parquet('{out}')").fetchone()[0]


@contextmanager
def step(name: str):
    t0 = time.time()
    print(f"[{time.strftime('%H:%M:%S')}] {name} …", flush=True)
    yield
    print(f"[{time.strftime('%H:%M:%S')}] {name} done in {time.time() - t0:.1f}s", flush=True)
