"""The agent's typed tools. Each returns {"result", "proof", and optionally "ui_actions", "pending_action"}.

- Explain tools read precomputed tables.
- Act tools never change anything: they return a `ui_actions` list the screen applies, or a
  `pending_action` the user must approve.
- `proof` says where each figure comes from: table, filters, formula, period.
"""
from __future__ import annotations

import logging

from . import data

log = logging.getLogger("netvision")

PERIOD = "SmartCare window (12 Nov to 10 Dec 2026); behaviour as of November 2026"
RULE_CUSTOMER = "P_customer = value over 12 months x churn probability x (1 + gravity)"
RULE_SITE = "P_site = N x G x (1 + Rec)"
VERDICT_ACTION = {
    "network": ("Radio team", "curative fix on the site, simulated in the digital twin"),
    "device": ("Commercial", "device or box replacement offer, configuration help"),
    "customer_side": ("Customer care", "call back, adapted top-up or plan offer, Maxbox diagnostic visit"),
    "undetermined": (None, "none proposed: not enough peers to compare with"),
}


def _pct(x) -> str:
    return "not measured" if x is None else f"{x} %"


def _proof(table: str, filters: dict, formula: str) -> dict:
    return {"table": table, "filters": filters, "formula": formula, "period": PERIOD}


def explain_zone(zone: str, product: str = "all") -> dict:
    z = data.resolve_zone(zone)
    if not z:
        return {"error": f"zone '{zone}' not found"}
    s = data.zone_summary(z, product)
    if not s:
        return {"error": f"no data for {z['zone_name']} / {product}"}
    v = s["probable_verdicts_for_bad_qoe"]
    sites = data.zone_worst_sites(z, 5)
    say = (f"{s['zone']} is {s['map_colour']} on the map: {s['customers_below_65']} of {s['customers_measured']} measured customers "
           f"({_pct(s['share_below_65_pct'])}) have a global score below 65. Mean scores: QoE {s['mean_qoe']}, network (QoS) {s['mean_qos']}, "
           f"behaviour {s['mean_behaviour']}. Among customers with a bad QoE, the probable origin is the network for {v['network']}, "
           f"the customer side for {v['customer_side']}, the device for {v['device']}, and undetermined for {v['undetermined']}."
           + (f" The first site to look at is {sites[0]['site']} (probable network cause: {sites[0]['probable_network_cause']})." if sites else ""))
    return {
        "say": say,
        "result": {**s, "worst_sub_zones": data.zone_children(z, product), "worst_sites": sites,
                   "note": "map colour = share of measured customers with a global score below 65; buckets <10, 10-20, 20-35, >=35 %"},
        "proof": _proof("agg_zone, priority_sites", {"zone": s["zone"], "level": s["level"], "product": product},
                        "global = 0.4 behaviour + 0.2 QoS + 0.4 QoE; share_below_65 = customers below 65 / measured customers"),
        "ui_actions": [{"type": "map_navigate", "level": z["level"], "id": z["zone_id"]}, {"type": "open_panel", "panel": "zone", "id": z["zone_id"]}],
    }


def explain_score(customer: str) -> dict:
    c = data.customer(customer)
    if not c:
        return {"error": f"customer '{customer}' not found"}
    keep = {k: c[k] for k in ("customer", "product", "offer", "site", "governorate", "state", "global_score", "grid_label", "parts",
                              "qoe_by_usage", "qoe_data_dimensions", "behaviour_components", "contacts_last_3_months", "promise_gap")}
    p = c["parts"]
    if c["state"] == "measured":
        low = min(("behaviour", "qos", "qoe"), key=lambda k: p[k]["score"])
        say = (f"Customer {c['customer']} ({c['product']}, {c['governorate']}) has a global score of {c['global_score']}/100 ({c['grid_label']}). "
               f"It is 0.4 x behaviour ({p['behaviour']['score']}) + 0.2 x QoS ({p['qos']['score']}) + 0.4 x QoE ({p['qoe']['score']}). "
               f"The lowest part is {low} at {p[low]['score']}.")
    elif c["state"] == "partial":
        say = (f"Customer {c['customer']} has a partial score of {c['global_score']}/100: QoE is not measured (no SmartCare sessions), "
               f"so only behaviour ({p['behaviour']['score']}) and QoS ({p['qos']['score']}) are used, and the customer is left out of averages.")
    else:
        say = f"Customer {c['customer']} is not evaluated: the data needed for the three scores is missing (behaviour {p['behaviour']['score']}, QoS {p['qos']['score']}, QoE {p['qoe']['score']})."
    return {"say": say, "result": keep,
            "proof": _proof("customer_scores", {"customer": c["customer"]}, "global = 0.4 x behaviour + 0.2 x QoS + 0.4 x QoE; note = 100 x (good + 0.5 x degraded) / eligible"),
            "ui_actions": [{"type": "open_panel", "panel": "customer", "id": c["customer"]}]}


