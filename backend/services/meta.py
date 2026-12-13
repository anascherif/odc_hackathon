"""Filter options for the UI and the agent: periods, products, offers, segments, usages."""

from __future__ import annotations

from backend import tables as T
from backend.deps import TableReader
from backend.services.zones import SNAPSHOT_NOTE, SNAPSHOT_PERIOD


def _periods(reader: TableReader) -> dict:
    out: dict[str, list[str]] = {p: [] for p in T.PERIOD_TYPES}
    if reader.has("agg_zone_qos"):
        rows = reader.query(
            "SELECT DISTINCT period_type, period FROM agg_zone_qos WHERE level = 'national' ORDER BY period_type, period"
        )
        for r in rows:
            if r["period_type"] in out:
                out[r["period_type"]].append(str(r["period"]))
    default_type = "month" if out["month"] else next((p for p in T.PERIOD_TYPES if out[p]), "month")
    # The customer snapshot is November 2026 (BSS); later KPI months exist for the network layer only.
    default = SNAPSHOT_PERIOD if SNAPSHOT_PERIOD in out[default_type] else (out[default_type][-1] if out[default_type] else None)
    return {**out, "default_type": default_type, "default": default, "snapshot": SNAPSHOT_PERIOD, "snapshot_note": SNAPSHOT_NOTE}


def _products(reader: TableReader) -> list[dict]:
    if not reader.has("customer_scores"):
        return [{"id": p, "label": T.PRODUCT_LABELS[p], "count": None} for p in T.PRODUCTS]
    rows = reader.query("SELECT product AS id, count(*) AS n FROM customer_scores GROUP BY 1 ORDER BY 1")
    return [{"id": r["id"], "label": T.PRODUCT_LABELS.get(r["id"], r["id"]), "count": r["n"]} for r in rows]


def _offers(reader: TableReader) -> list[dict]:
    if not reader.has("customer_scores"):
        return []
    rows = reader.query(
        "SELECT product, offer_name, count(*) AS n FROM customer_scores "
        "WHERE offer_name IS NOT NULL GROUP BY 1, 2 ORDER BY 1, n DESC"
    )
    return [{"id": r["offer_name"], "label": r["offer_name"], "product": r["product"], "count": r["n"]} for r in rows]


def _distinct(reader: TableReader, table: str, column: str) -> list[dict]:
    if not reader.has(table):
        return []
    if column not in {r["column_name"] for r in reader.query(f'DESCRIBE "{table}"')}:
        return []
    rows = reader.query(
        f'SELECT "{column}" AS v, count(*) AS n FROM "{table}" WHERE "{column}" IS NOT NULL GROUP BY 1 ORDER BY 1'
    )
    return [{"id": str(r["v"]), "label": str(r["v"]), "count": r["n"]} for r in rows]


def _governorates(reader: TableReader) -> list[dict]:
    if not reader.has("dim_site"):
        return []
    rows = reader.query(
        "SELECT gov_id, any_value(gouvernorat) AS name, count(*) AS n FROM dim_site "
        "WHERE gov_id IS NOT NULL GROUP BY 1 ORDER BY 2"
    )
    return [{"id": r["gov_id"], "label": r["name"], "count": r["n"]} for r in rows]


def build_meta(reader: TableReader, data_mode: str) -> dict:
    return {
        "data_mode": data_mode,
        "periods": _periods(reader),
        "products": _products(reader),
        "offers": _offers(reader),
        "segments": _distinct(reader, "customer_scores", "segment"),
        "value_segments": _distinct(reader, "customer_scores", "value_segment"),
        "usages": [{"id": k, **v} for k, v in T.USAGES.items()],
        "governorates": _governorates(reader),
        "grid": [{"min": floor, "id": key, "label": label} for floor, key, label in T.GRID],
        "action_threshold": T.ACTION_THRESHOLD,
    }
