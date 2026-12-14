"""Two zones side by side (B4): the same aggregate, the same formulas, the gap between them."""
from ..deps import query_one
from .common import AGG, LEVELS, Filters
from .zones import _decorate, verdict_split

# what the comparison shows, and which way is better (None: neither, it is a size)
METRICS = [
    ("share_below_65", "Measured customers below 65", "%", "down"),
    ("mean_score", "Mean global score", "/100", "up"),
    ("mean_qoe", "Mean QoE", "/100", "up"),
    ("mean_qos", "Mean network score (QoS)", "/100", "up"),
    ("mean_behaviour", "Mean behaviour score", "/100", "up"),
    ("coverage", "Customers measured", "%", "up"),
    ("churn_rate", "Expected churn rate", "%", "down"),
    ("complaints_per_1000", "Contacts per 1,000 customers, 3 months", "", "down"),
    ("silent_per_1000", "Silent sufferers per 1,000 customers", "", "down"),
    ("customers", "Customers", "", None),
    ("below_65", "Customers below 65", "", None),
    ("priority_tnd", "Value at risk", "TND", None),
]


def parse_ref(ref):
    """'governorate:TN31' -> ('governorate', 'TN31'); 'national' -> ('national', None). None when malformed."""
    if ref == "national":
        return "national", None
    level, _, zone_id = (ref or "").partition(":")
    if level not in LEVELS or not zone_id:
        return None
    return level, zone_id


def _side(level, zone_id, f: Filters):
    if level == "national":
        where, params = f.where()
        row = query_one(f"SELECT 'National' AS name, {AGG} FROM customer_scores WHERE {where}", params)
        split = verdict_split(f)
    else:
        id_col, name_col = LEVELS[level]
        where, params = f.where(f"{id_col} = ?")
        params = params + [zone_id]
        row = query_one(f"SELECT any_value({name_col}) AS name, {AGG} FROM customer_scores WHERE {where}", params)
        split = verdict_split(f, f"{id_col} = ?", [zone_id])
    if not row or not row["customers"]:
        return None
    row = _decorate(row)
    row.update(level=level, id=zone_id, verdicts=split)
    return row


def compare(a_ref, b_ref, f: Filters):
    """Returns (result, error). Each side is computed with the same filters; the gap is a minus b."""
    pa, pb = parse_ref(a_ref), parse_ref(b_ref)
    if not pa or not pb:
        return None, "a and b must be 'national' or '<level>:<id>' with level in " + ", ".join(LEVELS)
    a, b = _side(*pa, f), _side(*pb, f)
    if not a or not b:
        return None, f"No customer in {a_ref if not a else b_ref} for these filters"
    rows = []
    for key, label, unit, better in METRICS:
        va, vb = a.get(key), b.get(key)
        gap = round(va - vb, 2) if va is not None and vb is not None else None
        lead = None
        if gap and better:
            lead = "a" if (gap > 0) == (better == "up") else "b"
        rows.append({"metric": key, "label": label, "unit": unit, "a": va, "b": vb, "gap": gap,
                     "better": better, "leader": lead})
    return {"a": a, "b": b, "metrics": rows, "filters": f.as_dict(),
            "note": "One QoE period exists (the SmartCare window): two zones can be compared, not two months of QoE. "
                    "Averages count measured customers only.",
            "source": "customer_scores · same formulas for both sides"}, None
