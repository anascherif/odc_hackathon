from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.deps import get_reader
from backend.filters import Filters, common_filters
from backend.services import trust as TR

router = APIRouter(tags=["trust"])


@router.get("/quality")
def quality() -> dict:
    return TR.quality(get_reader())


@router.get("/formulas")
def formulas() -> dict:
    return TR.formulas()


@router.get("/models")
def models() -> dict:
    return TR.models(get_reader())


@router.get("/proof")
def proof(metric: str, level: str | None = None, zone_id: str | None = None, f: Filters = Depends(common_filters)) -> dict:
    try:
        return TR.proof(get_reader(), metric, f.as_dict(), level, zone_id)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/drift")
def drift() -> dict:
    return TR.drift(get_reader())
