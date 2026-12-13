"""Priorities: ranked sites and customers with the displayed rule, and the recommended action (task B5).

The recommended action is a site-level port of the reference decision engine (``evaluate_cell``):
it tries the cheapest fix that works before any CAPEX, with the reference recovery rates and the
site-wide saturation guard (≥ 60 % of the cells congested on ≥ 3 days) for "add sector".
Fix costs are not in the data: they are editable inputs (``FIX_COSTS``), shown as assumptions.
"""

from __future__ import annotations

from typing import Any

from backend.deps import TableReader
from backend.services.zones import customer_filters, scores_source

# Reference recovery rates (core_rules.RECOVERY_RATES), in % of the lost experience recovered.
FIXES: dict[str, dict[str, Any]] = {
    "load_rebalancing": {"label": "Load rebalancing", "recovery_pct": 40, "capex": False, "cost_tnd": 2_000},
    "actions_on_neighbors": {"label": "Actions on neighbours", "recovery_pct": 35, "capex": False, "cost_tnd": 3_000},
    "tilt_adjustment": {"label": "Tilt adjustment", "recovery_pct": 15, "capex": False, "cost_tnd": 1_500},
    "add_band": {"label": "Add band / carrier", "recovery_pct": 50, "capex": True, "cost_tnd": 60_000},
    "new_sector": {"label": "Add sector", "recovery_pct": 85, "capex": True, "cost_tnd": 150_000},
    "check_coverage": {"label": "Check coverage / interference", "recovery_pct": 10, "capex": False, "cost_tnd": 1_000},
    "field_maintenance": {"label": "Field maintenance (availability)", "recovery_pct": None, "capex": False, "cost_tnd": 2_500},
}
SITE_RULE = "P = N × G × (1 + Rec): N customers below 65 whose most-used site it is, G their mean gravity (1 for 50–65, 2 below 50), Rec the degraded weeks among the last 4"
SITE_TND_RULE = "Σ P_customer of those customers × (1 + Rec)"
CUSTOMER_RULE = "P = value over 12 months × churn probability × (1 + gravity); gravity from QoE: 0 (≥ 80), 0.5 (65–80), 1 (50–65), 2 (< 50)"


def recommend(site: dict, kpi: dict | None, headroom_neighbours: int) -> dict:
    """Cheapest fix first. ``site`` has cause and qos_30d; ``kpi`` is the site's 30-day KPI digest."""
    cause = site.get("cause") or "none"
    k = kpi or {}
    prb, thr, cqi = k.get("prb_load"), k.get("thr_kbps"), k.get("cqi")
    ratio, congested = k.get("congested_cell_ratio") or 0, k.get("congested_cells") or 0
    reasons: list[str] = []
    if cause == "availability":
        key = "field_maintenance"
        reasons.append("availability is the weakest family (incidents, setup success, integrity)")
    elif cause == "saturation" or (prb is not None and prb >= 70):
        if prb is not None:
            reasons.append(f"PRB load {prb} % (traffic-weighted), user throughput {thr} kbps")
        if ratio >= 0.6 and congested >= 2:
            key = "new_sector"
            reasons.append(f"site-wide saturation: {congested} cells congested on ≥ 3 days ({round(ratio * 100)} % of cells)")
        elif headroom_neighbours > 0 and (prb is None or prb < 90):
            key = "load_rebalancing"
            reasons.append(f"{headroom_neighbours} nearby sites in the delegation have load headroom (PRB < 50 %)")
        else:
            key = "add_band"
            reasons.append("no neighbour with headroom: capacity must be added")
    elif cause == "coverage" or (cqi is not None and cqi < 9):
        if cqi is not None:
            reasons.append(f"mean CQI {cqi}")
        if cqi is not None and cqi < 7:
            key = "tilt_adjustment"
            reasons.append("poor radio quality: tilt first, the cheapest fix")
        elif headroom_neighbours > 0:
            key = "actions_on_neighbors"
            reasons.append("neighbour parameters (handover, power) before hardware")
        else:
            key = "check_coverage"
    else:
        key = "check_coverage"
        reasons.append("no dominant network cause: check coverage and interference")
    fix = FIXES[key]
    return {"fix": key, **fix, "reasons": reasons, "hypothesis": True}


def _headroom(reader: TableReader) -> dict[str, int]:
    if not reader.has("site_kpis_30d"):
        return {}
    rows = reader.query("""SELECT s.deleg_id, count(*) AS n FROM site_kpis_30d k JOIN dim_site s USING (site_code)
                           WHERE k.prb_load < 50 GROUP BY 1""")
    return {r["deleg_id"]: r["n"] for r in rows}


