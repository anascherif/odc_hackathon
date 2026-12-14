"""Read-only access to the precomputed tables, for the agent's tools.

Every figure the agent can say comes from one of these functions. They return small dictionaries
(never raw rows of a big table) and never return the `msisdn` hash: customers are named by `customer_ref`.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import duckdb

DATA = Path(os.environ.get("NV_DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
MARTS = DATA / "marts"


def con() -> duckdb.DuckDBPyConnection:
    c = duckdb.connect()
    c.execute("SET threads=2")
    return c


def t(name: str) -> str:
    return f"'{MARTS / (name + '.parquet')}'"


def rows(sql: str, params: list | None = None) -> list[dict]:
    cur = con().execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def r1(x, nd: int = 1):
    return None if x is None else round(float(x), nd)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


@lru_cache
def _zones() -> list[dict]:
    return rows(f"SELECT DISTINCT level, zone_id, zone_name FROM {t('agg_zone')} WHERE level <> 'site'")


def resolve_zone(name: str) -> dict | None:
    """Find a governorate, a delegation, a site code or 'national' from free text."""
    key = norm(name)
    if key in ("", "national", "tunisia", "tunisie", "country", "all"):
        return {"level": "national", "zone_id": "TN", "zone_name": "Tunisia"}
    if re.fullmatch(r"z\d{2} \d{4}", key):
        code = key.upper().replace(" ", "_")
        hit = rows(f"SELECT zone_id FROM {t('agg_zone')} WHERE level = 'site' AND zone_id = ? LIMIT 1", [code])
        return {"level": "site", "zone_id": code, "zone_name": code} if hit else None
    names = {norm(z["zone_name"]): z for z in sorted(_zones(), key=lambda z: z["level"] != "governorate", reverse=True)}
    if key in names:
        return names[key]
    close = difflib.get_close_matches(key, list(names), n=1, cutoff=0.75)
    return names[close[0]] if close else None


def zone_summary(zone: dict, product: str = "all") -> dict | None:
    z = rows(f"SELECT * FROM {t('agg_zone')} WHERE level = ? AND zone_id = ? AND product = ?", [zone["level"], zone["zone_id"], product])
    if not z:
        return None
    z = z[0]
    return {
        "zone": z["zone_name"], "level": z["level"], "product": product,
        "customers_in_base": z["customers"], "customers_measured": z["measured"],
        "customers_below_65": z["below_65"], "share_below_65_pct": r1(100 * z["share_below_65"]) if z["share_below_65"] is not None else None,
        "map_colour": {"lt10": "green", "10_20": "yellow", "20_35": "orange", "ge35": "red", "not_evaluated": "grey (not evaluated)"}.get(z["bucket"]),
        "mean_global_score": r1(z["mean_score"]),
        "mean_qoe": r1(z["mean_qoe"]), "mean_qos": r1(z["mean_qos"]), "mean_behaviour": r1(z["mean_behaviour"]),
        "qoe_measured": z["qoe_measured"], "qoe_below_65": z["qoe_below_65"],
        "qoe_share_below_65_pct": r1(100 * z["qoe_share_below_65"]) if z["qoe_share_below_65"] is not None else None,
        "qoe_by_usage": {"data": r1(z["mean_qoe_data"]), "video": r1(z["mean_qoe_video"]), "voice": r1(z["mean_qoe_voice"]), "maxbox_access": r1(z["mean_qoe_access"])},
        "probable_verdicts_for_bad_qoe": {"network": z["verdict_network"], "device": z["verdict_device"],
                                          "customer_side": z["verdict_customer_side"], "undetermined": z["verdict_undetermined"]},
    }


def zone_worst_sites(zone: dict, limit: int = 5) -> list[dict]:
    where = {"national": "TRUE", "governorate": "d.gov_id = ?", "delegation": "d.deleg_id = ?", "site": "p.site_code = ?"}[zone["level"]]
    params = [] if zone["level"] == "national" else [zone["zone_id"]]
    out = rows(f"""SELECT p.site_code, d.deleg_name, p.n, p.g, p.rec, p.p, p.cause, p.qos_window, p.qoe_below_65,
                          p.verdict_network, p.verdict_customer_side, p.verdict_device, p.p_tnd
                   FROM {t('priority_sites')} p LEFT JOIN {t('dim_site')} d USING (site_code)
                   WHERE {where} ORDER BY p.p DESC NULLS LAST LIMIT {int(limit)}""", params)
    return [{"site": o["site_code"], "delegation": o["deleg_name"], "customers_below_65": o["n"], "gravity": r1(o["g"], 2),
             "recurrence": r1(o["rec"], 2), "priority_P": r1(o["p"]), "probable_network_cause": o["cause"] or "none",
             "network_score": r1(o["qos_window"]), "customers_with_bad_qoe": o["qoe_below_65"],
             "verdicts": {"network": o["verdict_network"], "customer_side": o["verdict_customer_side"], "device": o["verdict_device"]},
             "priority_tnd": r1(o["p_tnd"], 0)} for o in out]


def zone_children(zone: dict, product: str = "all", limit: int = 5) -> list[dict]:
    child = {"national": "governorate", "governorate": "delegation", "delegation": "site"}.get(zone["level"])
    if not child:
        return []
    cond = "TRUE" if zone["level"] == "national" else "parent_id = ?"
    params = [child, product] + ([] if zone["level"] == "national" else [zone["zone_id"]])
    out = rows(f"""SELECT zone_name, measured, below_65, share_below_65, bucket FROM {t('agg_zone')}
                   WHERE level = ? AND product = ? AND {cond} AND measured >= 20 ORDER BY share_below_65 DESC NULLS LAST LIMIT {int(limit)}""", params)
    return [{"zone": o["zone_name"], "measured": o["measured"], "below_65": o["below_65"],
             "share_below_65_pct": r1(100 * o["share_below_65"]), "bucket": o["bucket"]} for o in out]


FEATURE_LABELS = {
    "flag_30": "active in the last 30 days", "flag_facturation": "billed this month", "life_time": "months since activation",
    "incoming_contacts": "people who called this line", "outgoing_contacts": "people this line called", "total_contacts": "distinct call contacts",
    "total_in": "incoming call minutes", "usage_voix": "outgoing call minutes", "total_usage_data": "data volume used",
    "total_usage_data_ratio3": "data use against the last 3 months", "data_vs_max6": "data use against the best of 6 months",
    "total_recharge": "top-ups", "total_recharge_ratio3": "top-ups against the last 3 months", "revenu_total": "revenue",
    "contract_status": "contract status", "cs_suspended": "contract suspended", "suspended_months_6": "months suspended in the last 6",
    "active_months_3": "active months in the last 3", "active_months_6": "active months in the last 6", "churn_events_so_far": "earlier churn events",
    "months_since_churn": "months since the last churn event", "offer_name": "offer", "type_offre": "offer type", "prgname": "programme",
    "n_contacts": "contacts with customer care this month", "n_contacts_3": "contacts with customer care in 3 months",
    "days_since_last_contact": "days since the last contact with customer care", "site_churn_rate_now": "churn rate of customers on the same site",
    "offer_churn_rate_now": "churn rate of customers on the same offer", "total_option": "options bought", "sos_share": "share of SOS credit in top-ups",
    "months_observed": "months present in the data", "localisation": "governorate", "entity_type_name": "sales channel",
}


def customer(ref: str) -> dict | None:
    ref = ref.strip().upper()
    m = re.fullmatch(r"([CM])-?(\d{1,6})", ref)      # C- real customers, M- mock customers
    if not m:
        return None
    ref = f"{m.group(1)}-{int(m.group(2)):06d}"
    c = rows(f"""SELECT s.*, ch.churn_p, ch.at_risk, ch.churn_reasons, ch.churn_rank_pct, p.priority_tnd, p.value_month_tnd, p.value_is_assumed,
                        tr.verdict, tr.peer_qoe, tr.peers, tr.residual, tr.device_brand, tr.device_model, tr.device_effect, tr.device_flagged,
                        d.gov_name, d.deleg_name
                 FROM {t('customer_scores')} s
                 LEFT JOIN {t('churn_scores')} ch USING (msisdn) LEFT JOIN {t('priority_customers')} p USING (msisdn)
                 LEFT JOIN {t('triage')} tr USING (msisdn) LEFT JOIN {t('dim_site')} d ON d.site_code = s.site_code
                 WHERE s.customer_ref = ?""", [ref])
    if not c:
        return None
    c = c[0]
    reasons = json.loads(c["churn_reasons"]) if c.get("churn_reasons") else []
    # "the line is active" or "the box is billed" only says the customer CAN churn; it is not a reason to show
    gating = {"flag_30", "flag_facturation", "at_risk", "cs_active", "flag_30_lag1", "flag_fact_lag1"}
    reasons = [{"factor": FEATURE_LABELS.get(r["feature"], r["feature"].replace("_", " ")), "value": r["value"], "feature": r["feature"]}
               for r in reasons if r["feature"] not in gating][:3]
    return {
        "customer": ref, "product": c["product"], "offer": c["offer_name"], "lifetime_months": r1(c["life_time"], 0),
        "site": c["site_code"], "governorate": c["gov_name"], "delegation": c["deleg_name"],
        "state": c["state"], "global_score": r1(c["global"]), "grid_label": c["grid_label"],
        "parts": {"behaviour": {"score": r1(c["behaviour"]), "weight": 0.4}, "qos": {"score": r1(c["qos"]), "weight": 0.2, "source": c["qos_source"]},
                  "qoe": {"score": r1(c["qoe"]), "weight": 0.4}},
        "qoe_by_usage": {"data": r1(c["qoe_data"]), "video": r1(c["qoe_video"]), "voice": r1(c["qoe_voice"]), "maxbox_access": r1(c["qoe_access"])},
        "qoe_data_dimensions": {"throughput": r1(c["data_throughput"]), "latency": r1(c["data_latency"]),
                                "reliability": r1(c["data_reliability"]), "technology_continuity": r1(c["data_continuity"])},
        "behaviour_components": {"activity": r1(c["b_activity"]), "usage_trend": r1(c["b_usage"]), "top_up_trend": r1(c["b_recharge"]),
                                 "sos_credit": r1(c["b_sos"]), "options": r1(c["b_options"]), "complaints": r1(c["b_complaints"])},
        "contacts_last_3_months": c["contacts_3"],
        "promise_gap": None if c.get("promise_gap") is None else {
            "received_vs_reference_pct": r1(100 * c["promise_gap"], 0), "received_median_mbps": r1(c["received_median_kbps"] / 1000, 1),
            "reference_mbps": r1(c["reference_kbps"] / 1000, 1),
            "reference_meaning": "what customers on the same offer (Maxbox) or technology (mobile) typically receive; the lot has no sold speed per customer"},
        "triage": None if c["verdict"] is None else {
            "probable_verdict": c["verdict"], "own_qoe": r1(c["qoe"]), "same_cell_peers_qoe": r1(c["peer_qoe"]),
            "peers": r1(c["peers"], 0), "gap_to_peers": r1(c["residual"]), "device": f"{c['device_brand']} {c['device_model']}",
            "device_model_flagged": bool(c["device_flagged"]), "device_gap_to_peers": r1(c["device_effect"])},
        "churn": {"can_churn_next_month": bool(c["at_risk"]) if c["at_risk"] is not None else None,
                  "probability_pct": r1(100 * c["churn_p"], 2) if c["churn_p"] is not None else None,
                  "rank_percentile_in_product": r1(100 * c["churn_rank_pct"], 0) if c["churn_rank_pct"] is not None else None,
                  "top_reasons": reasons},
        "value_month_tnd": r1(c["value_month_tnd"]), "value_is_assumed": bool(c["value_is_assumed"]) if c["value_is_assumed"] is not None else None,
        "priority_tnd": r1(c["priority_tnd"]),
    }


def population(filters: dict, limit: int = 10, count_only: bool = False):
    """Customers matching filters, ranked by the displayed priority rule."""
    where, params = ["p.state IS NOT NULL"], []
    if filters.get("zone"):
        z = resolve_zone(filters["zone"])
        if z and z["level"] != "national":
            where.append({"governorate": "d.gov_id = ?", "delegation": "d.deleg_id = ?", "site": "p.site_code = ?"}[z["level"]])
            params.append(z["zone_id"])
    if filters.get("product") in ("mobile", "maxbox"):
        where.append("p.product = ?"); params.append(filters["product"])
    if filters.get("verdict"):
        where.append("p.verdict = ?"); params.append(filters["verdict"])
    if filters.get("max_score") is not None:
        where.append("p.global < ?"); params.append(float(filters["max_score"]))
    if filters.get("max_qoe") is not None:
        where.append("p.qoe < ?"); params.append(float(filters["max_qoe"]))
    if filters.get("min_churn_pct") is not None:
        where.append("p.churn_p >= ?"); params.append(float(filters["min_churn_pct"]) / 100)
    if filters.get("churn_risk") == "high":
        where.append("c.churn_rank_pct >= 0.9")
    if filters.get("value") == "high":
        where.append("p.value_month_tnd >= (SELECT quantile_cont(value_month_tnd, 0.6667) FROM " + t("priority_customers") + " q WHERE q.product = p.product)")
    if filters.get("silent_sufferers"):
        where.append("p.msisdn IN (SELECT msisdn FROM " + t("silent_sufferers") + ")")
    base = f"""FROM {t('priority_customers')} p LEFT JOIN {t('dim_site')} d USING (site_code)
               LEFT JOIN {t('churn_scores')} c USING (msisdn) WHERE {' AND '.join(where)}"""
    n = rows(f"SELECT count(*) AS n, sum(p.priority_tnd) AS tnd {base}", params)[0]
    if count_only:
        return {"customers": n["n"], "priority_tnd_total": r1(n["tnd"], 0)}
    top = rows(f"""SELECT p.customer_ref, p.product, p.offer_name, d.gov_name, p.site_code, p.global, p.qoe, p.churn_p, p.value_month_tnd, p.verdict, p.priority_tnd
                   {base} ORDER BY p.priority_tnd DESC NULLS LAST LIMIT {int(limit)}""", params)
    return {"customers": n["n"], "priority_tnd_total": r1(n["tnd"], 0),
            "top": [{"customer": o["customer_ref"], "product": o["product"], "offer": o["offer_name"], "governorate": o["gov_name"],
                     "site": o["site_code"], "global_score": r1(o["global"]), "qoe": r1(o["qoe"]),
                     "churn_probability_pct": r1(100 * o["churn_p"], 2) if o["churn_p"] is not None else None,
                     "value_month_tnd": r1(o["value_month_tnd"]), "verdict": o["verdict"], "priority_tnd": r1(o["priority_tnd"])} for o in top]}


# the model picks the name and a question can steer it: only these files, never a path
CARD_NAMES = {"churn", "forecast", "cx_kpi", "contact_reason", "typology", "segmentation"}


def model_card(name: str) -> dict | None:
    if name not in CARD_NAMES:
        return None
    f = DATA / "models" / "cards" / f"{name}.json"
    return json.loads(f.read_text()) if f.exists() else None


def job_log(name: str) -> dict | None:
    f = DATA / "logs" / f"{name}.json"
    return json.loads(f.read_text()) if f.exists() else None
