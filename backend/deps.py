"""Shared dependencies: settings, the read-only table reader, data mode.

The backend never reads raw files. It opens the Parquet tables written by the
pipeline (``data/marts``) or the mock tables (``data/mock``) through an
in-memory DuckDB connection, one view per table.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import duckdb

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_MODES = ("real", "mock")


def load_dotenv(path: Path = REPO_ROOT / ".env") -> None:
    """Read KEY=VALUE lines from .env into the environment (existing variables win)."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    data_mode: str
    data_root: Path
    duckdb_memory_limit: str
    duckdb_threads: int
    llm_provider: str
    database_url: str

    @property
    def tables_dir(self) -> Path:
        return self.data_root / ("marts" if self.data_mode == "real" else "mock")

    @property
    def audit_path(self) -> Path:
        return self.data_root / "audit" / "audit.jsonl"


def load_settings() -> Settings:
    load_dotenv()
    mode = os.environ.get("DATA_MODE", "mock").strip().lower()
    if mode not in DATA_MODES:
        raise ValueError(f"DATA_MODE must be one of {DATA_MODES}, got {mode!r}")
    return Settings(
        data_mode=mode,
        data_root=Path(os.environ.get("DATA_ROOT", REPO_ROOT / "data")).resolve(),
        duckdb_memory_limit=os.environ.get("DUCKDB_MEMORY_LIMIT", "256MB"),
        duckdb_threads=int(os.environ.get("DUCKDB_THREADS", "1")),
        llm_provider=os.environ.get("LLM_PROVIDER", "").strip().lower(),
        # Postgres holds what users create: actions, saved views, export records.
        database_url=os.environ.get("DATABASE_URL", ""),
    )


@dataclass
class TableInfo:
    name: str
    path: Path
    rows: int
    updated_at: float


@dataclass
class TableReader:
    """Read-only access to every Parquet table in one folder.

    A table is either ``<name>.parquet`` or a folder ``<name>/`` holding
    (possibly partitioned) Parquet files.
    """

    settings: Settings
    tables: dict[str, TableInfo] = field(default_factory=dict)
    _con: duckdb.DuckDBPyConnection | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def open(self) -> None:
        con = duckdb.connect(":memory:")
        con.execute(f"SET memory_limit = '{self.settings.duckdb_memory_limit}'")
        con.execute(f"SET threads = {self.settings.duckdb_threads}")
        con.execute("SET enable_progress_bar = false")
        self._con = con
        self.refresh()

    def refresh(self) -> None:
        """(Re)discover tables; called at startup and by /api/health?refresh=1."""
        assert self._con is not None
        found: dict[str, TableInfo] = {}
        root = self.settings.tables_dir
        if root.is_dir():
            for entry in sorted(root.iterdir()):
                if entry.is_file() and entry.suffix == ".parquet":
                    name, glob, files = entry.stem, str(entry), [entry]
                elif entry.is_dir():
                    files = sorted(entry.rglob("*.parquet"))
                    if not files:
                        continue
                    name, glob = entry.name, str(entry / "**" / "*.parquet")
                else:
                    continue
                with self._lock:
                    self._con.execute(
                        f'CREATE OR REPLACE VIEW "{name}" AS '
                        f"SELECT * FROM read_parquet('{glob}', hive_partitioning = true)"
                    )
                    rows = self._con.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
                found[name] = TableInfo(name, entry, rows, max(f.stat().st_mtime for f in files))
        with self._lock:
            for stale in set(self.tables) - set(found):
                self._con.execute(f'DROP VIEW IF EXISTS "{stale}"')
        self.tables = found

    def has(self, name: str) -> bool:
        return name in self.tables

    def query(self, sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
        """Run a read query and return rows as dicts. Parameters use ``?``."""
        assert self._con is not None
        with self._lock:
            cur = self._con.execute(sql, params or [])
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    def scalar(self, sql: str, params: list[Any] | None = None) -> Any:
        rows = self.query(sql, params)
        return next(iter(rows[0].values())) if rows else None

    def close(self) -> None:
        if self._con is not None:
            self._con.close()
            self._con = None


_state: dict[str, Any] = {}


def init_state() -> None:
    settings = load_settings()
    reader = TableReader(settings)
    reader.open()
    _state.update(settings=settings, reader=reader, started_at=time.time())


def shutdown_state() -> None:
    reader = _state.pop("reader", None)
    if reader is not None:
        reader.close()
    _state.clear()


def get_settings() -> Settings:
    return _state["settings"]


def get_reader() -> TableReader:
    return _state["reader"]


def started_at() -> float:
    return _state["started_at"]


def get_store():
    """The Postgres store, created on first use (the read-only API works without a database)."""
    store = _state.get("store")
    if store is None:
        from backend.store import Store

        settings = get_settings()
        store = Store(settings.database_url, settings.audit_path)
        store.init()
        _state["store"] = store
    return store