def explain_churn(customer: str) -> dict:
    c = data.customer(customer)
    if not c:
        return {"error": f"customer '{customer}' not found"}
    card = data.model_card("churn") or {}
    line = "mobile" if c["product"] == "mobile" else "maxbox"
    test = (card.get("lines", {}).get(line, {}).get("backtest_B_label_oct", {}))
    ch = c["churn"]
    if ch["probability_pct"] is None:
        say = f"No churn risk is available for customer {c['customer']}: they have no row in the last BSS month."
    elif not ch["can_churn_next_month"]:
        say = (f"Customer {c['customer']} cannot churn next month by the organisers' definition: the line is already inactive (mobile) or not billed (Maxbox). "
               "This is a win-back case, not a retention case.")
    else:
        why = "; ".join(f"{r['factor']} ({r['value']})" for r in ch["top_reasons"][:3]) or "no single dominant factor"
        say = (f"Customer {c['customer']} has a {ch['probability_pct']} % probability of churning in December 2026, higher than "
               f"{ch['rank_percentile_in_product']:.0f} % of {c['product']} customers. Factors most associated with this risk: {why}. "
               f"On its test month (October) the model's average precision was {data.r1(test.get('average_precision'), 3)}.")
    return {"say": say, "result": {"customer": c["customer"], "product": c["product"], "churn": c["churn"], "global_score": c["global_score"],
                       "qoe": c["parts"]["qoe"]["score"], "value_month_tnd": c["value_month_tnd"], "value_is_assumed": c["value_is_assumed"],
                       "definition": "mobile: line inactive that month; Maxbox: box suspended that month",
                       "model_test_period": {"month": "October 2026", "average_precision": data.r1(test.get("average_precision"), 3),
                                             "lift_in_top_10_pct": data.r1(test.get("lift_top10"), 1)},
                       "wording": "reasons are associations found by the model, not causes"},
            "proof": _proof("churn_scores", {"customer": c["customer"]}, "LightGBM probability for December 2026; reasons = largest positive contributions"),
            "ui_actions": [{"type": "open_panel", "panel": "customer", "id": c["customer"]}]}


def diagnose_customer(customer: str) -> dict:
    c = data.customer(customer)
    if not c:
        return {"error": f"customer '{customer}' not found"}
    if c["triage"] is None:
        why = "QoE is not measured" if c["parts"]["qoe"]["score"] is None else "QoE is 65 or above, so no triage is needed"
        return {"say": f"No triage for customer {c['customer']}: {why} (QoE {c['parts']['qoe']['score']}).",
                "result": {"customer": c["customer"], "qoe": c["parts"]["qoe"]["score"], "triage": None, "why": why},
                "proof": _proof("triage", {"customer": c["customer"]}, "triage applies to customers with QoE below 65")}
    owner, action = VERDICT_ACTION[c["triage"]["probable_verdict"]]
    tg = c["triage"]
    say = (f"Customer {c['customer']}: the probable origin of the bad experience is {tg['probable_verdict'].replace('_', ' ')}. "
           f"Own QoE {tg['own_qoe']}, other customers on the same cells {tg['same_cell_peers_qoe']} (about {tg['peers']:.0f} peers), "
           f"network score where the customer connects {c['parts']['qos']['score']}. Device: {tg['device']}"
           + (", a model flagged as doing worse than same-cell peers" if tg["device_model_flagged"] else "") + ". "
           + (f"Owner: {owner}. Recommended action: {action}." if owner else "No action proposed: too few peers to compare with."))
    return {"say": say, "result": {"customer": c["customer"], "site": c["site"], **c["triage"], "network_score_where_used": c["parts"]["qos"]["score"],
                       "owner": owner, "recommended_action": action, "wording": "the verdict is probable, not certain"},
            "proof": _proof("triage, device_effects", {"customer": c["customer"]},
                            "gap = own QoE - QoE of other customers on the same cells; network if peers are bad or the network score is low; device if the model is flagged across many sites"),
            "ui_actions": [{"type": "open_panel", "panel": "customer", "id": c["customer"]}]}


def get_network_cause(site: str) -> dict:
    z = data.resolve_zone(site)
    if not z or z["level"] != "site":
        return {"error": f"site '{site}' not found (expected a code such as Z55_0134)"}
    s = data.zone_worst_sites(z, 1)
    days = data.rows(f"""SELECT probable_cause, count(*) AS days, round(avg(qos), 1) AS qos, round(avg(availability), 1) AS availability,
                                round(avg(saturation), 1) AS saturation, round(avg(coverage), 1) AS coverage, sum(incident_min) AS incident_min
                         FROM {data.t('qos_site_day')} WHERE site_code = ? AND date >= DATE '2026-11-12' GROUP BY 1 ORDER BY 2 DESC""", [z["zone_id"]])
    kpis = data.rows(f"SELECT degraded_kpis, count(*) AS days FROM {data.t('qos_site_day')} WHERE site_code = ? AND date >= DATE '2026-11-12' AND degraded_kpis IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 3", [z["zone_id"]])
    return {"result": {"site": z["zone_id"], "summary": s[0] if s else None, "days_by_probable_cause": days, "most_frequent_degraded_kpis": kpis},
            "proof": _proof("qos_site_day", {"site": z["zone_id"], "from": "2026-11-12"}, "QoS = 0.40 availability + 0.35 saturation + 0.25 coverage; cause = lowest family under 80"),
            "ui_actions": [{"type": "map_navigate", "level": "site", "id": z["zone_id"]}, {"type": "open_panel", "panel": "site", "id": z["zone_id"]}]}


