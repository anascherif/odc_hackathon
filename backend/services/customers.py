"""Customer scorecard and target lists. The msisdn token leaves this module only in card() (T4 brief); lists never carry it."""
import json

from ..deps import available_tables, query, query_one
from .common import PRESETS, Filters, grid_label

LIST_COLUMNS = """customer_ref, product, offer_name, gouvernorat, ville, home_site, state,
    global, qoe, qos, behaviour, verdict, owner, action, churn_p, value_month, priority_tnd, is_new, segment"""

# customer_ref breaks ties: without it, LIMIT/OFFSET pages can repeat or skip customers with equal values
SORTS = {"priority": "priority_tnd DESC NULLS LAST, customer_ref", "score": "global ASC NULLS LAST, customer_ref",
         "churn": "churn_p DESC NULLS LAST, customer_ref", "value": "value_month DESC NULLS LAST, customer_ref"}

GRAVITY = [(80, 0), (65, 0.5), (50, 1), (0, 2)]


def gravity(qoe):
    if qoe is None:
        return 0
    return next(g for lim, g in GRAVITY if qoe >= lim)


def list_customers(f: Filters, sort="priority", limit=50, offset=0):
    where, params = f.where("customer_ref IS NOT NULL")
    total = query_one(f"SELECT count(*) AS n FROM customer_scores WHERE {where}", params)["n"]
    rows = query(f"""SELECT msisdn, {LIST_COLUMNS} FROM customer_scores WHERE {where}
                     ORDER BY {SORTS.get(sort, SORTS['priority'])} LIMIT ? OFFSET ?""",
                 params + [limit, offset])
    _row_history(rows)
    for r in rows:
        r["grid_label"] = grid_label(r["global"])
        r.pop("msisdn", None)
    preset = PRESETS.get(f.preset)
    return {"total": total, "rows": rows, "sort": sort,
            "rule": "P = value over 12 months × churn probability × (1 + gravity)",
            "preset": {"id": f.preset, **{k: preset[k] for k in ("name", "action")}} if preset else None}


TREND_MONTHS = [202600 + m for m in range(1, 12)]  # January to November, the months behaviour_month covers


def _row_history(rows):
    """Per row: the behaviour score month by month (the table's trend) and the customer's latest contact.
    Looked up by token inside the query only; the token itself is dropped before the rows leave the module."""
    ids = [r["msisdn"] for r in rows if r.get("msisdn")]
    trend, last = {}, {}
    if ids:
        marks = ", ".join("?" * len(ids))
        if "m_behaviour_month" in available_tables():
            for t in query(f"""SELECT msisdn, list(struct_pack(m := month, b := behaviour)) AS pts
                               FROM m_behaviour_month WHERE msisdn IN ({marks}) GROUP BY 1""", ids):
                by = {p["m"]: p["b"] for p in t["pts"]}
                trend[t["msisdn"]] = [None if by.get(m) is None else round(by[m], 1) for m in TREND_MONTHS]
        for c in query(f"""SELECT msisdn, count(*) AS n, max(creation_date) AS at, arg_max(family, creation_date) AS family
                           FROM complaints WHERE msisdn IN ({marks}) GROUP BY 1""", ids):
            last[c["msisdn"]] = c
    for r in rows:
        c = last.get(r.get("msisdn"))
        r["trend"] = trend.get(r.get("msisdn"))
        r["contacts"] = c["n"] if c else 0
        r["last_contact"] = {"date": str(c["at"])[:10], "family": c["family"]} if c else None


def _peer_mean(sql, params):
    r = query_one(sql, params)
    return {"mean_qoe": r["m"] and round(r["m"], 1), "n": r["n"]}


def card(ref):
    # A short reference (C-000183) or the lot's customer token (MSI_…). The tokens are pseudonyms given by the
    # organisers, who ask the app to show them and to open a customer view from one; they are not phone numbers.
    if ref.upper().startswith("MSI"):
        c = query_one("SELECT * FROM customer_scores WHERE msisdn = ?", [ref.strip()])
    else:
        c = query_one("SELECT * FROM customer_scores WHERE customer_ref = ?", [ref.upper()])
    if not c:
        return None
    msisdn = c.pop("msisdn")
    c["token"] = msisdn
    hist = {"msisdn": msisdn}
    _row_history([hist])
    c["trend"] = hist["trend"]
    # Churn model explanation (M2): top features pushing this customer's risk up. Not a cause.
    try:
        c["churn_reasons"] = json.loads(c.get("churn_reasons") or "[]")
    except (TypeError, ValueError):
        c["churn_reasons"] = []
    # Triage evidence: compare with peers on the same site and with the same device elsewhere
    site_peers = _peer_mean("""SELECT avg(qoe) AS m, count(*) AS n FROM customer_scores
                               WHERE home_site = ? AND msisdn <> ? AND state = 'measured'""",
                            [c["home_site"], msisdn])
    device_peers = _peer_mean("""SELECT avg(qoe) AS m, count(*) AS n FROM customer_scores
                                 WHERE device_model = ? AND home_site <> ? AND state = 'measured'""",
                              [c["device_model"], c["home_site"]])
    complaints = query("""SELECT contact_id, creation_date, family, confirmed, label_source
                          FROM complaints WHERE msisdn = ? ORDER BY creation_date DESC""", [msisdn])
    g = gravity(c["qoe"])
    return {
        **c,
        "grid_label": grid_label(c["global"]),
        "parts": [
            {"key": "behaviour", "label": "Behaviour", "weight": 0.4, "score": c["behaviour"]},
            {"key": "qos", "label": "QoS", "weight": 0.2, "score": c["qos"]},
            {"key": "qoe", "label": "QoE", "weight": 0.4, "score": c["qoe"]},
        ],
        "evidence": {
            "site_peers": site_peers,
            "device_peers": device_peers,
            "lines": _evidence_lines(c, site_peers, device_peers),
        },
        "priority": {
            "value_12m": round((c["value_month"] or 0) * 12, 0),
            "churn_p": c["churn_p"],
            "gravity": g,
            "p_tnd": c["priority_tnd"],
            "rule": "P = value over 12 months × churn probability × (1 + gravity)",
        },
        "complaints": complaints,
    }


def _evidence_lines(c, site, device):
    lines = []
    if c["qoe"] is None:
        return ["QoE not measured in the SmartCare window: no verdict."]
    if site["mean_qoe"] is not None:
        lines.append(f"Other customers on {c['home_site']}: mean QoE {site['mean_qoe']}/100 ({site['n']} customers).")
    if device["mean_qoe"] is not None:
        lines.append(f"Same device ({c['device_model']}) on other sites: mean QoE {device['mean_qoe']}/100 "
                     f"({device['n']} customers).")
    if c["qos"] is not None:
        lines.append(f"Home-site network score (QoS): {round(c['qos'], 1)}/100.")
    return lines
