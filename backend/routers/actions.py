"""Actions, exports and saved views: two-step (preview → confirm), stored in Postgres, audited."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.deps import get_reader, get_store
from backend.services import customers as C
from backend.store import STATUSES, actor

router = APIRouter(tags=["actions"])
EXPORT_LIMIT = 50_000
ACTION_KINDS = ("network_fix", "retention", "device_offer", "care_callback", "other")
TARGET_TYPES = ("site", "zone", "customer", "population")


class ActionIn(BaseModel):
    kind: str = Field(description=f"one of {ACTION_KINDS}")
    target_type: str = Field(description=f"one of {TARGET_TYPES}")
    target_id: str
    title: str
    owner: str | None = None
    details: dict = Field(default_factory=dict)


class Confirm(BaseModel):
    token: str


class ActionPatch(BaseModel):
    status: str | None = None
    note: str | None = None


class ExportIn(BaseModel):
    kind: str = "customers"
    filters: dict = Field(default_factory=dict)  # common filters + list filters (state, verdict, below_65, silent, site, deleg …)
    sort: str = "priority"


class ViewIn(BaseModel):
    name: str
    state: dict  # zoom, centre, filters, selection, layer


def _store():
    try:
        return get_store()
    except Exception as e:  # noqa: BLE001 — surface a clear 503 when Postgres is down
        raise HTTPException(503, f"database unavailable: {e}")


# Actions ---------------------------------------------------------------------------------------
@router.post("/actions/preview")
def action_preview(body: ActionIn, request: Request) -> dict:
    if body.kind not in ACTION_KINDS or body.target_type not in TARGET_TYPES:
        raise HTTPException(422, f"kind must be one of {ACTION_KINDS}, target_type one of {TARGET_TYPES}")
    summary = {"title": body.title, "target": f"{body.target_type} {body.target_id}", "owner": body.owner,
               "status_after_confirm": "to_validate", "kind": body.kind}
    return _store().preview("action", body.model_dump(), summary, actor(request.headers))


@router.post("/actions/confirm")
def action_confirm(body: Confirm, request: Request) -> dict:
    st, who = _store(), actor(request.headers)
    try:
        pending = st.take(body.token, "action")
    except (KeyError, ValueError) as e:
        raise HTTPException(409, str(e))
    row = st.create_action(pending["payload"], who)
    st.audit({"actor": who, "event": "action.create", "id": row["id"], "requested_by": pending["requested_by"], "summary": pending["summary"]})
    return row


@router.get("/actions")
def list_actions(status: str | None = None, target_type: str | None = None) -> dict:
    if status and status not in STATUSES:
        raise HTTPException(422, f"status must be one of {STATUSES}")
    return {"rows": _store().list_actions(status, target_type), "statuses": STATUSES}


@router.patch("/actions/{action_id}")
def patch_action(action_id: int, body: ActionPatch, request: Request) -> dict:
    try:
        return _store().update_action(action_id, body.status, body.note, actor(request.headers))
    except KeyError:
        raise HTTPException(404, f"action {action_id} not found")
    except ValueError as e:
        raise HTTPException(409, str(e))


# Exports ---------------------------------------------------------------------------------------
def _split(filters: dict) -> tuple[dict, dict]:
    common = {k: filters.get(k, "all") for k in ("product", "offer", "segment", "usage", "gov")}
    common.update(period_type=filters.get("period_type", "month"), period=filters.get("period"))
    extra = {k: filters.get(k) for k in ("state", "verdict", "grid", "site", "deleg", "value_segment", "below_65", "silent")}
    return common, extra


@router.post("/exports/preview")
def export_preview(body: ExportIn, request: Request) -> dict:
    if body.kind != "customers":
        raise HTTPException(422, "only customer exports are available")
    common, extra = _split(body.filters)
    try:
        res = C.list_customers(get_reader(), common, extra, body.sort, 5, 0)
    except ValueError as e:
        raise HTTPException(422, str(e))
    summary = {"rows": min(res["total"], EXPORT_LIMIT), "total_matching": res["total"], "sample": res["rows"],
               "columns": list(res["rows"][0]) if res["rows"] else [], "note": "Pseudonymised references only; no msisdn, no complaint text."}
    return _store().preview("export", body.model_dump(), summary, actor(request.headers))


@router.post("/exports/confirm")
def export_confirm(body: Confirm, request: Request):
    st, who = _store(), actor(request.headers)
    try:
        pending = st.take(body.token, "export")
    except (KeyError, ValueError) as e:
        raise HTTPException(409, str(e))
    p = pending["payload"]
    common, extra = _split(p["filters"])
    res = C.list_customers(get_reader(), common, extra, p["sort"], EXPORT_LIMIT, 0)
    buf = io.StringIO()
    if res["rows"]:
        w = csv.DictWriter(buf, fieldnames=list(res["rows"][0]))
        w.writeheader()
        w.writerows(res["rows"])
    name = f"netvision_customers_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv"
    rec = st.record_export(p["kind"], p["filters"], len(res["rows"]), name, who)
    st.audit({"actor": who, "event": "export.confirm", "id": rec["id"], "rows": len(res["rows"]), "filters": p["filters"],
              "requested_by": pending["requested_by"]})
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{name}"', "X-Export-Rows": str(len(res["rows"]))})


@router.get("/exports")
def list_exports() -> dict:
    return {"rows": _store().list_exports()}


# Views -----------------------------------------------------------------------------------------
@router.post("/views/preview")
def view_preview(body: ViewIn, request: Request) -> dict:
    summary = {"name": body.name, "filters": body.state.get("filters"), "selection": body.state.get("selection")}
    return _store().preview("view", body.model_dump(), summary, actor(request.headers))


@router.post("/views/confirm")
def view_confirm(body: Confirm, request: Request) -> dict:
    st, who = _store(), actor(request.headers)
    try:
        pending = st.take(body.token, "view")
    except (KeyError, ValueError) as e:
        raise HTTPException(409, str(e))
    row = st.create_view(pending["payload"]["name"], pending["payload"]["state"], who)
    st.audit({"actor": who, "event": "view.save", "id": row["id"], "name": row["name"]})
    return row


@router.get("/views")
def list_views() -> dict:
    return {"rows": _store().list_views()}


@router.get("/audit")
def audit(limit: int = 100) -> dict:
    return {"rows": _store().read_audit(limit)}
