"""Everything that changes state or leaves the app goes in two steps: preview, then confirm."""
import csv
import io
import secrets
import time
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .. import audit, store
from ..deps import query
from ..services.common import Filters
from ..services.customers import SORTS

router = APIRouter(prefix="/api")

_pending = {}  # token -> (expiry, kind, payload)
TOKEN_TTL = 600
EXPORT_COLUMNS = ["customer_ref", "product", "offer_name", "gouvernorat", "ville", "home_site", "state",
                  "global", "qoe", "qos", "behaviour", "verdict", "owner", "action", "churn_p",
                  "value_month", "priority_tnd"]


def _issue(kind, payload):
    now = time.time()
    for t in [t for t, (exp, *_) in _pending.items() if exp < now]:
        _pending.pop(t)
    token = secrets.token_urlsafe(16)
    _pending[token] = (now + TOKEN_TTL, kind, payload)
    return token


def _redeem(token, kind):
    item = _pending.pop(token, None)
    if not item or item[0] < time.time() or item[1] != kind:
        raise HTTPException(403, "Preview token missing, used or expired: preview again")
    return item[2]


# ---------- actions ----------

class ActionIn(BaseModel):
    kind: str            # customer | site | zone
    target: str
    title: str
    owner: Optional[str] = None
    detail: dict = {}


class TokenIn(BaseModel):
    token: str


class StatusIn(BaseModel):
    status: str


@router.post("/actions/preview")
def action_preview(a: ActionIn):
    return {"token": _issue("action", a.model_dump()), "preview": a.model_dump(), "status": "to_validate"}


@router.post("/actions/confirm")
def action_confirm(t: TokenIn):
    a = _redeem(t.token, "action")
    row = store.insert("actions", **a)
    audit.write("action_created", id=row["id"], **a)
    return row


@router.get("/actions")
def action_list(status: Optional[str] = None):
    if status:
        return store.fetch("SELECT * FROM actions WHERE status = %s ORDER BY created_at DESC", [status])
    return store.fetch("SELECT * FROM actions ORDER BY created_at DESC")


@router.patch("/actions/{action_id}")
def action_status(action_id: int, s: StatusIn):
    rows = store.fetch("SELECT status FROM actions WHERE id = %s", [action_id])
    if not rows:
        raise HTTPException(404, "No such action")
    current = rows[0]["status"]
    if s.status not in store.STATUS_FLOW.get(current, []):
        raise HTTPException(409, f"Cannot move from {current} to {s.status}")
    # the move only applies if nobody moved the action in between (two people on the same board)
    moved = store.fetch("UPDATE actions SET status = %s, updated_at = now() WHERE id = %s AND status = %s RETURNING *",
                        [s.status, action_id, current])
    if not moved:
        raise HTTPException(409, "The action changed meanwhile: reload and try again")
    audit.write("action_status", id=action_id, old=current, new=s.status)
    return moved[0]


# ---------- exports ----------

class ExportIn(BaseModel):
    name: str = "target_list"
    filters: dict = {}
    sort: str = "priority"


def _export_query(e: ExportIn):
    f = Filters(**{k: v for k, v in e.filters.items() if k in Filters.__dataclass_fields__})
    where, params = f.where("customer_ref IS NOT NULL")
    order = SORTS.get(e.sort, SORTS["priority"])
    return f"SELECT {', '.join(EXPORT_COLUMNS)} FROM customer_scores WHERE {where} ORDER BY {order}", params


@router.post("/exports/preview")
def export_preview(e: ExportIn):
    sql, params = _export_query(e)
    n = query(f"SELECT count(*) AS n FROM ({sql})", params)[0]["n"]
    sample = query(sql + " LIMIT 5", params)
    return {"token": _issue("export", e.model_dump()), "rows": n, "columns": EXPORT_COLUMNS,
            "sample": sample, "filters": e.filters}


@router.post("/exports/confirm")
def export_confirm(t: TokenIn):
    e = ExportIn(**_redeem(t.token, "export"))
    sql, params = _export_query(e)
    rows = query(sql, params)
    store.insert("exports", name=e.name, filters=e.filters, row_count=len(rows))
    audit.write("export", name=e.name, filters=e.filters, rows=len(rows))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=EXPORT_COLUMNS)
    w.writeheader()
    w.writerows(rows)
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{e.name}.csv"'})


# ---------- saved views ----------

class ViewIn(BaseModel):
    name: str
    state: dict


@router.get("/views")
def views():
    return store.fetch("SELECT * FROM saved_views ORDER BY created_at DESC")


@router.post("/views")
def save_view(v: ViewIn):
    row = store.insert("saved_views", name=v.name, state=v.state)
    audit.write("view_saved", id=row["id"], name=v.name)
    return row
