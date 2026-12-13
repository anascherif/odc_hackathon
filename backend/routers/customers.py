from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.deps import get_reader
from backend.filters import Filters, common_filters
from backend.services import customers as C

router = APIRouter(tags=["customers"])


@router.get("/customers")
def list_customers(sort: str = "priority", limit: int = Query(50, le=500), offset: int = 0,
                   state: str | None = None, verdict: str | None = None, grid: str | None = None, site: str | None = None,
                   deleg: str | None = None, value_segment: str | None = None, below_65: bool = False, silent: bool = False,
                   f: Filters = Depends(common_filters)) -> dict:
    extra = dict(state=state, verdict=verdict, grid=grid, site=site, deleg=deleg, value_segment=value_segment, below_65=below_65, silent=silent)
    try:
        return C.list_customers(get_reader(), f.as_dict(), extra, sort, limit, offset)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/customers/{ref}")
def scorecard(ref: str) -> dict:
    try:
        return C.scorecard(get_reader(), ref)
    except KeyError:
        raise HTTPException(404, f"customer {ref} not found")