def compare(zone_a: str, zone_b: str, product: str = "all") -> dict:
    za, zb = data.resolve_zone(zone_a), data.resolve_zone(zone_b)
    if not za or not zb:
        return {"error": f"zone not found: {zone_a if not za else zone_b}"}
    a, b = data.zone_summary(za, product), data.zone_summary(zb, product)
    say = (f"{a['zone']}: {_pct(a['share_below_65_pct'])} of measured customers below 65 ({a['map_colour']}), mean QoE {a['mean_qoe']}, network score {a['mean_qos']}. "
           f"{b['zone']}: {_pct(b['share_below_65_pct'])} below 65 ({b['map_colour']}), mean QoE {b['mean_qoe']}, network score {b['mean_qos']}.")
    return {"say": say, "result": {"a": a, "b": b,
                       "note": "one period is available for QoE (the SmartCare window), so two zones can be compared, not two months of QoE"},
            "proof": _proof("agg_zone", {"zones": [za["zone_name"], zb["zone_name"]], "product": product}, "same formulas for both zones"),
            "ui_actions": [{"type": "compare", "a": za["zone_id"], "b": zb["zone_id"]}]}


def rank_sites(zone: str = "national", limit: int = 10) -> dict:
    z = data.resolve_zone(zone)
    if not z:
        return {"error": f"zone '{zone}' not found"}
    sites = data.zone_worst_sites(z, min(int(limit), 20))
    say = f"Sites to fix first in {z['zone_name']}, by {RULE_SITE}: " + "; ".join(
        f"{x['site']} ({x['customers_below_65']} customers below 65, probable cause {x['probable_network_cause']})" for x in sites[:5]) + "."
    return {"say": say, "result": {"zone": z["zone_name"], "rule": RULE_SITE, "sites": sites},
            "proof": _proof("priority_sites", {"zone": z["zone_name"]}, "N = measured customers below 65; G = mean gravity (1 for 50-65, 2 below 50); Rec = degraded weeks in the last 4 / 4"),
            "ui_actions": [{"type": "open_panel", "panel": "priorities", "id": z["zone_id"]}]}


def rank_customers(zone: str = "national", product: str = "", verdict: str = "", max_qoe: float | None = None,
                   value: str = "", churn_risk: str = "", silent_sufferers: bool = False, limit: int = 10) -> dict:
    f = {"zone": zone, "product": product, "verdict": verdict, "max_qoe": max_qoe, "value": value, "churn_risk": churn_risk, "silent_sufferers": silent_sufferers}
    f = {k: v for k, v in f.items() if v not in ("", None, False)}
    return {"result": {"rule": RULE_CUSTOMER, **data.population(f, min(int(limit), 20))},
            "proof": _proof("priority_customers", f, "gravity from QoE: 0 (>=80), 0.5 (65-80), 1 (50-65), 2 (<50); Maxbox value uses an assumed price"),
            "ui_actions": [{"type": "set_filters", "filters": f}, {"type": "open_panel", "panel": "customers"}]}


def export_population(zone: str = "national", product: str = "", verdict: str = "", max_qoe: float | None = None,
                      value: str = "", churn_risk: str = "", silent_sufferers: bool = False) -> dict:
    f = {"zone": zone, "product": product, "verdict": verdict, "max_qoe": max_qoe, "value": value, "churn_risk": churn_risk, "silent_sufferers": silent_sufferers}
    f = {k: v for k, v in f.items() if v not in ("", None, False)}
    n = data.population(f, count_only=True)
    return {"say": f"The export is ready for your approval: {n['customers']} customers match the filters {f}. Nothing is exported until you approve.",
            "result": {"status": "waiting for the user's approval", "customers_to_export": n["customers"], "filters": f,
                       "columns": ["customer_ref", "product", "offer", "governorate", "site", "global", "qoe", "churn probability", "value", "verdict", "priority_tnd"]},
            "proof": _proof("priority_customers", f, "same filters as the customer list"),
            "ui_actions": [{"type": "set_filters", "filters": f}],
            "pending_action": {"type": "export", "filters": f, "preview": {"rows": n["customers"]}}}


def create_action(site: str, fix: str = "", note: str = "") -> dict:
    z = data.resolve_zone(site)
    if not z or z["level"] != "site":
        return {"error": f"site '{site}' not found"}
    s = data.zone_worst_sites(z, 1)
    cause = s[0]["probable_network_cause"] if s else "none"
    default = {"saturation": "load rebalancing", "coverage": "neighbour optimisation", "availability": "site maintenance check"}.get(cause, "diagnostic visit")
    preview = {"site": z["zone_id"], "fix": fix or default, "probable_cause": cause, "customers_below_65": s[0]["customers_below_65"] if s else None,
               "owner": "Radio team", "status_after_approval": "to validate", "note": note}
    return {"say": f"A curative action is ready for your approval: {preview['fix']} on site {preview['site']} (probable cause: {cause}). After approval it enters the plan as 'to validate'.",
            "result": {"status": "waiting for the user's approval", **preview},
            "proof": _proof("priority_sites", {"site": z["zone_id"]}, "action proposed from the probable network cause; a person validates"),
            "pending_action": {"type": "create_action", "preview": preview}}


