"""Customers: the scorecard and the paged target list (task B3).

Customers are addressed by their pseudonymous ``customer_ref`` (C-######); msisdn never leaves
the backend. Complaint text is never read here: only family, typology and dates.
"""

from __future__ import annotations

from typing import Any

from backend import tables as T
from backend.deps import TableReader
from backend.services.zones import customer_filters, scores_source

SORTS = {
    "priority": "c.priority_tnd DESC NULLS LAST, c.global ASC NULLS LAST",
    "global": "c.global ASC NULLS LAST",
    "qoe": "c.qoe ASC NULLS LAST",
    "churn": "c.churn_p DESC NULLS LAST",
    "value": "c.value_month DESC NULLS LAST",
}
LIST_COLUMNS = """c.customer_ref, c.product, c.offer_name, c.value_segment, c.segment, c.state, c.global, c.grid_label,
    c.qoe, c.qos, c.behaviour, c.churn_p, c.value_month, c.verdict, c.priority_tnd, c.site_code, s.gov_name, s.deleg_name"""
BEHAVIOUR_PARTS = {
    "mobile": ["n_activity", "n_usage_trend", "n_topup_trend", "n_sos", "n_option", "n_complaint"],
    "maxbox": ["n_activity_billing", "n_usage_trend", "n_complaint"],
}


def _list_where(f: dict, extra: dict) -> tuple[str, list]:
    where, params = customer_filters(f)
    for key, col in (("state", "c.state"), ("verdict", "c.verdict"), ("grid", "c.grid_label"),
                     ("site", "c.site_code"), ("deleg", "s.deleg_id"), ("value_segment", "c.value_segment")):
        if extra.get(key):
            where += f" AND {col} = ?"
            params.append(extra[key])
    if extra.get("below_65"):
        where += f" AND c.state = 'measured' AND c.global < {T.ACTION_THRESHOLD}"
    if extra.get("silent"):
        where += " AND coalesce(c.complaints_3m, 0) = 0"
    return where, params


def list_customers(reader: TableReader, f: dict, extra: dict, sort: str = "priority", limit: int = 50, offset: int = 0) -> dict:
    if sort not in SORTS:
        raise ValueError(f"sort must be one of {list(SORTS)}")
    where, params = _list_where(f, extra)
    src = f"{scores_source(reader)} c LEFT JOIN dim_site s ON s.site_code = c.site_code"
    total = reader.scalar(f"SELECT count(*) FROM {src} WHERE {where}", params)
    rows = reader.query(f"SELECT {LIST_COLUMNS} FROM {src} WHERE {where} ORDER BY {SORTS[sort]} LIMIT ? OFFSET ?",
                        params + [limit, offset])
    return {"total": total, "limit": limit, "offset": offset, "sort": sort, "rows": rows,
            "rule": "P = value over 12 months × churn probability × (1 + gravity); gravity from the QoE grid" if sort == "priority" else None}


def _msisdn(reader: TableReader, ref: str) -> str | None:
    return reader.scalar("SELECT msisdn FROM customer_scores WHERE customer_ref = ?", [ref])


