"""Formulas and thresholds for the Trust screen.

Real mode reads the thresholds the pipeline actually used (config/ai/thresholds.yaml, ai branch) and
translates them into the shape the screen reads; mock mode keeps config/thresholds.yaml.
"""
import yaml

from ..deps import DATA_MODE, ROOT, config

KPI_NAMES = {
    "cssr_pct": "Call setup success", "integrity_pct": "Counter integrity", "dl_prb_load_pct": "Downlink PRB load",
    "dl_user_thr_mbps": "User throughput", "dl_user_thr_kbps": "User throughput", "avg_cqi": "Mean CQI",
    "drop_rate_pct": "Drop rate", "intra_ho_sr_pct": "Handover success", "sgnb_add_sr_pct": "5G attach success",
    "drb_drop_rate_pct": "5G drop rate", "radio_congestion_pct": "Radio congestion", "code_congestion_pct": "Code congestion",
    "hsdpa_user_thr_kbps": "HSDPA throughput", "cssr_speech_pct": "Speech setup success", "tch_blocking_pct": "TCH blocking",
    "drop_rate_speech_pct": "Speech drop rate", "ho_sr_pct": "Handover success",
}
UNITS = {"pct": " %", "mbps": " Mbps", "kbps": " kbps"}


def _unit(col):
    return next((u for k, u in UNITS.items() if col.endswith(k)), "")


def _rule(fam, col, good, deg, higher):
    u = _unit(col)
    if higher:
        return {"family": fam, "kpi": KPI_NAMES.get(col, col), "column": col, "good": f"≥ {good}{u}", "degraded": f"{deg}–{good}{u}", "bad": f"< {deg}{u}"}
    return {"family": fam, "kpi": KPI_NAMES.get(col, col), "column": col, "good": f"≤ {good}{u}", "degraded": f"{good}–{deg}{u}", "bad": f"> {deg}{u}"}