ZONE_METRICS = {   # metric -> (column of agg_zone, worst is the highest value?, unit, plain name)
    "share_below_65": ("100 * share_below_65", True, "%", "share of measured customers with a global score below 65"),
    "qoe_share_below_65": ("100 * qoe_share_below_65", True, "%", "share of measured customers with a QoE below 65"),
    "customers_below_65": ("below_65", True, "customers", "measured customers with a global score below 65"),
    "mean_score": ("mean_score", False, "/100", "mean global score"),
    "mean_qoe": ("mean_qoe", False, "/100", "mean QoE"),
    "mean_qos": ("mean_qos", False, "/100", "mean network score"),
}


def rank_zones(metric: str = "share_below_65", level: str = "governorate", product: str = "all", limit: int = 5,
               order: str = "worst", parent: str = "") -> dict:
    """Zones of one level ranked by a metric, worst first by default. One call answers 'which zone is worst / best'."""
    if metric not in ZONE_METRICS:
        return {"error": f"unknown metric '{metric}'. Available: {list(ZONE_METRICS)}"}
    if level not in ("governorate", "delegation", "site"):
        return {"error": "level must be governorate, delegation or site"}
    col, worst_is_high, unit, plain = ZONE_METRICS[metric]
    product = product if product in ("mobile", "maxbox") else "all"
    best = order.lower() in ("best", "top", "asc_bad")
    direction = "DESC" if (worst_is_high != best) else "ASC"
    where, params = ["level = ?", "product = ?", "measured >= 20"], [level, product]
    scope = "Tunisia"
    if parent:
        pz = data.resolve_zone(parent)
        if pz and pz["level"] != "national":
            scope = pz["zone_name"]
            if level == "delegation" and pz["level"] == "governorate":
                where.append("parent_id = ?"); params.append(pz["zone_id"])
            elif level == "site":
                key = "gov_id" if pz["level"] == "governorate" else "deleg_id"
                where.append(f"zone_id IN (SELECT site_code FROM {data.t('dim_site')} WHERE {key} = ?)"); params.append(pz["zone_id"])
    n = min(max(int(limit), 1), 24)
    out = data.rows(f"""SELECT zone_id, zone_name, measured, below_65, {col} AS value, bucket FROM {data.t('agg_zone')}
                        WHERE {' AND '.join(where)} AND {col} IS NOT NULL ORDER BY value {direction}, measured DESC LIMIT {n}""", params)
    if not out:
        return {"error": f"no {level} with at least 20 measured customers in {scope}"}
    colour = {"lt10": "green", "10_20": "yellow", "20_35": "orange", "ge35": "red"}
    zones = [{"rank": i + 1, "zone": o["zone_name"], "value": data.r1(o["value"]), "unit": unit, "measured_customers": o["measured"],
              "customers_below_65": o["below_65"], "map_colour": colour.get(o["bucket"], "grey")} for i, o in enumerate(out)]
    word = "best" if best else "worst"
    say = (f"By {plain}, the {word} {level} in {scope} is {zones[0]['zone']} at {zones[0]['value']} {unit} "
           f"({zones[0]['customers_below_65']} of {zones[0]['measured_customers']} measured customers below 65; {zones[0]['map_colour']} on the map)."
           + (" Next: " + ", ".join(f"{z['zone']} ({z['value']} {unit})" for z in zones[1:4]) + "." if len(zones) > 1 else "")
           + " Only zones with at least 20 measured customers are ranked.")
    return {"say": say, "result": {"metric": metric, "meaning": plain, "level": level, "scope": scope, "product": product, "order": word, "zones": zones},
            "proof": _proof("agg_zone", {"level": level, "product": product, "scope": scope, "min_measured": 20}, f"zones ordered by {plain}; aggregate of customer_scores, measured customers only"),
            "ui_actions": [{"type": "map_navigate", "level": level, "id": out[0]["zone_id"]}]}


