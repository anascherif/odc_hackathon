"""Zone figures: every one is an aggregate of customer_scores (the customer is the unit)."""
from ..deps import query, query_one
from .common import AGG, LEVELS, Filters, bucket, grid_label

VERDICTS = ["network", "device", "customer_side", "undetermined"]


def _decorate(row):
    row["bucket"] = bucket(row["share_below_65"])
    row["grid_label"] = grid_label(row["mean_score"])
    if row.get("mean_score") is not None and row.get("mean_prev") is not None:
        row["trend"] = round(row["mean_score"] - row["mean_prev"], 1)
    return row


def list_zones(level, f: Filters):
    id_col, name_col = LEVELS[level]
    where, params = f.where()
    rows = query(f"""
        SELECT {id_col} AS id, any_value({name_col}) AS name, any_value(gouvernorat) AS gouvernorat, {AGG}
        FROM customer_scores WHERE {where}
        GROUP BY {id_col} ORDER BY share_below_65 DESC NULLS LAST""", params)
    return [_decorate(r) for r in rows]


def verdict_split(f: Filters, extra=None, extra_params=()):
    where, params = f.where(extra)
    params = params + list(extra_params)
    rows = query(f"""SELECT verdict, count(*) AS n FROM customer_scores
                     WHERE {where} AND state = 'measured' AND global < 65 GROUP BY verdict""", params)
    counts = {r["verdict"] or "undetermined": r["n"] for r in rows}
    total = sum(counts.values()) or 1
    return [{"verdict": v, "n": counts.get(v, 0), "share": round(100 * counts.get(v, 0) / total, 1)} for v in VERDICTS]


def zone_panel(level, zone_id, f: Filters):
    id_col, name_col = LEVELS[level]
    where, params = f.where(f"{id_col} = ?")
    params = params + [zone_id]
    row = query_one(f"SELECT any_value({name_col}) AS name, {AGG} FROM customer_scores WHERE {where}", params)
    if not row or not row["customers"]:
        return None
    row = _decorate(row)
    row.update(level=level, id=zone_id)
    national = query_one(f"SELECT {AGG} FROM customer_scores WHERE {f.where()[0]}", f.where()[1])
    split = verdict_split(f, f"{id_col} = ?", [zone_id])
    worst_sites = query(f"""
        SELECT home_site AS site_code, any_value(ville) AS ville, {AGG}
        FROM customer_scores WHERE {where}
        GROUP BY home_site HAVING count(*) FILTER (WHERE state = 'measured') >= 3
        ORDER BY share_below_65 DESC NULLS LAST LIMIT 5""", params)
    row["verdicts"] = split
    row["worst_sites"] = [_decorate(s) for s in worst_sites]
    row["why"] = why_critical(row, national, split)
    row["source"] = "customer_scores · measured customers only in averages"
    return row


def why_critical(zone, national, split):
    """Plain-language bullets, each tied to a figure (ported idea of buildWhyCritical)."""
    out = []
    if zone["share_below_65"] is not None and national["share_below_65"]:
        ratio = zone["share_below_65"] / national["share_below_65"]
        if ratio >= 1.3:
            out.append(f"{zone['share_below_65']} % of measured customers are below 65, "
                       f"{ratio:.1f}× the national rate ({national['share_below_65']} %).")
    top = max(split, key=lambda s: s["n"])
    if top["n"]:
        out.append(f"Probable cause for most unhappy customers: {top['verdict'].replace('_', ' ')} "
                   f"({top['share']} % of those below 65).")
    if zone.get("trend") is not None and zone["trend"] <= -2:
        out.append(f"Mean score fell {abs(zone['trend'])} points against the previous period.")
    if zone["coverage"] is not None and zone["coverage"] < 60:
        out.append(f"Only {zone['coverage']} % of customers are measured: read with care.")
    if not out:
        out.append("No figure stands out against the national level.")
    return out


def site_panel(site_code, f: Filters):
    panel = zone_panel("site", site_code, f)
    if not panel:
        return None
    site = query_one("SELECT * FROM dim_site WHERE site_code = ?", [site_code]) or {}
    panel.update(site=site, name=site_code)
    # Device concentration among unhappy customers: the "green but angry" signal
    panel["devices"] = query("""
        SELECT device_model, count(*) AS n FROM customer_scores
        WHERE home_site = ? AND state = 'measured' AND global < 65
        GROUP BY 1 ORDER BY n DESC LIMIT 3""", [site_code])
    return panel


def dashboard(f: Filters):
    where, params = f.where()
    nat = _decorate(query_one(f"SELECT {AGG} FROM customer_scores WHERE {where}", params))
    parts = []
    for key, label in [("global", "Global"), ("qoe", "QoE"), ("qos", "QoS"), ("behaviour", "Behaviour")]:
        r = query_one(f"""
            SELECT round(avg({key}) FILTER (WHERE state = 'measured'), 1) AS score,
                   round(100.0 * count(*) FILTER (WHERE state = 'measured' AND {key} < 65)
                         / nullif(count(*) FILTER (WHERE state = 'measured'), 0), 1) AS share_below_65
            FROM customer_scores WHERE {where}""", params)
        parts.append({"key": key, "label": label, **r, "grid_label": grid_label(r["score"])})
    parts[0]["trend"] = nat.get("trend")
    matrix = query(f"""
        SELECT product,
               round(avg(global) FILTER (WHERE state = 'measured'), 1) AS global,
               round(avg(qoe) FILTER (WHERE state = 'measured'), 1) AS qoe,
               round(avg(qos), 1) AS qos, round(avg(behaviour), 1) AS behaviour,
               count(*) AS customers,
               round(100.0 * count(*) FILTER (WHERE state = 'measured') / count(*), 1) AS coverage
        FROM customer_scores WHERE {where} GROUP BY product ORDER BY product""", params)
    return {
        "national": nat,
        "tiles": parts,
        "matrix": matrix,
        "verdicts": verdict_split(f),
        "top_zones": list_zones("governorate", f)[:8],
    }
