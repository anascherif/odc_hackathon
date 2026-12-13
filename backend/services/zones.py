"""Zones and sites: map colouring, side panel, site customers (task B2).

The customer layers are aggregated live from ``customer_scores`` (one row per customer, about
110k rows), so every filter combination is exact and the map always equals a direct count.
History (trend, previous period) comes from ``agg_zone_month``; the network layer for any day,
week or month comes from ``agg_zone_qos``.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from backend import tables as T
from backend.deps import REPO_ROOT, TableReader

SNAPSHOT_PERIOD = "2026-11"  # customer scores: BSS November + SmartCare window 22 Nov – 10 Dec
SNAPSHOT_NOTE = "Scores of November 2026; QoE measured over the SmartCare window (22 Nov – 10 Dec)"
LAYERS = ("qoe", "network", "churn", "complaints", "technologies")
USAGE_COL = {"voice": "qoe_voice", "data": "qoe_data", "video": "qoe_video", "access": "qoe_access"}
CHILD = {"national": "governorate", "governorate": "delegation", "delegation": "site", "site": None}
ZONE_COL = {"governorate": "s.gov_id", "delegation": "s.deleg_id", "site": "c.site_code"}
PARENT_COL = {"governorate": None, "delegation": "s.gov_id", "site": "s.deleg_id"}


@lru_cache(maxsize=1)
def registry() -> dict[str, Any]:
    reg = json.loads((REPO_ROOT / "frontend" / "public" / "geo" / "admin_registry.json").read_text(encoding="utf-8"))
    govs = {g["gov_id"]: g for g in reg["governorates"]}
    delegs = {d["deleg_id"]: d for d in reg["delegations"]}
    return {"gov": govs, "deleg": delegs}


def zone_name(level: str, zone_id: str, reader: TableReader | None = None) -> str:
    reg = registry()
    if level == "national":
        return "Tunisia"
    if level == "governorate":
        return reg["gov"].get(zone_id, {}).get("gov_name", zone_id)
    if level == "delegation":
        return reg["deleg"].get(zone_id, {}).get("deleg_name", zone_id)
    if level == "site" and reader is not None and reader.has("dim_site"):
        v = reader.scalar("SELECT ville FROM dim_site WHERE site_code = ?", [zone_id])
        return f"{zone_id} · {v}" if v else zone_id
    return zone_id


def zone_parent(level: str, zone_id: str, reader: TableReader) -> str | None:
    if level == "governorate":
        return "TN"
    if level == "delegation":
        return registry()["deleg"].get(zone_id, {}).get("gov_id")
    if level == "site":
        return reader.scalar("SELECT deleg_id FROM dim_site WHERE site_code = ?", [zone_id])
    return None


def customer_filters(f: dict, alias: str = "c") -> tuple[str, list]:
    """WHERE clause for the common filters on customer_scores (+ dim_site as s)."""
    where, params = ["TRUE"], []
    if f.get("product") and f["product"] != "all":
        where.append(f"{alias}.product = ?")
        params.append(f["product"])
    if f.get("offer") and f["offer"] != "all":
        where.append(f"{alias}.offer_name = ?")
        params.append(f["offer"])
    if f.get("segment") and f["segment"] != "all":
        where.append(f"coalesce({alias}.segment, {alias}.value_segment) = ?")
        params.append(f["segment"])
    if f.get("gov") and f["gov"] != "all":
        where.append("s.gov_id = ?")
        params.append(f["gov"])
    return " AND ".join(where), params


def score_expr(f: dict, alias: str = "c") -> tuple[str, str]:
    """(score expression, measured condition) for the current usage filter."""
    usage = f.get("usage")
    if usage in USAGE_COL:
        col = f"{alias}.{USAGE_COL[usage]}"
        return col, f"{col} IS NOT NULL"
    return f"{alias}.global", f"{alias}.state = 'measured'"


def _segment_col(reader: TableReader) -> bool:
    cols = {r["column_name"] for r in reader.query("DESCRIBE customer_scores")}
    return "segment" in cols


def scores_source(reader: TableReader) -> str:
    """customer_scores with triage and priority joined, as one relation ``c``."""
    seg = "" if _segment_col(reader) else ", NULL::VARCHAR AS segment"
    tri = ("LEFT JOIN triage t USING (msisdn)" if reader.has("triage")
           else "LEFT JOIN (SELECT NULL::VARCHAR AS msisdn, NULL::VARCHAR AS verdict) t USING (msisdn)")
    pri = ("LEFT JOIN customer_priority p USING (msisdn)" if reader.has("customer_priority")
           else "LEFT JOIN (SELECT NULL::VARCHAR AS msisdn, NULL::DOUBLE AS priority_tnd) p USING (msisdn)")
    return f"(SELECT cs.*, t.verdict, p.priority_tnd{seg} FROM customer_scores cs {tri} {pri})"


def list_zones(reader: TableReader, level: str, parent: str | None, layer: str, f: dict) -> list[dict]:
    if level not in ZONE_COL:
        raise ValueError(f"level must be one of {list(ZONE_COL)}")
    where, params = customer_filters(f)
    score, measured = score_expr(f)
    zone = ZONE_COL[level]
    pcol = PARENT_COL[level]
    if parent and pcol:
        where += f" AND {pcol} = ?"
        params.append(parent)
    rows = reader.query(f"""
        SELECT {zone} AS zone_id, count(*) AS customers,
               count_if({measured}) AS measured,
               count_if({measured} AND {score} < {T.ACTION_THRESHOLD}) AS below_65,
               round(avg({score}) FILTER (WHERE {measured}), 1) AS mean_score,
               round(sum(c.churn_p), 1) AS churn_expected, round(avg(c.churn_p), 4) AS churn_rate,
               count_if(c.state = 'partial') AS partial
        FROM {scores_source(reader)} c LEFT JOIN dim_site s ON s.site_code = c.site_code
        WHERE {where} AND {zone} IS NOT NULL GROUP BY 1""", params)
    by_id = {r["zone_id"]: r for r in rows}

    # Network layer and complaints come from the zone tables for the selected period.
    net = _network(reader, level, f, list(by_id) if level == "site" else None)
    comp = _complaints(reader, level, f)
    out = []
    ids = set(by_id) | (set(net) if level != "site" else set())
    if level == "governorate":
        ids |= set(registry()["gov"])
    for zid in ids:
        r = by_id.get(zid, {"zone_id": zid, "customers": 0, "measured": 0, "below_65": 0, "mean_score": None,
                            "churn_expected": None, "churn_rate": None, "partial": 0})
        share = r["below_65"] / r["measured"] if r["measured"] else None
        n = net.get(zid, {})
        out.append({
            **r, "zone_name": zone_name(level, zid, reader) if level != "site" else zid,
            "share_below_65": round(share, 4) if share is not None else None,
            "bucket": T.bucket(share, r["measured"]),
            "coverage": round(r["measured"] / r["customers"], 3) if r["customers"] else None,
            "mean_qos": n.get("mean_qos"), "sites_below_65": n.get("sites_below_65"), "main_cause": n.get("main_cause"),
            "complaints_per_1000": comp.get(zid),
        })
    if level == "site" and out:
        coords = {r["site_code"]: r for r in reader.query(
            "SELECT site_code, latitude, longitude, ville, technos, deleg_id, gov_id FROM dim_site WHERE site_code IN (SELECT unnest(?::VARCHAR[]))",
            [[z["zone_id"] for z in out]])}
        for z in out:
            c = coords.get(z["zone_id"], {})
            z.update(lat=c.get("latitude"), lon=c.get("longitude"), ville=c.get("ville"), technos=c.get("technos"), deleg_id=c.get("deleg_id"), gov_id=c.get("gov_id"))
            z["zone_name"] = f"{z['zone_id']} · {c['ville']}" if c.get("ville") else z["zone_id"]
    out.sort(key=lambda z: (z["share_below_65"] is None, -(z["share_below_65"] or 0)))
    return out


def _network(reader: TableReader, level: str, f: dict, site_ids: list[str] | None) -> dict[str, dict]:
    if not reader.has("agg_zone_qos"):
        return {}
    ptype = f.get("period_type") or "month"
    period = f.get("period") or SNAPSHOT_PERIOD
    rows = reader.query("SELECT zone_id, mean_qos, sites_below_65, main_cause FROM agg_zone_qos WHERE level = ? AND period_type = ? AND period = ?",
                        [level, ptype, period])
    return {r["zone_id"]: r for r in rows}


def _complaints(reader: TableReader, level: str, f: dict) -> dict[str, float]:
    if not reader.has("agg_zone_month"):
        return {}
    month = int((f.get("period") or SNAPSHOT_PERIOD)[:7].replace("-", "")) if (f.get("period_type") or "month") == "month" else int(SNAPSHOT_PERIOD.replace("-", ""))
    product = f.get("product") or "all"
    rows = reader.query("SELECT zone_id, complaints_per_1000 FROM agg_zone_month WHERE level = ? AND month = ? AND product = ?",
                        [level, month, product if product != "all" else "all"])
    return {r["zone_id"]: r["complaints_per_1000"] for r in rows}


def zone_history(reader: TableReader, level: str, zone_id: str, product: str = "all") -> list[dict]:
    if not reader.has("agg_zone_month"):
        return []
    return reader.query("""SELECT month, customers, mean_partial, share_below_65_partial, mean_behaviour, mean_qos, churn_rate, complaints_per_1000
                           FROM agg_zone_month WHERE level = ? AND zone_id = ? AND product = ? ORDER BY month""",
                        [level, zone_id, product or "all"])


def col_c(col: str) -> str:
    return f"c.{col}"


def zone_panel(reader: TableReader, level: str, zone_id: str, f: dict) -> dict:
    """The brief's eight side-panel items for a zone (national, governorate, delegation, site)."""
    where, params = customer_filters(f)
    score, measured = score_expr(f)
    if level != "national":
        where += f" AND {ZONE_COL[level]} = ?"
        params.append(zone_id)
    src = f"{scores_source(reader)} c LEFT JOIN dim_site s ON s.site_code = c.site_code"
    head = reader.query(f"""
        SELECT count(*) AS customers, count_if({measured}) AS measured,
               count_if({measured} AND {score} < {T.ACTION_THRESHOLD}) AS below_65,
               round(avg({score}) FILTER (WHERE {measured}), 1) AS mean_score,
               round(avg(c.partial_score), 1) AS mean_partial,
               round(avg(c.qoe), 1) AS mean_qoe, round(avg(c.qos), 1) AS mean_qos, round(avg(c.behaviour), 1) AS mean_behaviour,
               round(sum(c.churn_p), 1) AS churn_expected
        FROM {src} WHERE {where}""", params)[0]
    m = head["measured"]
    share = head["below_65"] / m if m else None
    usages = []
    for u, col in USAGE_COL.items():
        r = reader.query(f"""SELECT count({col_c(col)}) AS measured, count_if({col_c(col)} < {T.ACTION_THRESHOLD}) AS below_65,
                                    round(avg({col_c(col)}), 1) AS mean_score FROM {src} WHERE {where}""", params)[0]
        if f.get("product") in (None, "all") or f["product"] in T.USAGES[u]["products"]:
            usages.append({"usage": u, **r})
    usages.sort(key=lambda x: -(x["below_65"] or 0))
    verdicts = reader.query(f"""SELECT coalesce(c.verdict, 'none') AS verdict, count(*) AS n FROM {src}
                                WHERE {where} AND c.state = 'measured' AND c.global < {T.ACTION_THRESHOLD} GROUP BY 1 ORDER BY 2 DESC""", params)

    hist = zone_history(reader, level, zone_id, f.get("product") or "all")
    cur_month = int(SNAPSHOT_PERIOD.replace("-", ""))
    cur = next((h for h in hist if h["month"] == cur_month), None)
    prev = next((h for h in reversed(hist) if h["month"] < cur_month), None)
    trend = None
    if cur and prev and cur["mean_partial"] is not None and prev["mean_partial"] is not None:
        trend = {"metric": "partial score (behaviour + QoS)", "current": cur["mean_partial"], "previous": prev["mean_partial"],
                 "delta": round(cur["mean_partial"] - prev["mean_partial"], 1), "previous_period": str(prev["month"]),
                 "share_below_65_current": cur["share_below_65_partial"], "share_below_65_previous": prev["share_below_65_partial"]}

    network = _zone_network_detail(reader, level, zone_id, f)
    worst_sites = []
    if level in ("governorate", "delegation", "national"):
        sub = {**f, "gov": zone_id} if level == "governorate" else f
        sites = list_zones(reader, "site", zone_id if level == "delegation" else None, "qoe", sub)
        worst_sites = [z for z in sites if (z["measured"] or 0) >= 10][:8]
    panel = {
        "level": level, "zone_id": zone_id, "zone_name": zone_name(level, zone_id, reader),
        "parent_id": zone_parent(level, zone_id, reader) if level != "national" else None,
        "period": {"type": f.get("period_type") or "month", "value": f.get("period") or SNAPSHOT_PERIOD, "note": SNAPSHOT_NOTE},
        "customers_evaluated": m, "customers_impacted": head["below_65"], "customers": head["customers"],
        "share_below_65": round(share, 4) if share is not None else None, "bucket": T.bucket(share, m),
        "mean_score": head["mean_score"], "coverage": round(m / head["customers"], 3) if head["customers"] else None,
        "parts": {"qoe": head["mean_qoe"], "qos": head["mean_qos"], "behaviour": head["mean_behaviour"]},
        "churn_expected": head["churn_expected"],
        "trend": trend, "usages": usages, "verdicts": verdicts,
        "degraded_kpis": network["degraded_families"], "probable_cause": network["probable_cause"],
        "recurrence": network["recurrence"], "network": network,
        "worst_sites": worst_sites,
        "source": {"tables": ["customer_scores", "dim_site", "qos_site_day", "qos_site_week", "agg_zone_month"],
                   "filters": {k: v for k, v in f.items() if v not in (None, "", "all")}},
    }
    panel["why_critical"] = why_critical(panel)
    return panel