def priority_sites(reader: TableReader, f: dict, sort: str = "p", limit: int = 20, offset: int = 0) -> dict:
    if sort not in ("p", "p_tnd"):
        raise ValueError("sort must be p or p_tnd")
    cond, params = ["TRUE"], []
    if f.get("gov") and f["gov"] != "all":
        cond.append("s.gov_id = ?")
        params.append(f["gov"])
    if f.get("deleg"):
        cond.append("s.deleg_id = ?")
        params.append(f["deleg"])
    kj = "LEFT JOIN site_kpis_30d k USING (site_code)" if reader.has("site_kpis_30d") else \
         "LEFT JOIN (SELECT NULL::VARCHAR AS site_code) k USING (site_code)"
    total = reader.scalar(f"SELECT count(*) FROM priority_sites p JOIN dim_site s USING (site_code) WHERE {' AND '.join(cond)}", params)
    rows = reader.query(f"""
        SELECT p.*, s.gov_id, s.gov_name, s.deleg_id, s.deleg_name, s.ville, s.technos, k.* EXCLUDE (site_code)
        FROM priority_sites p JOIN dim_site s USING (site_code) {kj}
        WHERE {' AND '.join(cond)} ORDER BY {sort} DESC LIMIT ? OFFSET ?""", params + [limit, offset])
    head = _headroom(reader)
    out = []
    for i, r in enumerate(rows, start=offset + 1):
        kpi = {k: r.get(k) for k in ("prb_load", "thr_kbps", "cqi", "users", "congested_cell_ratio", "congested_cells", "cells")}
        own = 1 if (r.get("prb_load") or 100) < 50 else 0
        out.append({"rank": i, "site_code": r["site_code"], "gov_id": r["gov_id"], "gov_name": r["gov_name"],
                    "deleg_id": r["deleg_id"], "deleg_name": r["deleg_name"], "ville": r["ville"], "technos": r["technos"],
                    "n": r["n"], "g": r["g"], "rec": r["rec"], "p": r["p"], "p_tnd": r["p_tnd"],
                    "cause": r["cause"], "qos_30d": r["qos_30d"], "kpi": kpi,
                    "action": recommend(r, kpi, max(0, head.get(r["deleg_id"], 0) - own))})
    return {"total": total, "sort": sort, "rows": out, "rule": SITE_RULE, "rule_tnd": SITE_TND_RULE,
            "assumptions": {"fix_costs_tnd": {k: v["cost_tnd"] for k, v in FIXES.items()},
                            "note": "Fix costs are not in the data: editable assumptions. Mobile dinars are sample totals."}}


def priority_customers(reader: TableReader, f: dict, limit: int = 50, offset: int = 0) -> dict:
    where, params = customer_filters(f)
    src = f"{scores_source(reader)} c LEFT JOIN dim_site s ON s.site_code = c.site_code"
    cp = "LEFT JOIN customer_priority cp ON cp.msisdn = c.msisdn" if reader.has("customer_priority") else \
         "LEFT JOIN (SELECT NULL::VARCHAR AS msisdn, NULL::DOUBLE AS gravity, NULL::BOOLEAN AS gravity_qoe_missing) cp ON cp.msisdn = c.msisdn"
    total = reader.scalar(f"SELECT count(*) FROM {src} WHERE {where} AND c.priority_tnd > 0", params)
    rows = reader.query(f"""
        SELECT c.customer_ref, c.product, c.offer_name, c.value_segment, c.value_month, c.churn_p, c.qoe, c.global, c.grid_label,
               cp.gravity, cp.gravity_qoe_missing, c.priority_tnd, c.verdict, t.owner, t.action, s.gov_name, s.deleg_name, c.site_code
        FROM {src} {cp} LEFT JOIN triage t ON t.msisdn = c.msisdn
        WHERE {where} AND c.priority_tnd > 0 ORDER BY c.priority_tnd DESC LIMIT ? OFFSET ?""", params + [limit, offset])
    for i, r in enumerate(rows, start=offset + 1):
        r["rank"] = i
        if not r.get("action"):
            r["action"] = "Retention call with a tailored offer" if (r.get("churn_p") or 0) >= 0.3 else "Monitor"
            r["owner"] = "Customer care"
    return {"total": total, "rows": rows, "rule": CUSTOMER_RULE,
            "note": "Churn probability: model scores when the AI track has published them, else the empirical churn rate of similar customers."}
