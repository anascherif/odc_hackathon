from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter

from backend import tables as T
from backend.deps import get_reader, get_settings, started_at
from backend.schemas import Health

router = APIRouter(tags=["health"])


def _llm_status(provider: str) -> dict:
    # Reachability is checked by the agent module (task B9, AI track); here we
    # only report whether a provider is configured.
    if not provider:
        return {"provider": None, "configured": False, "note": "LLM_PROVIDER not set; recorded answers only"}
    return {"provider": provider, "configured": True, "note": "configured; reachability checked by the agent"}


def _db_status(url: str) -> dict:
    if not url:
        return {"configured": False, "reachable": False, "note": "DATABASE_URL not set"}
    try:
        import psycopg

        with psycopg.connect(url, connect_timeout=2) as con:
            con.execute("SELECT 1")
        return {"configured": True, "reachable": True, "note": "postgres"}
    except Exception as exc:  # report, never crash the health check
        return {"configured": True, "reachable": False, "note": type(exc).__name__}


@router.get("/health", response_model=Health)
def health(refresh: bool = False) -> dict:
    """Table freshness, row counts, missing tables, LLM configuration."""
    settings, reader = get_settings(), get_reader()
    if refresh:
        reader.refresh()
    tables = [
        {
            "name": t.name,
            "rows": t.rows,
            "updated_at": datetime.fromtimestamp(t.updated_at, tz=timezone.utc).isoformat(timespec="seconds"),
            "used_by": T.EXPECTED_TABLES.get(t.name),
        }
        for t in reader.tables.values()
    ]
    missing = [name for name in T.EXPECTED_TABLES if not reader.has(name)]
    database = _db_status(settings.database_url)
    return {
        "status": "ok" if not missing and database["reachable"] else "degraded",
        "data_mode": settings.data_mode,
        "tables_dir": str(settings.tables_dir),
        "tables": tables,
        "missing_tables": missing,
        "llm": _llm_status(settings.llm_provider),
        "database": database,
        "uptime_s": int(time.time() - started_at()),
    }
