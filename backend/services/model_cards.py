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


BUILDERS = {"churn": _churn, "contact_reason": _contact, "typology": _typology, "segmentation": _segmentation}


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