def _zone_network_detail(reader: TableReader, level: str, zone_id: str, f: dict) -> dict:
    """Family notes, probable cause and recurrence of the zone's sites over the last 30 KPI days."""
    if not reader.has("qos_site_day"):
        return {"degraded_families": [], "probable_cause": None, "recurrence": None}
    cond, params = ("TRUE", [])
    if level == "site":
        cond, params = "q.site_code = ?", [zone_id]
    elif level in ("governorate", "delegation"):
        cond, params = f"s.{'gov_id' if level == 'governorate' else 'deleg_id'} = ?", [zone_id]
    fam = reader.query(f"""
        SELECT round(avg(availability), 1) AS availability, round(avg(saturation), 1) AS saturation, round(avg(coverage), 1) AS coverage,
               round(avg(qos), 1) AS qos, count(DISTINCT q.site_code) AS sites, mode(probable_cause) FILTER (WHERE probable_cause <> 'none') AS cause,
               sum(incident_minutes) AS incident_minutes, count_if(q.qos < 65) AS site_days_below_65, count(*) AS site_days
        FROM qos_site_day q JOIN dim_site s USING (site_code)
        WHERE {cond} AND q.date >= (SELECT max(date) FROM qos_site_day) - INTERVAL 29 DAY""", params)[0]
    rec = reader.query(f"""
        WITH w AS (SELECT q.*, row_number() OVER (PARTITION BY q.site_code ORDER BY week_start DESC) AS r
                   FROM qos_site_week q JOIN dim_site s USING (site_code) WHERE {cond})
        SELECT count_if(degraded) AS degraded_site_weeks, count(*) AS site_weeks,
               count(DISTINCT site_code) FILTER (WHERE degraded) AS sites_with_degraded_week
        FROM w WHERE r <= 4""", params)[0]
    families = [{"family": k, "note": fam[k]} for k in ("availability", "saturation", "coverage") if fam[k] is not None]
    families.sort(key=lambda x: x["note"])
    degraded = [x for x in families if x["note"] < 80]
    weeks = (rec["degraded_site_weeks"] or 0)
    rec_out = {"degraded_site_weeks": weeks, "site_weeks": rec["site_weeks"], "sites_with_degraded_week": rec["sites_with_degraded_week"],
               "label": f"{weeks} degraded site-weeks of {rec['site_weeks']} (last 4 weeks)"} if rec["site_weeks"] else None
    if level == "site" and rec["site_weeks"]:
        rec_out["label"] = f"{weeks} weeks of {rec['site_weeks']}"
    return {"families": families, "degraded_families": degraded, "probable_cause": fam["cause"] or "none",
            "qos_30d": fam["qos"], "sites": fam["sites"], "incident_minutes_30d": fam["incident_minutes"],
            "site_days_below_65": fam["site_days_below_65"], "site_days": fam["site_days"], "recurrence": rec_out,
            "period": "last 30 KPI days"}