def get_forecast(zone: str = "national") -> dict:
    """Network-score forecast for the next 4 weeks: for a site, its range; for a zone, the sites whose low range goes under 65."""
    z = data.resolve_zone(zone)
    if not z:
        return {"error": f"zone '{zone}' not found"}
    card = data.model_card("forecast") or {}
    quality = {str(k): {"mean_error_points": data.r1(v["mae_model"], 2), "error_of_same_weekday_reference": data.r1(v["mae_same_weekday_last_known_week"], 2),
                        "share_of_real_values_inside_the_range_pct": data.r1(100 * v["share_inside_p10_p90"])} for k, v in (card.get("by_lead_days") or {}).items()}
    period = f"{card.get('forecast_from')} to {card.get('forecast_to')}"
    if z["level"] == "site":
        f = data.rows(f"""SELECT min(p10) AS low, avg(p50) AS mid, max(p90) AS high, sum(at_risk) AS days_at_risk, count(*) AS days
                          FROM {data.t('forecast_site_day')} WHERE site_code = ?""", [z["zone_id"]])[0]
        if not f["days"]:
            return {"error": f"no forecast for site {z['zone_id']}"}
        say = (f"Forecast for site {z['zone_id']}, {period}: network score around {data.r1(f['mid'])}, with a range from {data.r1(f['low'])} to {data.r1(f['high'])}. "
               f"{int(f['days_at_risk'])} of {f['days']} days have a low range under 65. This is a forecast, not a certainty: on its 8 test weeks the model's mean error was "
               f"{quality.get('7', {}).get('mean_error_points')} points one week ahead and {quality.get('28', {}).get('mean_error_points')} points four weeks ahead.")
        res = {"site": z["zone_id"], "period": period, "expected_score": data.r1(f["mid"]), "range_low": data.r1(f["low"]), "range_high": data.r1(f["high"]),
               "days_with_low_range_under_65": int(f["days_at_risk"]), "days": f["days"], "test_period_quality_by_lead_days": quality}
    else:
        where = {"national": "TRUE", "governorate": "d.gov_id = ?", "delegation": "d.deleg_id = ?"}[z["level"]]
        params = [] if z["level"] == "national" else [z["zone_id"]]
        agg = data.rows(f"""SELECT count(DISTINCT f.site_code) AS sites, count(DISTINCT f.site_code) FILTER (f.at_risk = 1) AS sites_at_risk, avg(f.p50) AS mid
                            FROM {data.t('forecast_site_day')} f LEFT JOIN {data.t('dim_site')} d USING (site_code) WHERE {where}""", params)[0]
        top = data.rows(f"""SELECT f.site_code, d.deleg_name, min(f.p10) AS low, avg(f.p50) AS mid, sum(f.at_risk) AS days_at_risk
                            FROM {data.t('forecast_site_day')} f LEFT JOIN {data.t('dim_site')} d USING (site_code) WHERE {where}
                            GROUP BY 1, 2 ORDER BY low ASC LIMIT 5""", params)
        sites = [{"site": t_["site_code"], "delegation": t_["deleg_name"], "range_low": data.r1(t_["low"]), "expected_score": data.r1(t_["mid"]),
                  "days_with_low_range_under_65": int(t_["days_at_risk"])} for t_ in top]
        say = (f"Forecast for {z['zone_name']}, {period}: mean network score around {data.r1(agg['mid'])}; {agg['sites_at_risk']} of {agg['sites']} sites have at least one day "
               f"whose low range goes under 65. The weakest: " + ", ".join(f"{x['site']} (low range {x['range_low']})" for x in sites[:3])
               + f". A forecast, not a certainty: mean error on the test weeks was {quality.get('7', {}).get('mean_error_points')} to {quality.get('28', {}).get('mean_error_points')} points, "
               f"and {quality.get('28', {}).get('share_of_real_values_inside_the_range_pct')} % of real values fell inside the range.")
        res = {"zone": z["zone_name"], "period": period, "mean_expected_score": data.r1(agg["mid"]), "sites": agg["sites"],
               "sites_with_a_day_at_risk": agg["sites_at_risk"], "weakest_sites": sites, "test_period_quality_by_lead_days": quality}
    return {"say": say, "result": res,
            "proof": _proof("forecast_site_day, model card forecast", {"zone": z["zone_name"]}, "quantile model (P10, P50, P90) on site history, users, incidents and calendar; tested on the last 8 weeks"),
            "ui_actions": [{"type": "map_navigate", "level": z["level"], "id": z["zone_id"]}, {"type": "set_filters", "filters": {"layer": "forecast"}}]}


