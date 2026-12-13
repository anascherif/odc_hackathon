"""Response models. Shapes follow ``docs/architecture.md`` section 5."""

from __future__ import annotations

from pydantic import BaseModel


class Option(BaseModel):
    id: str
    label: str
    count: int | None = None


class OfferOption(Option):
    product: str


class UsageOption(BaseModel):
    id: str
    label: str
    products: list[str]
    proxy: bool


class PeriodOptions(BaseModel):
    day: list[str]
    week: list[str]
    month: list[str]
    default_type: str
    default: str | None


class Meta(BaseModel):
    data_mode: str
    periods: PeriodOptions
    products: list[Option]
    offers: list[OfferOption]
    segments: list[Option]
    value_segments: list[Option]
    usages: list[UsageOption]
    governorates: list[Option]
    grid: list[dict]
    action_threshold: int


class TableStatus(BaseModel):
    name: str
    rows: int
    updated_at: str
    used_by: str | None = None


class LlmStatus(BaseModel):
    provider: str | None
    configured: bool
    note: str


class DatabaseStatus(BaseModel):
    configured: bool
    reachable: bool
    note: str


class Health(BaseModel):
    status: str  # ok | degraded
    data_mode: str
    tables_dir: str
    tables: list[TableStatus]
    missing_tables: list[str]
    llm: LlmStatus
    database: DatabaseStatus
    uptime_s: int
