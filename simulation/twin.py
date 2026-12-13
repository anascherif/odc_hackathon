"""Digital twin: a fix on a site → network KPIs → customer scores, with ranges.

Chain (plan idea 1):
  1. kpi_site gives the busy-hour state of the site (PRB load, CQI, throughput, users).
  2. simulator.run_fix applies the fix physics and the Orange recovery envelope.
  3. The site health gain moves QoS and, through a transfer coefficient, QoE
     of the customers whose probable verdict is "network". Device and
     customer-side verdicts get no gain: a radio fix does not repair a phone.
  4. Customers below 65, customers helped and value protected are given low /
     mid / high, from the fix's recovery spread (config/fix_catalog.yaml).

TRANSFER is a placeholder until the KPI → QoE model (task M7) is trained.
"""
from backend.deps import config, query, query_one

from . import simulator as sim

TRANSFER = 1.1          # QoE points per site-health point (assumption until M7)
WORKS_SHARE = 0.5       # a fix "works" if it lifts half the network-impacted customers above 65
WEIGHTS = {"behaviour": 0.4, "qos": 0.2, "qoe": 0.4}


def _site(site_code):
    return query_one("""SELECT k.*, d.gouvernorat, d.ville, d.deleg_id
                        FROM kpi_site k LEFT JOIN dim_site d USING (site_code)
                        WHERE k.site_code = ?""", [site_code])


def _neighbour_load(site):
    r = query_one("""SELECT avg(k.prb_load) AS load, count(*) AS n FROM kpi_site k JOIN dim_site d USING (site_code)
                     WHERE d.deleg_id = ? AND k.site_code <> ?""", [site["deleg_id"], site["site_code"]])
    return (r["load"], r["n"]) if r and r["n"] else (None, 0)


def _customers(site_code):
    return query("""SELECT customer_ref, verdict, qoe, qos, behaviour, global, value_month, churn_p
                    FROM customer_scores WHERE home_site = ? AND state = 'measured'""", [site_code])


def _state(site):
    return {"load": site["prb_load"], "cqi": site["cqi"], "throughput": site["throughput_kbps"],
            "active_users": float(site["active_users"])}


def _fmt(state):
    return {"prb_load": round(state["load"], 1), "cqi": round(state["cqi"], 1),
            "throughput_mbps": round(state["throughput"] / 1000, 1),
            "active_users": round(state.get("active_users", 0)),
            "health": round(sim.compute_health(state["load"], state["cqi"]), 1),
            "issue": sim.classify_issue(state["load"], state["cqi"])}


def can_simulate(site, fix_id, n_neighbours):
    blocked, warnings = [], []
    if site is None:
        blocked.append("No network KPIs for this site.")
        return blocked, warnings
    if not 0 <= site["prb_load"] <= 100:
        blocked.append("PRB load outside [0, 100].")
    if fix_id in ("load_rebalancing", "neighbor_optimization") and n_neighbours < 1:
        warnings.append("No neighbour site in the delegation: generic redistribution used, lower confidence.")
    if site["prb_load"] < 50 and site["cqi"] > 10:
        warnings.append("The site is healthy (load < 50 %, CQI > 10): little to gain from a network fix.")
    return blocked, warnings


def plausibility(fix_id, before, after):
    reasons = []
    if abs(after["throughput_mbps"] - before["throughput_mbps"]) > 80:
        reasons.append("Throughput change above 80 Mbps is improbable.")
    if abs(before["prb_load"] - after["prb_load"]) > 70:
        reasons.append("PRB change above 70 points is improbable.")
    if fix_id == "add_band" and after["throughput_mbps"] < before["throughput_mbps"]:
        reasons.append("Adding a band should not lower throughput.")
    if fix_id == "add_sector" and after["prb_load"] > before["prb_load"]:
        reasons.append("Adding a sector should not raise the load.")
    return {"valid": not reasons, "score": max(0, 100 - 25 * len(reasons)), "reasons": reasons}


def _impact(customers, health_gain, factor):
    """Customers below 65 and value protected after the fix, for one point of the range."""
    below, helped, value = 0, 0, 0.0
    for c in customers:
        g = c["global"]
        if c["verdict"] == "network" and health_gain > 0:
            qos = min(100, c["qos"] + health_gain * factor)
            qoe = min(100, c["qoe"] + TRANSFER * health_gain * factor)
            g = WEIGHTS["behaviour"] * c["behaviour"] + WEIGHTS["qos"] * qos + WEIGHTS["qoe"] * qoe
        if g < 65:
            below += 1
        elif c["global"] < 65:
            helped += 1
            value += c["value_month"] * 12 * c["churn_p"]
    return below, helped, value