def why_critical(p: dict) -> list[str]:
    """Port of the reference ``buildWhyCritical``: short, factual bullets built only from panel figures."""
    out = []
    if p["share_below_65"] is not None:
        out.append(f"{round(p['share_below_65'] * 100)} % of measured customers are below 65 ({p['customers_impacted']:,} of {p['customers_evaluated']:,}).")
    if p["usages"]:
        u = max(p["usages"], key=lambda x: x["below_65"] or 0)
        if u["below_65"]:
            out.append(f"Worst usage: {T.USAGES.get(u['usage'], {}).get('label', u['usage'])} ({u['below_65']:,} customers below 65, mean {u['mean_score']}/100).")
    if p["degraded_kpis"]:
        out.append("Degraded network families: " + ", ".join(f"{d['family']} {d['note']}/100" for d in p["degraded_kpis"]) + ".")
    if p["probable_cause"] and p["probable_cause"] != "none":
        out.append(f"Probable network cause: {p['probable_cause']} (most frequent over the last 30 KPI days).")
    if p["recurrence"] and p["recurrence"]["degraded_site_weeks"]:
        out.append(f"Recurrence: {p['recurrence']['label']}.")
    if p["trend"] and abs(p["trend"]["delta"]) >= 1:
        word = "down" if p["trend"]["delta"] < 0 else "up"
        out.append(f"Partial score {word} {abs(p['trend']['delta'])} pts against {p['trend']['previous_period']}.")
    if p["verdicts"]:
        top = p["verdicts"][0]
        if top["verdict"] != "none":
            out.append(f"Most frequent probable verdict among customers below 65: {top['verdict']} ({top['n']:,}).")
    if p["coverage"] is not None and p["coverage"] < 0.5:
        out.append(f"Low coverage: only {round(p['coverage'] * 100)} % of customers have a measured score.")
    return out


