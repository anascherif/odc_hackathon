"""Network physics of the digital twin.

Ported from the NetVision cockpit simulator (odc-tsyP/simulation/simulator.py):
the same 3GPP CQI table, band parameters, health score and fix scenarios. The
difference is the input: the cell state is passed in (from kpi_site) instead of
being read from runtime slice files.
"""
from typing import Any, Dict, List, Optional, Tuple

PHYSICAL_LIMITS = {
    "CQI_MIN": 1, "CQI_MAX": 15,
    "PRB_LOAD_MIN": 0.0, "PRB_LOAD_MAX": 100.0,
    "TILT_MIN": 0, "TILT_MAX": 15,
    "HEALTH_MIN": 0, "HEALTH_MAX": 100,
}

CQI_SPECTRAL_EFFICIENCY = {
    1: 0.1523, 2: 0.2344, 3: 0.3770, 4: 0.6016, 5: 0.8770,
    6: 1.1758, 7: 1.4766, 8: 1.9141, 9: 2.4063, 10: 2.7305,
    11: 3.3223, 12: 3.9023, 13: 4.5234, 14: 5.1152, 15: 5.5547,
}

BAND_PARAMETERS = {
    1: {"name": "L2100", "bw_mhz": 20, "max_prb": 100, "capacity_mbps": 150},
    3: {"name": "L1800", "bw_mhz": 20, "max_prb": 100, "capacity_mbps": 150},
    7: {"name": "L2600", "bw_mhz": 20, "max_prb": 100, "capacity_mbps": 200},
    20: {"name": "L800", "bw_mhz": 10, "max_prb": 50, "capacity_mbps": 75},
    38: {"name": "TDD2600", "bw_mhz": 20, "max_prb": 100, "capacity_mbps": 150},
    40: {"name": "TDD2300", "bw_mhz": 20, "max_prb": 100, "capacity_mbps": 140},
    41: {"name": "TDD2500", "bw_mhz": 20, "max_prb": 100, "capacity_mbps": 150},
    8: {"name": "L900", "bw_mhz": 10, "max_prb": 50, "capacity_mbps": 75},  # bands seen in dim_cell
    42: {"name": "TDD3500", "bw_mhz": 20, "max_prb": 100, "capacity_mbps": 150},
}
DEFAULT_BAND_PARAMS = {"name": "Unknown", "bw_mhz": 10, "max_prb": 50, "capacity_mbps": 100}


def clamp(val, lo, hi):
    if val is None:
        return lo
    return max(lo, min(hi, float(val)))


def clamp_cqi(cqi):
    return clamp(cqi, PHYSICAL_LIMITS["CQI_MIN"], PHYSICAL_LIMITS["CQI_MAX"])


def clamp_load(load):
    return clamp(load, PHYSICAL_LIMITS["PRB_LOAD_MIN"], PHYSICAL_LIMITS["PRB_LOAD_MAX"])


def clamp_throughput(tp):
    return max(0.0, float(tp)) if tp else 0.0


def clamp_users(users):
    return max(0.0, float(users)) if users is not None else 0.0


def clamp_tilt(tilt):
    return clamp(tilt, PHYSICAL_LIMITS["TILT_MIN"], PHYSICAL_LIMITS["TILT_MAX"])


def band_params(band) -> Dict[str, Any]:
    try:
        return BAND_PARAMETERS.get(int(band), DEFAULT_BAND_PARAMS)
    except (TypeError, ValueError):
        return DEFAULT_BAND_PARAMS


def cqi_to_se(cqi):
    return CQI_SPECTRAL_EFFICIENCY.get(int(clamp_cqi(round(cqi))), 1.0)


def throughput_from_cqi(cqi, band, load_pct):
    """Throughput = BW × SE × overhead × load efficiency, capped at band capacity (kbps)."""
    p = band_params(band)
    load_eff = 1.0 - (load_pct / 100) * 0.15 if load_pct > 50 else 1.0
    kbps = p["bw_mhz"] * 1e6 * cqi_to_se(cqi) * 0.75 * load_eff / 1000
    return clamp_throughput(min(kbps, p["capacity_mbps"] * 1000))


def compute_health(load, cqi):
    """Cell health 0–100: exponential penalty for load, threshold penalty for CQI."""
    load = clamp_load(load if load is not None else 0)
    cqi = clamp_cqi(cqi if cqi is not None else 10)
    if load >= 90:
        load_penalty = 50 + (load - 90) * 2
    elif load >= 70:
        load_penalty = 20 + (load - 70) * 1.5
    else:
        load_penalty = load * 0.2
    cqi_penalty = 40 if cqi < 5 else 25 if cqi < 7 else 10 if cqi < 9 else 0
    return clamp(100 - load_penalty - cqi_penalty, 0, 100)


def classify_issue(load, cqi):
    load = clamp_load(load if load is not None else 0)
    cqi = clamp_cqi(cqi if cqi is not None else 10)
    if load >= 90 and cqi < 7:
        return "Critical congestion"
    if load >= 85:
        return "Capacity issue"
    if load >= 70:
        return "Congestion"
    if cqi < 5:
        return "Coverage hole"
    if cqi < 7:
        return "Quality degradation"
    return "Normal"