def simulate(site_code, fix_id, cost_tnd=None):
    fixes = {f["id"]: f for f in config("fix_catalog")["fixes"]}
    if fix_id not in fixes:
        raise ValueError(f"Unknown fix {fix_id}")
    fix = fixes[fix_id]
    site = _site(site_code)
    neighbour_load, n_neighbours = _neighbour_load(site) if site else (None, 0)
    blocked, warnings = can_simulate(site, fix_id, n_neighbours)
    base = {"site": site_code, "fix": {k: fix[k] for k in ("id", "name", "description", "capex", "cause", "recovery", "spread")},
            "label": "Simulation, hypothesis", "blocked": blocked, "warnings": warnings}
    if blocked:
        return base

    state = _state(site)
    after_state, confidence = sim.run_fix(fix_id, state, {"tilt": site["tilt"], "band": site["band"]},
                                          fix["recovery"], neighbour_load)
    before, after = _fmt(state), _fmt(after_state)
    gain = after["health"] - before["health"]

    customers = _customers(site_code)
    network_below = sum(1 for c in customers if c["verdict"] == "network" and c["global"] < 65)
    below_now = sum(1 for c in customers if c["global"] < 65)
    lo_f = max(0.0, (fix["recovery"] - fix["spread"]) / fix["recovery"])
    hi_f = (fix["recovery"] + fix["spread"]) / fix["recovery"]
    rng = {k: _impact(customers, gain, f) for k, f in (("low", lo_f), ("mid", 1.0), ("high", hi_f))}

    cost = float(cost_tnd) if cost_tnd is not None else float(fix["cost_tnd"])
    value = {k: round(v[2]) for k, v in rng.items()}
    payback = {k: (round(cost / (value[k] / 12), 1) if value[k] > 0 else None) for k in value}
    return {
        **base,
        "confidence": round(confidence, 2),
        "network": {"before": before, "after": after, "health_gain": round(gain, 1),
                    "band": sim.band_params(site["band"])["name"], "tilt": site["tilt"],
                    "neighbour_load": neighbour_load and round(neighbour_load, 1)},
        "customers": {
            "measured": len(customers), "below_65_now": below_now, "network_below_65": network_below,
            # pessimistic end of the range = smallest gain = most customers still below 65
            "below_65_after": {"low": rng["high"][0], "mid": rng["mid"][0], "high": rng["low"][0]},
            "helped": {"low": rng["low"][1], "mid": rng["mid"][1], "high": rng["high"][1]},
        },
        "value_protected_tnd": value,
        "cost_tnd": cost, "cost_is_assumption": True,
        "payback_months": {"low": payback["high"], "mid": payback["mid"], "high": payback["low"]},
        "plausibility": plausibility(fix_id, before, after),
        "assumptions": [f"QoE gain = {TRANSFER} × site health gain (placeholder until the KPI → QoE model).",
                        "Only customers with a probable network verdict gain; device and customer-side verdicts do not.",
                        "Value protected = 12 months of value × churn probability of the customers lifted above 65.",
                        f"Range from the fix recovery {fix['recovery']:.0%} ± {fix['spread']:.0%}."],
    }


def plan(site_code):
    """All five fixes for a site, and the cheapest one that works."""
    results = [simulate(site_code, f["id"]) for f in config("fix_catalog")["fixes"]]
    ok = [r for r in results if not r["blocked"]]
    recommended, reason = None, None
    if ok:
        target = ok[0]["customers"]["network_below_65"]
        if target == 0:
            reason = "No customer below 65 has a probable network verdict here: a network fix would not help."
        else:
            works = [r for r in ok if r["customers"]["helped"]["mid"] >= WORKS_SHARE * target]
            if works:
                best = min(works, key=lambda r: r["cost_tnd"])
                reason = f"Cheapest fix that lifts at least half of the {target} network-impacted customers above 65."
            else:
                best = max(ok, key=lambda r: (r["customers"]["helped"]["mid"], -r["cost_tnd"]))
                reason = "No fix lifts half of the network-impacted customers; this one helps the most."
            recommended = best["fix"]["id"]
    return {"site": site_code, "recommended": recommended, "reason": reason, "fixes": results}