def simulate_fix(site: str = "", zone: str = "", fix: str = "") -> dict:
    """Digital twin: effect of a fix on a site, as a range. If no site is given, the first-priority site of the zone is used."""
    from simulation import twin_cells as twin  # the app keeps this per-cell engine in twin_cells.py
    if not site:
        z = data.resolve_zone(zone or "national")
        if not z:
            return {"error": f"zone '{zone}' not found"}
        top = data.zone_worst_sites(z, 1)
        if not top:
            return {"error": f"no site to simulate in {z['zone_name']}"}
        site = top[0]["site"]
    z = data.resolve_zone(site)
    if not z or z["level"] != "site":
        return {"error": f"site '{site}' not found"}
    summary = data.zone_worst_sites(z, 1)
    cause = summary[0]["probable_network_cause"] if summary else "none"
    if not fix:
        fix = {"saturation": "load_rebalancing", "coverage": "neighbour_optimisation"}.get(cause, "load_rebalancing")
    r = twin.simulate(z["zone_id"], fix)
    if "error" in r:
        return r
    b, a = r["before"], r["after"]
    v = b["unhappy_by_probable_verdict"]
    say = (f"Simulation, hypothesis. {r['fix_label']} on site {r['site']} (probable cause: {cause}): the network score would go from "
           f"{b['network_score']['qos']} to between {a['network_score_range'][0]} and {a['network_score_range'][1]}. "
           f"It would help {r['customers_helped_range'][0]} to {r['customers_helped_range'][1]} of the {r['of_unhappy_customers']} customers with a QoE below 65, "
           f"and bring {r['customers_brought_above_65_range'][0]} to {r['customers_brought_above_65_range'][1]} of them above 65. "
           f"{v.get('customer_side', 0) + v.get('device', 0)} of the unhappy customers have a probable customer-side or device problem, which a network fix does not solve. "
           f"Assumed cost of the fix: {r['fix_cost_tnd']:.0f} TND. Churn avoided is not estimated"
           + (f", and neither is the {round(100 * r['not_estimated']['share_of_site_sessions_on_5g'])} % of this site's sessions that are on 5G." if r["not_estimated"]["share_of_site_sessions_on_5g"] >= 0.05 else "."))
    return {"say": say, "result": {**r, "available_fixes": [f["fix"] for f in twin.fixes()]},
            "proof": _proof("kpi daily (4G), transfer model, customer_scores, triage", {"site": r["site"], "fix": fix},
                            "fix -> KPIs (reference recovery rate) -> QoS (engine thresholds) -> QoE (transfer model, 4G sessions) -> customers; range = half to full recovery rate"),
            "ui_actions": [{"type": "map_navigate", "level": "site", "id": r["site"]}, {"type": "open_panel", "panel": "twin", "id": r["site"], "fix": fix}]}


def map_navigate(zone: str) -> dict:
    z = data.resolve_zone(zone)
    if not z:
        return {"error": f"zone '{zone}' not found"}
    return {"result": {"moved_to": z["zone_name"], "level": z["level"]}, "proof": None,
            "ui_actions": [{"type": "map_navigate", "level": z["level"], "id": z["zone_id"]}]}


def set_filters(product: str = "", usage: str = "", layer: str = "") -> dict:
    f = {k: v for k, v in {"product": product, "usage": usage, "layer": layer}.items() if v}
    return {"result": {"filters_set": f}, "proof": None, "ui_actions": [{"type": "set_filters", "filters": f}]}


