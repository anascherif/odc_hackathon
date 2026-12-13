"""Settings, the read-only DuckDB view over the Parquet tables, and config files."""
import os
import threading
from functools import lru_cache
from pathlib import Path

import duckdb
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DATA_MODE = os.getenv("DATA_MODE", "mock")  # mock | real
DATA_DIR = ROOT / "data" / ("marts" if DATA_MODE == "real" else "mock")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://netvision:netvision@localhost:5434/netvision")
AUDIT_FILE = ROOT / "data" / "audit" / "audit.jsonl"

# Tables the app reads. Missing ones are reported by /api/health, not fatal.
TABLES = ["customer_scores", "dim_site", "kpi_site", "complaints", "timeline_national"]

_con = None
_lock = threading.Lock()


def _connect():
    con = duckdb.connect()
    for t in TABLES:
        f = DATA_DIR / f"{t}.parquet"
        if f.exists():
            con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{f.as_posix()}')")
    return con


def cursor():
    """One cursor per request: DuckDB connections are not shared across threads."""
    global _con
    with _lock:
        if _con is None:
            _con = _connect()
        return _con.cursor()


def available_tables():
    return [t for t in TABLES if (DATA_DIR / f"{t}.parquet").exists()]


def query(sql, params=None):
    """Run SQL and return a list of dicts."""
    cur = cursor()
    res = cur.execute(sql, params or [])
    cols = [d[0] for d in res.description]
    return [dict(zip(cols, row)) for row in res.fetchall()]


def query_one(sql, params=None):
    rows = query(sql, params)
    return rows[0] if rows else None


@lru_cache
def config(name):
    return yaml.safe_load((ROOT / "config" / f"{name}.yaml").read_text(encoding="utf-8"))
