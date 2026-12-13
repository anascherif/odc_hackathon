from __future__ import annotations

from fastapi import APIRouter

from backend.deps import get_reader, get_settings
from backend.schemas import Meta
from backend.services.meta import build_meta

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=Meta)
def meta() -> dict:
    """Periods, product lines, offers, segments, usages and the data mode."""
    return build_meta(get_reader(), get_settings().data_mode)
