"""M11. All model cards as one table for the Trust screen: one row per model, headline result next to its reference.

    python -m models.common.cards_table
"""
from __future__ import annotations

import json

import pandas as pd

from pipeline.common import paths


def load(name: str) -> dict | None:
    f = paths.MODELS / "cards" / f"{name}.json"
    return json.loads(f.read_text()) if f.exists() else None


def main() -> None:
    rows = []

    def add(model, name, predicts, split, metric, value, reference, reference_meaning, note=""):
        c = load(model) or {}
        rows.append({"model": model, "name": name, "predicts": predicts, "split": split, "metric": metric,
                     "value": None if value is None else round(float(value), 4),
                     "reference": None if reference is None else round(float(reference), 4), "reference_meaning": reference_meaning,
                     "note": note, "written_at": c.get("written_at"), "card_json": json.dumps(c, default=str)})

    c = load("churn")
    if c:
        add("churn", "Churn", "Probability that a line goes inactive (mobile) or a box is suspended (Maxbox) next month",
            "Train on labels up to September, test on October", "average precision", c["backtest_B_both_lines"]["average_precision"],
            c["backtest_B_both_lines"]["churn_rate"], "churn rate (score of a random ranking)",
            "Site network history does not improve it (Gate A failed): the twin does not claim churn avoided")
    c = load("contact_reason")
    if c:
        add("contact_reason", "Contact reason", "Type of a contact without its text: technical, commercial, termination",
            "5 folds grouped by customer", "macro-F1", c["oof_macro_f1_stage2"], c["always_technique_macro_f1"], "always answering 'technique'")
    c = load("typology")
    if c:
        add("typology", "Typology", "CRM typology code of a mobile contact without its text (57 codes, 549 training contacts)",
            "5 folds grouped by customer", "weighted F1", c["oof_weighted_f1"].get(c["chosen"]), c["oof_weighted_f1"]["most_frequent_code"], "always the most frequent code")
    c = load("segmentation")
    if c:
        add("segmentation", "Segmentation", "Risk of a technical contact next month, cut into 8 named segments",
            "Train on labels up to October, test on November", "AUC with the hub's procedure", c["mean_auc_hub_like"], 0.5, "no separation")
    c = load("transfer")
    if c:
        t4 = c["technologies"]["4g"]["targets"]["throughput"]
        add("transfer", "KPI-to-QoE transfer (digital twin)", "QoE notes of a cell's sessions from the cell's network KPIs",
            "Held-out days and held-out sites", "R2 on held-out sites (4G, throughput note)", t4["held_out_sites"]["r2"], 0.0, "predicting the mean",
            f"On 5G the link is not measurable (R2 {c['technologies']['5g']['targets']['throughput']['held_out_sites']['r2']:.3f}): the twin does not estimate 5G sessions")
    c = load("forecast")
    if c:
        v = c["by_lead_days"]["28"]
        add("forecast", "Degradation forecast", "Network score of each site for the next 28 days, with a range",
            f"Train up to {c['train_until']}, test on the 8 following weeks", "mean error in points, 4 weeks ahead", v["mae_model"],
            v["mae_same_weekday_last_known_week"], "same weekday of the last known week",
            f"{100 * v['share_inside_p10_p90']:.0f} % of real values fall inside the range")
    c = load("cx_kpi")
    if c:
        add("cx_kpi", "Predictive CX KPIs", "Churn rate, technical complaints per 1,000 and repeat rate per governorate",
            "Churn: fitted to September, compared with October. Complaints: fitted to October, compared with November",
            "national churn rate predicted for October (%)", c["churn_october"]["national_predicted_pct"], c["churn_october"]["national_observed_pct"], "observed")
    c = load("profiles")
    if c:
        add("profiles", "Trajectory profiles and bad starts", "Usage profiles over 11 months; new customers whose first three months go wrong",
            "Unsupervised: no label, no split", "silhouette (mobile)", c["trajectories"]["mobile"]["silhouette"], None, "",
            f"Bad starts: {c['bad_starts']['maxbox']['bad_starts']} Maxbox and {c['bad_starts']['mobile']['bad_starts']} mobile new customers")
    f = paths.MODELS / "cards" / "train_test_audit.json"
    if f.exists():
        a = json.loads(f.read_text())
        rows.append({"model": "train_test_audit", "name": "Train-versus-test audit", "predicts": "Whether a model can tell a training row from a test row (0.5 = it cannot)",
                     "split": "5 folds", "metric": "AUC per task", "value": None, "reference": 0.5, "reference_meaning": "no difference between train and test",
                     "note": "; ".join(f"{k}: {v['auc']:.3f}" for k, v in a.items()), "written_at": None, "card_json": json.dumps(a)})
    df = pd.DataFrame(rows)
    df.to_parquet(paths.mart("model_cards"), index=False)
    print(df[["name", "metric", "value", "reference", "reference_meaning"]].to_string(index=False))


if __name__ == "__main__":
    main()
