"""PostgreSQL store for what users create: actions, saved views, export records, pending previews.

Two-step rule (architecture.md §5): anything that changes state or leaves the app is a ``preview``
that returns a token and a summary, then a ``confirm`` with that token. Only ``confirm`` writes,
and it appends one line to the JSON-lines audit log (format of the reference audit helper).
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

SCHEMA = """
CREATE TABLE IF NOT EXISTS actions (
    id          SERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    kind        TEXT NOT NULL,                       -- network_fix, retention, device_offer, care_callback, other
    target_type TEXT NOT NULL,                       -- site, zone, customer, population
    target_id   TEXT NOT NULL,
    title       TEXT NOT NULL,
    owner       TEXT,
    status      TEXT NOT NULL DEFAULT 'to_validate', -- to_validate, in_progress, done, rejected
    payload     JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by  TEXT NOT NULL,
    note        TEXT
);
CREATE TABLE IF NOT EXISTS views (
    id          SERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    name        TEXT NOT NULL,
    state       JSONB NOT NULL,
    created_by  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS exports (
    id          SERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    kind        TEXT NOT NULL,
    filters     JSONB NOT NULL,
    rows        INTEGER NOT NULL,
    filename    TEXT NOT NULL,
    created_by  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pending (
    token       TEXT PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at  TIMESTAMPTZ NOT NULL,
    kind        TEXT NOT NULL,                       -- action, export, view
    payload     JSONB NOT NULL,
    summary     JSONB NOT NULL,
    requested_by TEXT NOT NULL
);
"""
STATUSES = ("to_validate", "in_progress", "done", "rejected")
TRANSITIONS = {"to_validate": {"in_progress", "rejected"}, "in_progress": {"done", "to_validate"}, "done": set(), "rejected": {"to_validate"}}
TOKEN_TTL = timedelta(minutes=15)


def actor(headers: Any) -> str:
    token = str(headers.get("authorization") or headers.get("x-api-token") or "")
    if not token:
        return str(headers.get("x-user") or "dev-bypass")
    return "token:" + hashlib.sha256(token.encode()).hexdigest()[:12]


class Store:
    def __init__(self, url: str, audit_path: Path):
        if not url:
            raise RuntimeError("DATABASE_URL is not set (see backend/README.md)")
        self.url = url
        self.audit_path = audit_path

    def _con(self) -> psycopg.Connection:
        return psycopg.connect(self.url, row_factory=dict_row, connect_timeout=3)

    def init(self) -> None:
        with self._con() as con:
            con.execute(SCHEMA)

    def audit(self, entry: dict) -> None:
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"at": datetime.now(timezone.utc).isoformat(), **entry}, default=str, ensure_ascii=False)
        with self.audit_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def read_audit(self, limit: int = 100) -> list[dict]:
        if not self.audit_path.is_file():
            return []
        lines = self.audit_path.read_text(encoding="utf-8").splitlines()[-limit:]
        return [json.loads(x) for x in reversed(lines) if x.strip()]

    # Two-step ---------------------------------------------------------------------------------
    def preview(self, kind: str, payload: dict, summary: dict, who: str) -> dict:
        token = secrets.token_urlsafe(18)
        expires = datetime.now(timezone.utc) + TOKEN_TTL
        with self._con() as con:
            con.execute("DELETE FROM pending WHERE expires_at < now()")
            con.execute("INSERT INTO pending (token, expires_at, kind, payload, summary, requested_by) VALUES (%s, %s, %s, %s, %s, %s)",
                        (token, expires, kind, Jsonb(payload), Jsonb(summary), who))
        return {"token": token, "kind": kind, "summary": summary, "expires_at": expires.isoformat()}

    def take(self, token: str, kind: str) -> dict:
        """Consume a pending preview (single use)."""
        with self._con() as con:
            row = con.execute("DELETE FROM pending WHERE token = %s RETURNING *", (token,)).fetchone()
        if row is None:
            raise KeyError("unknown or already used token")
        if row["kind"] != kind:
            raise ValueError(f"token is for a {row['kind']}, not a {kind}")
        if row["expires_at"] < datetime.now(timezone.utc):
            raise KeyError("token expired")
        return row

    # Actions ----------------------------------------------------------------------------------
    def create_action(self, payload: dict, who: str) -> dict:
        with self._con() as con:
            row = con.execute("""INSERT INTO actions (kind, target_type, target_id, title, owner, payload, created_by)
                                 VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *""",
                              (payload["kind"], payload["target_type"], payload["target_id"], payload["title"], payload.get("owner"),
                               Jsonb(payload.get("details") or {}), who)).fetchone()
        return row

    def list_actions(self, status: str | None = None, target_type: str | None = None, limit: int = 200) -> list[dict]:
        cond, args = ["TRUE"], []
        if status:
            cond.append("status = %s")
            args.append(status)
        if target_type:
            cond.append("target_type = %s")
            args.append(target_type)
        with self._con() as con:
            return con.execute(f"SELECT * FROM actions WHERE {' AND '.join(cond)} ORDER BY created_at DESC LIMIT %s", (*args, limit)).fetchall()

    def update_action(self, action_id: int, status: str | None, note: str | None, who: str) -> dict:
        with self._con() as con:
            cur = con.execute("SELECT * FROM actions WHERE id = %s FOR UPDATE", (action_id,)).fetchone()
            if cur is None:
                raise KeyError(action_id)
            if status and status != cur["status"]:
                if status not in STATUSES:
                    raise ValueError(f"status must be one of {STATUSES}")
                if status not in TRANSITIONS[cur["status"]]:
                    raise ValueError(f"cannot move from {cur['status']} to {status}")
            row = con.execute("""UPDATE actions SET status = coalesce(%s, status), note = coalesce(%s, note), updated_at = now()
                                 WHERE id = %s RETURNING *""", (status, note, action_id)).fetchone()
        self.audit({"actor": who, "event": "action.update", "id": action_id, "from": cur["status"], "to": row["status"], "note": note})
        return row

    # Views and exports ------------------------------------------------------------------------
    def create_view(self, name: str, state: dict, who: str) -> dict:
        with self._con() as con:
            return con.execute("INSERT INTO views (name, state, created_by) VALUES (%s, %s, %s) RETURNING *", (name, Jsonb(state), who)).fetchone()

    def list_views(self) -> list[dict]:
        with self._con() as con:
            return con.execute("SELECT * FROM views ORDER BY created_at DESC LIMIT 100").fetchall()

    def record_export(self, kind: str, filters: dict, rows: int, filename: str, who: str) -> dict:
        with self._con() as con:
            return con.execute("INSERT INTO exports (kind, filters, rows, filename, created_by) VALUES (%s, %s, %s, %s, %s) RETURNING *",
                               (kind, Jsonb(filters), rows, filename, who)).fetchone()

    def list_exports(self) -> list[dict]:
        with self._con() as con:
            return con.execute("SELECT * FROM exports ORDER BY created_at DESC LIMIT 100").fetchall()
