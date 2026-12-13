"""Everything that changes state or leaves the app goes in two steps: preview, then confirm."""
import csv
import io
import json
import secrets
import time
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .. import audit, store
from ..deps import query
from ..services.common import Filters
from ..services.customers import SORTS

router = APIRouter(prefix="/api")

_pending = {}  # token -> (expiry, kind, payload)
TOKEN_TTL = 600
MAX_PENDING = 1000        # previews nobody confirms must not grow the dict without end
EXPORT_MAX_ROWS = 50_000  # one export is a target list, not a copy of the base
EXPORT_COLUMNS = ["customer_ref", "product", "offer_name", "gouvernorat", "ville", "home_site", "state",
                  "global", "qoe", "qos", "behaviour", "verdict", "owner", "action", "churn_p",
                  "value_month", "priority_tnd"]


def _issue(kind, payload):
    now = time.time()
    for t in [t for t, (exp, *_) in _pending.items() if exp < now]:
        _pending.pop(t)
    while len(_pending) >= MAX_PENDING:  # dicts keep insertion order: drop the oldest preview
        _pending.pop(next(iter(_pending)))
    token = secrets.token_urlsafe(16)
    _pending[token] = (now + TOKEN_TTL, kind, payload)
    return token


def _redeem(token, kind):
    item = _pending.pop(token, None)
    if not item or item[0] < time.time() or item[1] != kind:
        raise HTTPException(403, "Preview token missing, used or expired: preview again")
    return item[2]


def _small_json(v, limit):
    if len(json.dumps(v, default=str)) > limit:
        raise ValueError(f"must be under {limit} bytes of JSON")
    return v


# ---------- actions ----------

class ActionIn(BaseModel):
    kind: Literal["customer", "site", "zone"]
    target: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    owner: Optional[str] = Field(None, max_length=80)
    detail: dict = {}

    @field_validator("detail")
    @classmethod
    def _detail_size(cls, v):
        return _small_json(v, 4096)


class TokenIn(BaseModel):
    token: str = Field(max_length=64)


class StatusIn(BaseModel):
    status: Literal["to_validate", "in_progress", "done", "rejected"]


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

Code = Annotated[Optional[str], Field(max_length=80)]


class FiltersIn(BaseModel):
    """The same filters as the read endpoints, typed: a list or an object where a code is expected is a 422, not a 500."""
    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def _empty_is_unset(cls, v):
        # the screens send "" for a filter left on "All", as the read endpoints accept: it means unset
        return {k: (None if x == "" else x) for k, x in v.items()} if isinstance(v, dict) else v

    product: Code = None
    gov: Code = None
    deleg: Code = None
    site: Code = None
    offer: Code = None
    verdict: Code = None
    state: Code = None
    score_min: Optional[float] = Field(None, ge=0, le=100)
    score_max: Optional[float] = Field(None, ge=0, le=100)
    is_new: Optional[bool] = None
    preset: Code = None
    q: Code = None
    # the assistant's population filters (same definitions as backend/agent/data.py)
    value: Optional[Literal["high"]] = None
    churn_risk: Optional[Literal["high"]] = None
    silent: Optional[bool] = None
    max_qoe: Optional[float] = Field(None, ge=0, le=100)
    segment: Code = None
    imada: Code = None
    region: Code = None
    district: Code = None


class ExportIn(BaseModel):
    # the name becomes the file name in Content-Disposition: no quotes, slashes or line breaks
    name: str = Field("target_list", pattern=r"^[\w .-]{1,80}$")
    filters: FiltersIn = FiltersIn()
    sort: Literal["priority", "score", "churn", "value"] = "priority"


def _export_query(e: ExportIn):
    f = Filters(**e.filters.model_dump())
    where, params = f.where("customer_ref IS NOT NULL")
    order = SORTS[e.sort]
    return f"SELECT {', '.join(EXPORT_COLUMNS)} FROM customer_scores WHERE {where} ORDER BY {order}", params


@router.post("/exports/preview")
def export_preview(e: ExportIn):
    sql, params = _export_query(e)
    n = query(f"SELECT count(*) AS n FROM ({sql})", params)[0]["n"]
    sample = query(sql + " LIMIT 5", params)
    return {"token": _issue("export", e.model_dump()), "rows": min(n, EXPORT_MAX_ROWS), "matching": n,
            "capped": n > EXPORT_MAX_ROWS, "columns": EXPORT_COLUMNS, "sample": sample,
            "filters": e.filters.model_dump(exclude_none=True)}


@router.post("/exports/confirm")
def export_confirm(t: TokenIn):
    e = ExportIn(**_redeem(t.token, "export"))
    sql, params = _export_query(e)
    rows = query(sql + " LIMIT ?", params + [EXPORT_MAX_ROWS])
    filters = e.filters.model_dump(exclude_none=True)
    store.insert("exports", name=e.name, filters=filters, row_count=len(rows))
    audit.write("export", name=e.name, filters=filters, rows=len(rows))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=EXPORT_COLUMNS)
    w.writeheader()
    w.writerows(rows)
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{e.name}.csv"'})


# ---------- saved views ----------

class ViewIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    state: dict

    @field_validator("state")
    @classmethod
    def _state_size(cls, v):
        return _small_json(v, 16384)


@router.get("/views")
def views():
    return store.fetch("SELECT * FROM saved_views ORDER BY created_at DESC")


@router.post("/views")
def save_view(v: ViewIn):
    row = store.insert("saved_views", name=v.name, state=v.state)
    audit.write("view_saved", id=row["id"], name=v.name)
    return row