def _from_ai(T):
    g = T["grid"]
    q, d, v, a, vo = T["qoe"], T["qoe"]["data"], T["qoe"]["video"], T["qoe"]["access"], T["qoe"]["voice"]
    gw = T["global_weights"]
    fw = T["qos"]["family_weights"]
    th, lat, rel = d["throughput"], d["latency_rtt_ms"], d["reliability"]
    return {
        "source": "config/ai/thresholds.yaml (the thresholds the pipeline used on the full data)",
        "grid": {"source": "brief", "levels": [
            {"label": "Very good", "min": g["very_good"]}, {"label": "Satisfactory", "min": g["satisfactory"]},
            {"label": "Degraded", "min": g["degraded"]}, {"label": "Strongly degraded", "min": g["strongly_degraded"]},
            {"label": "Critical", "min": 0}], "action_threshold": 65},
        "indicator_note": {"formula": "note = 100 × (good + 0.5 × degraded) / eligible", "source": "brief"},
        "minimum_evidence": {"data_sessions": {"value": q["min_sessions"], "source": "team"},
                             "calls": {"value": q["min_calls"], "source": "team"}},
        "global": {"formula": f"Global = {gw['behaviour']} × behaviour + {gw['qos']} × QoS + {gw['qoe']} × QoE", "source": "brief",
                   "weights": {k: gw[k] for k in ("behaviour", "qos", "qoe")},
                   "partial": "Without measured QoE the score is partial and left out of every average."},
        "qos": {"formula": f"Site QoS = {fw['availability'] / 100:.2f} × availability + {fw['saturation'] / 100:.2f} × saturation + "
                           f"{fw['coverage'] / 100:.2f} × coverage", "source": "team",
                "family_weights": {k: fw[k] / 100 for k in ("availability", "saturation", "coverage")},
                "params": {"cause_below": T["qos"]["cause_below"], "degraded_below": T["qos"]["degraded_below"],
                           "degraded_days": T["qos"]["degraded_days_per_week"], "weeks": 4},
                "probable_cause": f"family with the lowest note, if below {T['qos']['cause_below']}",
                "recurrence": f"a site-week is degraded when the site is under {T['qos']['degraded_below']} on at least "
                              f"{T['qos']['degraded_days_per_week']} days; Rec = degraded weeks among the last 4 / 4",
                "kpi_rules": {tech: [_rule(*r) for r in spec["rules"]] for tech, spec in T["qos"]["kpis"].items()}},
        "qoe": {"customer_weights": q["usage_weights"], "usages": {
            "data": {"source": "brief (adapted to the files)", "dimensions": [
                {"name": "Throughput", "weight": d["weights"]["throughput"], "good": f"≥ {int(th['good_ratio'] * 100)} % of reference",
                 "degraded": f"{int(th['degraded_ratio'] * 100)}–{int(th['good_ratio'] * 100)} %", "bad": f"< {int(th['degraded_ratio'] * 100)} %"},
                {"name": "Latency", "weight": d["weights"]["latency"], "good": f"RTT ≤ {lat['good']} ms", "degraded": f"{lat['good']}–{lat['degraded']} ms", "bad": f"> {lat['degraded']} ms"},
                {"name": "Reliability", "weight": d["weights"]["reliability"], "good": f"loss ≤ {rel['loss_pct']['good']} % and retrans ≤ {rel['retrans_pct']['good']} %",
                 "degraded": f"loss ≤ {rel['loss_pct']['degraded']} % and retrans ≤ {rel['retrans_pct']['degraded']} %", "bad": "above"},
                {"name": "Continuity", "weight": d["weights"]["continuity"]}]},
            "video": {"source": "team (video service type)", "proxy": True, "dimensions": [
                {"name": "Throughput", "weight": v["weights"]["throughput"], "good": f"≥ {v['throughput_kbps']['good'] / 1000:g} Mbps",
                 "degraded": f"{v['throughput_kbps']['degraded'] / 1000:g}–{v['throughput_kbps']['good'] / 1000:g} Mbps", "bad": f"< {v['throughput_kbps']['degraded'] / 1000:g} Mbps"},
                {"name": "No stall", "weight": v["weights"]["no_stall"], "good": f"{v['stalls']['good']} stall", "bad": f"≥ {v['stalls']['degraded']} stall"},
                {"name": "Reliability", "weight": v["weights"]["reliability"]}, {"name": "Latency", "weight": v["weights"]["latency"]}]},
            "voice": {"source": "brief (re-weighted without audio quality)", "dimensions": [
                {"name": "Call setup success", "weight": vo["weights"]["setup"], "good": "success", "bad": "failure"},
                {"name": "Setup delay", "weight": vo["weights"]["delay"], "good": f"≤ {vo['delay_ms']['good'] / 1000:g} s",
                 "degraded": f"{vo['delay_ms']['good'] / 1000:g}–{vo['delay_ms']['degraded'] / 1000:g} s", "bad": f"> {vo['delay_ms']['degraded'] / 1000:g} s"},
                {"name": "No drop", "weight": vo["weights"]["no_drop"], "good": "no radio drop", "bad": "radio drop"}]},
            "access": {"source": "brief (Maxbox, proxy)", "proxy": True, "dimensions": [
                {"name": "Availability", "weight": a["weights"]["availability"]},
                {"name": "Stability", "weight": a["weights"]["stability"], "good": f"≤ {a['stability_cells_per_day']['good']} cell changes / day",
                 "degraded": f"{a['stability_cells_per_day']['good']}–{a['stability_cells_per_day']['degraded']}", "bad": f"> {a['stability_cells_per_day']['degraded']}"},
                {"name": "Throughput", "weight": a["weights"]["throughput"]}]}}},
        "triage": {k: T["triage"][k] for k in ("bad_qoe", "min_peers", "peers_bad_below", "qos_bad_below", "device_effect_below")},
        "quadrant": T["insights"]["quadrant"],
    }


def formulas():
    f = ROOT / "config" / "ai" / "thresholds.yaml"
    if DATA_MODE == "real" and f.exists():
        return _from_ai(yaml.safe_load(f.read_text(encoding="utf-8")))
    return {**config("thresholds"), "source": "config/thresholds.yaml"}
