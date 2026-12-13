from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.deps import get_reader
from backend.filters import Filters, common_filters
from backend.services import dashboard as D

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def dashboard(f: Filters = Depends(common_filters)) -> dict:
    return D.dashboard(get_reader(), f.as_dict())


@router.get("/timeline")
def timeline(level: str = "national", zone_id: str = "TN", product: str = "all") -> dict:
    return D.timeline(get_reader(), level, zone_id, product)


@router.get("/quadrant")
def quadrant(min_customers: int = Query(20, ge=5), f: Filters = Depends(common_filters)) -> dict:
    return D.quadrant(get_reader(), f.as_dict(), min_customers)


@router.get("/insights/{name}")
def insights(name: str, limit: int = Query(100, le=1000), f: Filters = Depends(common_filters)) -> dict:
    r, fd = get_reader(), f.as_dict()
    if name == "silent-sufferers":
        return D.silent_sufferers(r, fd, limit)
    if name == "customer-was-right":
        return D.customer_was_right(r, fd)
    if name == "bad-starts":
        return D.bad_starts(r, fd, limit)
    if name == "complaints":
        return D.complaints_insight(r, fd)
    raise HTTPException(404, "insight must be silent-sufferers, customer-was-right, bad-starts or complaints")


@router.get("/compare")
def compare(a: str, b: str, f: Filters = Depends(common_filters)) -> dict:
    """Two zones side by side: ``a`` and ``b`` as level:id, e.g. governorate:TN61."""
    try:
        la, ia = a.split(":", 1)
        lb, ib = b.split(":", 1)
    except ValueError:
        raise HTTPException(422, "a and b must be level:id")
    return D.compare(get_reader(), (la, ia), (lb, ib), f.as_dict())