def query_metric(metric: str, zone: str = "national", product: str = "all", month: str = "") -> dict:
    """One figure with its proof. Metrics: customers_below_65, share_below_65, mean_qoe, mean_qos, silent_sufferers, expected_churners, value_at_churn_risk."""
    z = data.resolve_zone(zone)
    if not z:
        return {"error": f"zone '{zone}' not found"}
    s = data.zone_summary(z, product) or {}
    simple = {"customers_below_65": "customers_below_65", "share_below_65": "share_below_65_pct", "mean_qoe": "mean_qoe", "mean_qos": "mean_qos",
              "customers_measured": "customers_measured", "qoe_below_65": "qoe_below_65"}
    if metric in simple:
        return {"result": {"metric": metric, "zone": s.get("zone"), "product": product, "value": s.get(simple[metric]), "measured_customers": s.get("customers_measured")},
                "proof": _proof("agg_zone", {"zone": s.get("zone"), "product": product}, "aggregate of customer_scores, measured customers only")}
    f = {"zone": zone, **({"product": product} if product in ("mobile", "maxbox") else {})}
    if metric == "silent_sufferers":
        where = {"national": "TRUE", "governorate": "d.gov_id = ?", "delegation": "d.deleg_id = ?", "site": "s.site_code = ?"}[z["level"]]
        params = [] if z["level"] == "national" else [z["zone_id"]]
        by = data.rows(f"""SELECT s.product, count(*) AS n, sum(12 * s.value_month_tnd * s.churn_p) AS tnd
                           FROM {data.t('silent_sufferers')} s LEFT JOIN {data.t('dim_site')} d USING (site_code) WHERE {where} GROUP BY 1 ORDER BY 1""", params)
        if product in ("mobile", "maxbox"):
            by = [b for b in by if b["product"] == product]
        total, tnd = sum(b["n"] for b in by), sum(b["tnd"] or 0 for b in by)
        res = {"metric": metric, "zone": z["zone_name"], "silent_sufferers": total, "value_at_churn_risk_tnd_per_year": data.r1(tnd, 0),
               "by_product": {b["product"]: {"customers": b["n"], "value_at_churn_risk_tnd_per_year": data.r1(b["tnd"], 0)} for b in by},
               "definition": "QoE below 65, no contact in the last 3 months, churn risk in the top third of the product line"}
        say = (f"{total} silent sufferers in {z['zone_name']}: customers with a QoE below 65 who did not contact us in 3 months and whose churn risk is in the top third. "
               + ", ".join(f"{b['n']} on {b['product']}" for b in by)
               + f". Value at churn risk: about {tnd:.0f} TND per year (Maxbox value uses an assumed price; mobile is a sample).")
        return {"say": say, "result": res,
                "proof": _proof("silent_sufferers", f, "QoE below 65, no contact in 3 months, churn risk in the top third of the product line"),
                "ui_actions": [{"type": "set_filters", "filters": {"layer": "silent_sufferers"}}]}
    if metric in ("expected_churners", "value_at_churn_risk"):
        where = {"national": "TRUE", "governorate": "d.gov_id = ?", "delegation": "d.deleg_id = ?", "site": "p.site_code = ?"}[z["level"]]
        params = [] if z["level"] == "national" else [z["zone_id"]]
        prod = " AND p.product = ?" if product in ("mobile", "maxbox") else ""
        params += [product] if prod else []
        o = data.rows(f"""SELECT sum(p.churn_p) AS churners, sum(12 * p.value_month_tnd * p.churn_p) AS tnd, count(*) AS customers,
                                 sqrt(sum(p.churn_p * (1 - p.churn_p))) AS sd
                          FROM {data.t('priority_customers')} p LEFT JOIN {data.t('dim_site')} d USING (site_code) WHERE {where}{prod}""", params)[0]
        card = data.model_card("churn") or {}
        ap = (card.get("backtest_B_both_lines") or {}).get("average_precision")
        res = {"metric": metric, "zone": z["zone_name"], "product": product,
               "forecast_exists_only_for": "December 2026 (the month after the last data); no forecast exists for any later month",
               "customers": o["customers"], "is_a_forecast": True,
               "model_average_precision_on_test_month_october": data.r1(ap, 3),
               "caution": "a forecast, not a certainty; mobile is a sample of customers; Maxbox value uses an assumed price"}
        asked = (month or "").strip().lower()
        other_month = bool(asked) and not any(k in asked for k in ("2026-12", "12/2026", "dec"))
        lead = "No forecast exists for the month you asked about; the only forecast is for December 2026. " if other_month else ""
        if metric == "expected_churners":
            lo, hi = data.r1(o["churners"] - 1.645 * o["sd"], 0), data.r1(o["churners"] + 1.645 * o["sd"], 0)
            res.update({"expected": data.r1(o["churners"], 0), "range_low": lo, "range_high": hi, "unit": "customers",
                        "range_meaning": "90 % range if the probabilities are well calibrated"})
            say = (f"{lead}For December 2026 the model expects between {lo:.0f} and {hi:.0f} churning customers in {z['zone_name']} "
                   f"(among {o['customers']} customers in the data; mobile is a sample). This is a forecast, not a certainty: "
                   f"on its test month (October) the model's average precision was {data.r1(ap, 3)}.")
        else:
            res.update({"value_tnd_per_year": data.r1(o["tnd"], 0)})
            say = (f"{lead}Value at churn risk in {z['zone_name']} for December 2026: about {data.r1(o['tnd'], 0):.0f} TND per year "
                   f"(a forecast; Maxbox value uses an assumed price; mobile is a sample).")
        res["forecast_exists_for_the_month_asked"] = not other_month
        return {"say": say, "result": res,
                "proof": _proof("priority_customers, churn_scores", {"zone": z["zone_name"], "product": product}, "sum of churn probabilities; value = 12 x monthly value x probability")}
    return {"error": f"unknown metric '{metric}'"}


def data_quality() -> dict:
    out = {}
    for job in ("extract_small_tables", "extract_userplane_mobile", "extract_userplane_maxbox", "extract_voice", "geo", "dims", "qoe_counts", "customer_scores"):
        log = data.job_log(job)
        if log:
            out[job] = {k: v for k, v in log.items() if k in ("rows", "customers", "methods", "sites", "data_customers", "voice_customers", "by_product_state", "customers_by_product", "first", "last")}
    return {"result": out, "proof": _proof("job logs", {}, "counts written by each pipeline job")}


def get_model_card(model: str) -> dict:
    card = data.model_card(model)
    if not card:
        return {"error": f"no card for '{model}'. Available: churn, contact_reason, typology, segmentation"}
    slim = {k: v for k, v in card.items() if k not in ("features", "params")}
    return {"result": slim, "proof": _proof(f"model card {model}", {}, "written by the training job")}


