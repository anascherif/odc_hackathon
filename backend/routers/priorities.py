from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.deps import get_reader
from backend.filters import Filters, common_filters
from backend.services import priorities as P

router = APIRouter(tags=["priorities"])


@router.get("/priorities/sites")
def sites(sort: str = "p", limit: int = Query(20, le=500), offset: int = 0, deleg: str | None = None,
          f: Filters = Depends(common_filters)) -> dict:
    try:
        return P.priority_sites(get_reader(), {**f.as_dict(), "deleg": deleg}, sort, limit, offset)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/priorities/customers")
def customers(limit: int = Query(50, le=500), offset: int = 0, f: Filters = Depends(common_filters)) -> dict:
    return P.priority_customers(get_reader(), f.as_dict(), limit, offset)


@router.get("/fixes")
def fixes() -> dict:
    return {"fixes": [{"id": k, **v} for k, v in P.FIXES.items()],
            "note": "Recovery rates from the reference engine; costs are editable assumptions."}