# ---------- fix scenarios (unchanged physics) ----------

def apply_tilt(state, params, info) -> Tuple[Dict[str, float], float]:
    current = info.get("tilt", 4)
    new_tilt = clamp_tilt(current + float(params.get("degrees", 2)))
    delta = new_tilt - current
    if abs(delta) < 0.5:
        return dict(state), 0.3
    load, cqi = state["load"], state["cqi"]
    if delta > 0:  # downtilt: edge users handed off, better SINR for the rest
        new_load = clamp_load(load - load * 0.04 * delta)
        new_cqi = clamp_cqi(cqi + 0.3 * delta * (1 - load / 200))
        conf = 0.65
    else:
        new_load = clamp_load(load + abs(delta) * 3)
        new_cqi = clamp_cqi(cqi - abs(delta) * 0.25)
        conf = 0.55
    return {**state, "load": new_load, "cqi": new_cqi,
            "throughput": throughput_from_cqi(new_cqi, info.get("band", 3), new_load)}, conf


def apply_add_carrier(state, params, info) -> Tuple[Dict[str, float], float]:
    cur, new = band_params(info.get("band", 3)), band_params(params.get("band") or (7 if info.get("band") != 7 else 3))
    total = cur["capacity_mbps"] + new["capacity_mbps"] * 0.85
    new_load = clamp_load(state["load"] * cur["capacity_mbps"] / total * 1.1)
    new_cqi = clamp_cqi(state["cqi"] + 0.3 + (0.2 if new["bw_mhz"] >= 15 else 0))
    mult = min(1.4 + new["capacity_mbps"] / cur["capacity_mbps"] * 0.3, 1.8)
    return {**state, "load": new_load, "cqi": new_cqi, "throughput": clamp_throughput(state["throughput"] * mult)}, 0.70


def apply_redistribute(state, params, neighbour_load=None) -> Tuple[Dict[str, float], float]:
    ratio = clamp(params.get("ratio", 0.2), 0.05, 0.5)
    load = state["load"]
    if neighbour_load is not None:
        eff, conf = (ratio * 0.3, 0.35) if neighbour_load >= 80 else (ratio * 0.7, 0.50) if neighbour_load >= 60 else (ratio, 0.60)
        new_load = clamp_load(load - load * eff * 0.90)  # 90 % handover success
    else:
        new_load, conf = clamp_load(load * (1 - ratio * 0.5)), 0.45
    reduction = (load - new_load) / load if load > 0 else 0
    return {**state, "load": new_load, "throughput": clamp_throughput(state["throughput"] * (1 + reduction * 0.15))}, conf


def apply_add_sector(state, params) -> Tuple[Dict[str, float], float]:
    offload = 0.85 * 0.60  # a sector shares backhaul: ~60 % of the recovery rate
    users = clamp_users(state.get("active_users", 0))
    return {**state, "load": clamp_load(state["load"] * (1 - offload)), "cqi": clamp_cqi(state["cqi"] + 0.5),
            "throughput": clamp_throughput(state["throughput"] * (1 + offload * 0.70)),
            "active_users": clamp_users(users * (1 - offload))}, 0.75


def apply_recovery_envelope(before, after, rate):
    """Normalise to the Orange recovery rates: load falls and throughput rises by at least the rate."""
    rr = clamp(rate, 0, 1)
    out = dict(after)
    out["load"] = min(clamp_load(after.get("load", before["load"])), clamp_load(before["load"] * (1 - rr)))
    out["throughput"] = max(clamp_throughput(after.get("throughput", before["throughput"])),
                            clamp_throughput(before["throughput"] * (1 + rr)))
    if "active_users" in before:
        out["active_users"] = min(clamp_users(after.get("active_users", before["active_users"])),
                                  clamp_users(before["active_users"] * (1 - rr)))
    return out


# Fix id (config/fix_catalog.yaml) → scenario. neighbor_optimization reuses the
# redistribution model with a smaller ratio and a CQI gain from cleaner handovers.
def run_fix(fix_id: str, state: Dict[str, float], info: Dict[str, Any], recovery: float,
            neighbour_load: Optional[float] = None) -> Tuple[Dict[str, float], float]:
    if fix_id == "load_rebalancing":
        after, conf = apply_redistribute(state, {"ratio": 0.3}, neighbour_load)
    elif fix_id == "neighbor_optimization":
        after, conf = apply_redistribute(state, {"ratio": 0.15}, neighbour_load)
        after["cqi"] = clamp_cqi(after["cqi"] + 0.6)
    elif fix_id == "tilt":
        after, conf = apply_tilt(state, {"degrees": 2}, info)
    elif fix_id == "add_band":
        after, conf = apply_add_carrier(state, {}, info)
    elif fix_id == "add_sector":
        after, conf = apply_add_sector(state, {})
    else:
        raise ValueError(f"Unknown fix: {fix_id}")
    return apply_recovery_envelope(state, after, recovery), conf
