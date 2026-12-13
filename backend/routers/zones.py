from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend import tables as T
from backend.deps import get_reader
from backend.filters import Filters, common_filters
from backend.services import zones as Z

router = APIRouter(tags=["map"])


@router.get("/zones")
def list_zones(level: str = Query("governorate"), parent: str | None = None, layer: str = Query("qoe"),
               f: Filters = Depends(common_filters)) -> dict:
    """One row per zone for colouring: share of measured customers below 65, bucket, network and complaint layers."""
    if level not in Z.ZONE_COL:
        raise HTTPException(422, f"level must be one of {list(Z.ZONE_COL)}")
    if layer not in Z.LAYERS:
        raise HTTPException(422, f"layer must be one of {Z.LAYERS}")
    rows = Z.list_zones(get_reader(), level, parent, layer, f.as_dict())
    return {"level": level, "parent": parent, "layer": layer, "filters": f.active(), "period_note": Z.SNAPSHOT_NOTE,
            "buckets": [{"id": k, "upper": u} for u, k in T.BUCKETS], "zones": rows}


@router.get("/zones/{level}/{zone_id}")
def zone_panel(level: str, zone_id: str, f: Filters = Depends(common_filters)) -> dict:
    if level not in ("national", *Z.ZONE_COL):
        raise HTTPException(422, "unknown level")
    return Z.zone_panel(get_reader(), level, zone_id, f.as_dict())


@router.get("/zones/{level}/{zone_id}/history")
def zone_history(level: str, zone_id: str, product: str = "all") -> dict:
    return {"level": level, "zone_id": zone_id, "months": Z.zone_history(get_reader(), level, zone_id, product)}


@router.get("/sites/{site_code}")
def site(site_code: str, f: Filters = Depends(common_filters)) -> dict:
    try:
        return Z.site_detail(get_reader(), site_code, f.as_dict())
    except KeyError:
        raise HTTPException(404, f"site {site_code} not found")


@router.get("/sites/{site_code}/customers")
def site_customers(site_code: str, limit: int = Query(200, le=1000), offset: int = 0, f: Filters = Depends(common_filters)) -> dict:
    return Z.site_customers(get_reader(), site_code, f.as_dict(), limit, offset)