TOOLS = {
    "explain_zone": (explain_zone, "Why a governorate, delegation, site or the country has its colour: customers below 65, scores, worst sub-zones and sites, verdict split.",
                     {"zone": ("string", "Zone name, site code or 'national'", True), "product": ("string", "all, mobile or maxbox", False)}),
    "explain_score": (explain_score, "Decompose one customer's global score into behaviour, QoS and QoE with their weights and dimensions.",
                      {"customer": ("string", "Customer reference such as C-048213", True)}),
    "explain_churn": (explain_churn, "Churn probability of one customer for next month, with the reasons variable by variable and the model's test-period score.",
                      {"customer": ("string", "Customer reference", True)}),
    "diagnose_customer": (diagnose_customer, "Probable origin of one customer's bad experience: network, device or customer side, with evidence and owner.",
                          {"customer": ("string", "Customer reference", True)}),
    "get_network_cause": (get_network_cause, "Probable network cause of a site: availability, saturation or coverage, with degraded KPIs.",
                          {"site": ("string", "Site code such as Z55_0134", True)}),
    "compare": (compare, "Two zones side by side.", {"zone_a": ("string", "First zone", True), "zone_b": ("string", "Second zone", True), "product": ("string", "all, mobile or maxbox", False)}),
    "rank_zones": (rank_zones, "Which governorate, delegation or site is worst or best: ranks all zones of one level by a metric in ONE call. Use this for any 'which zone has the highest / lowest ...' question. Metrics: share_below_65, qoe_share_below_65, customers_below_65, mean_score, mean_qoe, mean_qos.",
                   {"metric": ("string", "Metric name (default share_below_65)", False), "level": ("string", "governorate, delegation or site", False),
                    "product": ("string", "all, mobile or maxbox", False), "limit": ("integer", "How many (max 24)", False),
                    "order": ("string", "'worst' (default) or 'best'", False), "parent": ("string", "Restrict to a governorate or delegation", False)}),
    "get_forecast": (get_forecast, "Network-score forecast for the next 4 weeks, as a range, for a site or a zone, with the model's test-period error.",
                     {"zone": ("string", "Site code, zone name or 'national'", False)}),
    "rank_sites": (rank_sites, "Sites to fix first in a zone, by the displayed rule P = N x G x (1 + Rec).",
                   {"zone": ("string", "Zone name or 'national'", False), "limit": ("integer", "How many (max 20)", False)}),
    "rank_customers": (rank_customers, "Customers to treat first, by the displayed rule in dinars, with optional filters.",
                       {"zone": ("string", "Zone name", False), "product": ("string", "mobile or maxbox", False),
                        "verdict": ("string", "network, device, customer_side or undetermined", False), "max_qoe": ("number", "Only QoE below this", False),
                        "value": ("string", "'high' for the top third by value", False), "churn_risk": ("string", "'high' for the top 10 % by churn risk", False),
                        "silent_sufferers": ("boolean", "Only silent sufferers", False), "limit": ("integer", "How many (max 20)", False)}),
    "export_population": (export_population, "Prepare a CSV export of customers matching filters. Returns a preview; the user must approve.",
                          {"zone": ("string", "Zone name", False), "product": ("string", "mobile or maxbox", False), "verdict": ("string", "Verdict filter", False),
                           "max_qoe": ("number", "Only QoE below this", False), "value": ("string", "'high'", False), "churn_risk": ("string", "'high'", False),
                           "silent_sufferers": ("boolean", "Only silent sufferers", False)}),
    "create_action": (create_action, "Prepare a curative action for a site. Returns a preview; the user must approve.",
                      {"site": ("string", "Site code", True), "fix": ("string", "Fix name", False), "note": ("string", "Free note", False)}),
    "simulate_fix": (simulate_fix, "Digital twin: simulate a fix on a site and get, as a range, the new network score, the customers helped and those brought above 65. Give a site code, or a zone to use its first-priority site.",
                     {"site": ("string", "Site code such as Z55_0055", False), "zone": ("string", "Zone whose worst site to use", False),
                      "fix": ("string", "load_rebalancing, neighbour_optimisation, tilt, add_band or add_sector", False)}),
    "map_navigate": (map_navigate, "Move the map to a zone or site.", {"zone": ("string", "Zone name or site code", True)}),
    "set_filters": (set_filters, "Set the screen's filters.", {"product": ("string", "mobile or maxbox", False), "usage": ("string", "data, video, voice or access", False),
                                                                "layer": ("string", "qoe, qos, churn, complaints or technologies", False)}),
    "query_metric": (query_metric, "One figure with its proof: customers_below_65, share_below_65, mean_qoe, mean_qos, customers_measured, qoe_below_65, silent_sufferers, expected_churners, value_at_churn_risk.",
                     {"metric": ("string", "Metric name", True), "zone": ("string", "Zone name or 'national'", False), "product": ("string", "all, mobile or maxbox", False),
                      "month": ("string", "For forecasts: the month the user asked about, as YYYY-MM", False)}),
    "data_quality": (data_quality, "Volumes, join results and coverage of the data behind the scores.", {}),
    "get_model_card": (get_model_card, "Split dates and test-period performance of a model: churn, contact_reason, typology, segmentation.",
                       {"model": ("string", "Model name", True)}),
}


def spec(name: str) -> dict:
    """JSON schema of one tool, in the shape both LLM providers accept."""
    _, desc, params = TOOLS[name]
    return {"name": name, "description": desc,
            "schema": {"type": "object", "properties": {k: {"type": t, "description": d} for k, (t, d, _) in params.items()},
                       "required": [k for k, (_, _, req) in params.items() if req]}}


def call(name: str, args: dict) -> dict:
    if name not in TOOLS:
        return {"error": f"unknown tool {name}"}
    fn, _, params = TOOLS[name]
    clean = {k: v for k, v in (args or {}).items() if k in params and v not in (None, "")}
    try:
        return fn(**clean)
    except Exception as exc:  # a tool failure is reported to the model, never hidden
        # the trace goes to the browser and the message can hold server paths: the text stays in the log
        log.exception("agent tool %s failed", name)
        return {"error": f"{name} failed ({type(exc).__name__}); details are in the server log"}
