"""Common filters of every list and map endpoint (architecture.md §5)."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from fastapi import HTTPException, Query

from backend import tables as T


@dataclass
class Filters:
    period_type: str = "month"
    period: str | None = None
    product: str = "all"
    offer: str = "all"
    segment: str = "all"
    usage: str = "all"
    gov: str = "all"

    def as_dict(self) -> dict:
        return asdict(self)

    def active(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v not in (None, "", "all")}


def common_filters(
    period_type: str = Query("month", description="day, week or month"),
    period: str | None = Query(None, description="2026-11, 2026-W48 or 2026-11-30"),
    product: str = Query("all", description="all, mobile or maxbox"),
    offer: str = Query("all"),
    segment: str = Query("all"),
    usage: str = Query("all", description="all, voice, data, video or access"),
    gov: str = Query("all", description="governorate id, e.g. TN11"),
) -> Filters:
    if period_type not in T.PERIOD_TYPES:
        raise HTTPException(422, f"period_type must be one of {T.PERIOD_TYPES}")
    if product not in ("all", *T.PRODUCTS):
        raise HTTPException(422, f"product must be all or one of {T.PRODUCTS}")
    if usage not in ("all", *T.USAGES):
        raise HTTPException(422, f"usage must be all or one of {list(T.USAGES)}")
    return Filters(period_type, period, product, offer, segment, usage, gov)