def scorecard(reader: TableReader, ref: str) -> dict[str, Any]:
    m = _msisdn(reader, ref)
    if m is None:
        raise KeyError(ref)
    c = reader.query(f"""SELECT c.* EXCLUDE (msisdn), s.gov_id, s.gov_name, s.deleg_id, s.deleg_name, s.ville
                         FROM {scores_source(reader)} c LEFT JOIN dim_site s ON s.site_code = c.site_code
                         WHERE c.msisdn = ?""", [m])[0]
    product = c["product"]
    beh = reader.query("SELECT * EXCLUDE (msisdn) FROM behaviour_month WHERE msisdn = ? ORDER BY month", [m]) if reader.has("behaviour_month") else []
    current = next((b for b in reversed(beh) if b["month"] == 202611), None)
    parts = []
    if current:
        for col in BEHAVIOUR_PARTS.get(product, []):
            v = current.get(col)
            parts.append({"component": col.removeprefix("n_"), "class": None if v is None else float(v)})
    history = []
    if reader.has("customer_history"):
        history = reader.query("""SELECT month, contract_status, offer_name, round(revenu_total, 2) AS revenue, round(total_recharge, 2) AS recharge,
                                         round(total_usage_data, 1) AS data_usage, round(usage_voix, 1) AS voice_usage, total_option, total_sos
                                  FROM customer_history WHERE msisdn = ? ORDER BY month""", [m])
    beh_by_month = {b["month"]: b["behaviour"] for b in beh}
    for h in history:
        h["behaviour"] = beh_by_month.get(h["month"])
    complaints = []
    if reader.has("complaints"):
        complaints = reader.query("""SELECT day, month, family, typologie, category, label_source, plusieurs_lignes
                                     FROM complaints WHERE msisdn = ? ORDER BY day DESC LIMIT 30""", [m])
    triage = reader.query("SELECT * EXCLUDE (msisdn) FROM triage WHERE msisdn = ?", [m]) if reader.has("triage") else []
    cells = []
    if reader.has("customer_cells"):
        cells = reader.query("""
            SELECT cc.site_code, round(sum(cc.usage_share), 3) AS share, sum(cc.n_events) AS events, any_value(s.ville) AS ville,
                   (SELECT round(avg(qos), 1) FROM qos_site_day q WHERE q.site_code = cc.site_code AND q.date >= DATE '2026-11-22') AS site_qos
            FROM customer_cells cc LEFT JOIN dim_site s ON s.site_code = cc.site_code
            WHERE cc.msisdn = ? AND cc.site_code IS NOT NULL GROUP BY 1 ORDER BY share DESC LIMIT 5""", [m])
    usages = [{"usage": u, "label": T.USAGES[u]["label"], "proxy": T.USAGES[u]["proxy"], "score": c.get(f"qoe_{u}")}
              for u in T.USAGES if product in T.USAGES[u]["products"]]
    dims = {
        "data": {"throughput": c.get("data_throughput"), "latency": c.get("data_latency"), "reliability": c.get("data_reliability"),
                 "continuity": c.get("data_continuity"), "latency_source": c.get("lat_source")},
        "voice": {"setup_success": c.get("voice_setup"), "setup_delay": c.get("voice_delay"), "no_drop": c.get("voice_drop")},
        "access": {"availability": c.get("access_availability"), "stability": c.get("access_stability")},
    }
    return {
        "customer_ref": ref, "product": product, "offer_name": c.get("offer_name"), "type_offre": c.get("type_offre"),
        "life_time": c.get("life_time"), "is_new": c.get("is_new"), "value_segment": c.get("value_segment"),
        "segment": c.get("segment"), "value_month": c.get("value_month"), "value_source": c.get("value_source"),
        "zone": {k: c.get(k) for k in ("site_code", "site_source", "ville", "gov_id", "gov_name", "deleg_id", "deleg_name")},
        "score": {"state": c["state"], "global": c["global"], "partial_score": c["partial_score"], "grid_label": c["grid_label"],
                  "coverage": c["coverage"], "qoe": c["qoe"], "qos": c["qos"], "qos_source": c.get("qos_source"),
                  "behaviour": c["behaviour"], "weights": {"behaviour": 0.4, "qos": 0.2, "qoe": 0.4}},
        "usages": usages, "dimensions": dims, "behaviour_components": parts,
        "evidence": {"data_sessions": c.get("data_sessions"), "video_sessions": c.get("video_sessions"), "calls": c.get("calls"),
                     "mean_thr_kbps": c.get("mean_thr_kbps"), "promise_gap": c.get("promise_gap")},
        "churn": {"p": c.get("churn_p"), "source": c.get("churn_source"), "top_reasons": c.get("churn_top_reasons")},
        "priority": {"tnd": c.get("priority_tnd"), "rule": "value over 12 months × churn probability × (1 + gravity)"},
        "triage": triage[0] if triage else None,
        "complaints": complaints, "complaints_3m": c.get("complaints_3m"),
        "history": history, "cells": cells,
        "period": {"bss": "2026-11", "smartcare_window": "2026-11-22 → 2026-12-10"},
    }
