"""Model cards from the AI track, reduced to what the Trust screen shows: task, validation, scores, gate."""
import json

from ..deps import ROOT

CARDS = ROOT / "data" / "models" / "cards"
r3 = lambda v: None if v is None else round(float(v), 3)


def _churn(d):
    lines = d.get("lines", {})
    out = {"name": "Churn (T1)", "task": "December churn per line: mobile line inactive, Maxbox box suspended",
           "validation": "Backtests on later months: A = label September, B = label October (never training rows)",
           "metrics": [], "gate": d.get("gate_A"), "features": len(d.get("features", [])),
           "top_features": [], "calibration": None}
    for line, v in lines.items():
        b = v.get("backtest_B_label_oct", {})
        out["metrics"].append({"label": f"{line.title()} average precision (B)", "value": r3(b.get("average_precision")),
                               "baseline": r3(b.get("baseline_rule_average_precision"))})
        out["metrics"].append({"label": f"{line.title()} ROC AUC (B)", "value": r3(b.get("roc_auc"))})
        out["metrics"].append({"label": f"{line.title()} lift, top 10 %", "value": r3(b.get("lift_top10"))})
        if line == "mobile":
            out["calibration"] = b.get("calibration_deciles")
            out["top_features"] = [f["feature"] for f in v.get("top_features_by_gain", [])[:6]]
    return out


def _contact(d):
    return {"name": "Contact reason (T3)", "task": "Type of a customer contact: technical, commercial, termination",
            "validation": d.get("validation"), "gate": None, "features": d.get("n_features_stage1"),
            "metrics": [{"label": "Macro F1, out of fold", "value": r3(d.get("oof_macro_f1_stage2")),
                         "baseline": r3(d.get("always_technique_macro_f1"))}]
                       + [{"label": f"F1 {k}", "value": r3(v)} for k, v in (d.get("per_class_f1") or {}).items()],
            "top_features": [f.get("feature") for f in (d.get("top_features_stage1_by_gain") or [])[:6]],
            "note": d.get("note")}


def _typology(d):
    f1 = d.get("oof_weighted_f1") or {}
    best = f1.get(d.get("chosen")) if isinstance(f1, dict) else None
    return {"name": "Complaint typology (T2)", "task": f"Typology code of a complaint ({d.get('codes_in_train')} codes in train)",
            "validation": d.get("validation"), "gate": None, "features": len(d.get("features", [])),
            "metrics": [{"label": "Weighted F1, out of fold", "value": r3(best)}], "top_features": []}


def _segmentation(d):
    return {"name": "Segmentation (T4)", "task": d.get("label"), "validation": d.get("version"), "gate": None,
            "features": None, "metrics": [{"label": "Mean AUC, hub-like procedure", "value": r3(d.get("mean_auc_hub_like"))},
                                          {"label": "Segments", "value": d.get("segments_total")}], "top_features": []}


def _forecast(d):
    leads = d.get("by_lead_days", {})
    metrics = []
    for lead, v in leads.items():
        metrics.append({"label": f"MAE, {lead} days ahead", "value": r3(v.get("mae_model")),
                        "baseline": r3(min(v.get("mae_same_weekday_last_known_week") or 99, v.get("mae_mean_of_4_same_weekdays") or 99))})
    first = next(iter(leads.values()), {})
    metrics.append({"label": "Share of days inside the P10-P90 band (7 days ahead)", "value": r3(first.get("share_inside_p10_p90"))})
    metrics.append({"label": "AUC of P10 for a degraded day", "value": r3(d.get("degraded_day_auc_with_p10"))})
    return {"name": "Degradation forecast (M8)", "task": f"{d.get('target')}, {d.get('horizon_days')} days ahead, P10/P50/P90",
            "validation": f"Trained until {d.get('train_until')}, tested on the {d.get('test_weeks')} following weeks; baseline = the better of two simple references",
            "gate": None, "features": None, "metrics": metrics,
            "top_features": [f[0] if isinstance(f, (list, tuple)) else (f.get("feature") if isinstance(f, dict) else f) for f in (d.get("top_inputs") or [])[:6]],
            "note": d.get("events_note")}


def _cx_kpi(d):
    ch, tc, rp = d.get("churn_october", {}), d.get("technical_complaints_november", {}), d.get("repeat_rate_november", {})
    return {"name": "Predictive CX KPIs (M9)", "task": "Churn rate, technical complaints per 1,000 and repeat contacts per governorate, next month",
            "validation": "Each KPI predicted for a past month from earlier data, then compared with what happened, zone by zone",
            "gate": None, "features": None, "top_features": [],
            "metrics": [{"label": "Churn, national predicted vs observed (October)", "value": f"{r3(ch.get('national_predicted_pct'))} vs {r3(ch.get('national_observed_pct'))}"},
                        {"label": "Churn, mean zone error (points)", "value": r3(ch.get("mean_abs_error_points"))},
                        {"label": "Churn, zones inside the range", "value": f"{round(ch.get('share_of_zones_inside_range_pct', 0))} %"},
                        {"label": "Technical complaints per 1,000, national predicted vs observed (November)",
                         "value": f"{r3(tc.get('national_predicted_per_1000'))} vs {r3(tc.get('national_observed_per_1000'))}"},
                        {"label": "Technical complaints, zones inside the range", "value": f"{round(tc.get('share_of_zones_inside_range_pct', 0))} %"},
                        {"label": "Repeat contacts, mean zone error (points)", "value": r3(rp.get("mean_abs_error_points"))}],
            "note": tc.get("note")}


BUILDERS = {"churn": _churn, "forecast": _forecast, "cx_kpi": _cx_kpi, "contact_reason": _contact, "typology": _typology, "segmentation": _segmentation}


def summaries():
    out = []
    for key, build in BUILDERS.items():
        f = CARDS / f"{key}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        card = build(d)
        card.update(id=key, written_at=d.get("written_at"))
        out.append(card)
    return out