def site_customers(reader: TableReader, site_code: str, f: dict, limit: int = 200, offset: int = 0) -> dict:
    where, params = customer_filters(f)
    rows = reader.query(f"""
        SELECT c.customer_ref, c.product, c.offer_name, c.value_segment, c.state, c.global, c.grid_label, c.qoe, c.qos, c.behaviour,
               c.churn_p, c.verdict, c.priority_tnd
        FROM {scores_source(reader)} c LEFT JOIN dim_site s ON s.site_code = c.site_code
        WHERE {where} AND (c.site_code = ? OR c.msisdn IN (SELECT msisdn FROM customer_cells WHERE site_code = ?))
        ORDER BY c.priority_tnd DESC NULLS LAST, c.global ASC NULLS LAST LIMIT ? OFFSET ?""",
        params + [site_code, site_code, limit, offset])
    total = reader.scalar(f"""SELECT count(*) FROM {scores_source(reader)} c LEFT JOIN dim_site s ON s.site_code = c.site_code
        WHERE {where} AND (c.site_code = ? OR c.msisdn IN (SELECT msisdn FROM customer_cells WHERE site_code = ?))""",
        params + [site_code, site_code])
    return {"site_code": site_code, "total": total, "rows": rows, "rule": "Ranked by customer priority (TND), then by global score"}


def site_detail(reader: TableReader, site_code: str, f: dict) -> dict:
    site = reader.query("SELECT * FROM dim_site WHERE site_code = ?", [site_code])
    if not site:
        raise KeyError(site_code)
    panel = zone_panel(reader, "site", site_code, f)
    days = reader.query("""SELECT date, qos, availability, saturation, coverage, probable_cause, incident_minutes
                           FROM qos_site_day WHERE site_code = ? ORDER BY date DESC LIMIT 60""", [site_code])
    pri = reader.query("SELECT * FROM priority_sites WHERE site_code = ?", [site_code]) if reader.has("priority_sites") else []
    cells = reader.query("SELECT techno, count(*) AS cells FROM dim_cell WHERE site_code = ? GROUP BY 1 ORDER BY 1", [site_code])
    return {**panel, "site": site[0], "qos_days": days, "priority": pri[0] if pri else None, "cells": cells}
