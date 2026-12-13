"""Tables and columns the backend relies on.

Source: ``docs/architecture.md`` section 3. When ``pipeline/common/schemas.py``
(task S3) lands on ``main``, this module should import from it instead of
repeating the names. Until then it is the one place where the backend names a
table or a column it needs, so a schema change is a one-file fix here.
"""

from __future__ import annotations

# Tables the API needs, grouped by the endpoints that read them.
EXPECTED_TABLES: dict[str, str] = {
    "dim_customer": "customers, meta",
    "dim_site": "zones, sites",
    "dim_cell": "sites",
    "customer_cells": "sites, quadrant, scorecard",
    "customer_scores": "customers, zones, dashboard, meta",
    "customer_history": "scorecard, bad starts",
    "behaviour_month": "scorecard, bad starts",
    "triage": "customers, zones, dashboard",
    "customer_priority": "priorities, customers",
    "priority_sites": "priorities",
    "site_kpis_30d": "recommended action",
    "agg_zone_month": "zone history, timeline, drift",
    "agg_zone_qos": "network layer, timeline, meta",
    "qos_site_day": "sites, quadrant",
    "qos_site_week": "sites, recurrence",
    "complaints": "customers, insights",
    "complaint_check": "insights",
}

PRODUCTS = ("mobile", "maxbox")

# Usages of the QoE score (plan Part F1) and the product lines they apply to.
USAGES: dict[str, dict] = {
    "voice": {"label": "Voice", "products": ["mobile"], "proxy": False},
    "data": {"label": "Browsing / data", "products": ["mobile", "maxbox"], "proxy": False},
    "video": {"label": "Video streaming", "products": ["mobile", "maxbox"], "proxy": True},
    "access": {"label": "Maxbox access", "products": ["maxbox"], "proxy": True},
}

PERIOD_TYPES = ("day", "week", "month")
LEVELS = ("national", "governorate", "delegation", "site")

# Brief grid (plan Part F4) and map buckets (design.md section 3).
GRID = [
    (90, "very_good", "Very good"),
    (80, "satisfactory", "Satisfactory"),
    (65, "degraded", "Degraded"),
    (50, "strongly_degraded", "Strongly degraded"),
    (0, "critical", "Critical"),
]
ACTION_THRESHOLD = 65
BUCKETS = [(0.10, "lt10"), (0.20, "10to20"), (0.35, "20to35"), (1.01, "ge35")]


def grid_label(score: float | None) -> str:
    if score is None:
        return "not_evaluated"
    for floor, key, _ in GRID:
        if score >= floor:
            return key
    return "critical"


def bucket(share_below_65: float | None, measured: int | None = None) -> str:
    if share_below_65 is None or not measured:
        return "not_evaluated"
    for upper, key in BUCKETS:
        if share_below_65 < upper:
            return key
    return "ge35"


# BSS `ligne_pdt` holds "Mobile" or "FWA 5G" (Maxbox). The API uses short ids.
PRODUCT_SQL = (
    "CASE WHEN lower(ligne_pdt) LIKE '%fwa%' OR lower(ligne_pdt) LIKE '%maxbox%' "
    "THEN 'maxbox' ELSE 'mobile' END"
)
PRODUCT_LABELS = {"mobile": "Mobile", "maxbox": "Maxbox"}
