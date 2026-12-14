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

    def add(model, name, predicts, split, metric, value, reference, reference_meaning, note="", card=None):
        c = card or load(model) or {}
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
    # T1 file of the competition: later SmartCare sessions, never used in the app
    c = load("churn_later_ensemble")
    if c:
        base = load("churn") or {}
        add("churn_t1_file", "Churn, T1 file", "Churn in October for the T1 test customers, with the SmartCare sessions of November and December",
            "5 folds of training customers", "average precision", c["blend_average_precision"],
            (base.get("backtest_B_both_lines") or {}).get("churn_rate"), "churn rate (score of a random ranking)",
            "Final file: rank average with the second team model, public 0.6542. Uses data dated after the predicted month: not used in the app", card=c)
    # T2: the final variant when its card exists, else the earlier ones
    c = next((x for x in (load(n) for n in ("typology_max2_cq_sq", "typology_max2", "typology")) if x), None)
    if c:
        add("typology", "Typology (T2)", f"CRM typology code of a contact without its text (112 codes, {c['train_rows']:,} training contacts)",
            c["validation"], "weighted F1, class rescaling tuned on other folds", c["oof_weighted_f1_rescaling_tuned_on_other_folds"],
            c["always_most_frequent_code"], "always the most frequent code",
            f"{c['n_features_stage1']} inputs, {c['seeds']} seeds; then a filter over the same customer's contacts. Train-versus-test audit run on every input group", card=c)
        # the keys the backend's card reader expects, next to the current ones
        compat = {**c, "codes_in_train": 112, "oof_weighted_f1": {"stage 1": c["oof_weighted_f1_stage1"], "stage 2": c["oof_weighted_f1_stage2"],
                                                                 "most_frequent_code": c["always_most_frequent_code"]}}
        first = load("typology")
        keep = paths.MODELS / "cards" / "typology_before_contact.json"
        if first and first.get("variant", "") == "" and not keep.exists():
            keep.write_text(json.dumps(first, indent=2, default=str))                 # the model that only uses what precedes the contact
        (paths.MODELS / "cards" / "typology.json").write_text(json.dumps(compat, indent=2, default=str))
    # T3: the final score
    c = load("qoe_joint2")
    if c:
        r = c["rehearsal"]
        add("qoe_score", "QoE score (T3)", "Score from 0 to 100 per customer, read against churn in November",
            "Labelled rehearsal one month earlier; churners matched one to one with non-churners of the same product, offer, tenure and traffic",
            "linear correlation with churn on matched pairs", r["average: 0.50 joint model + 0.50 weighted mix"]["all"],
            r["T1 churn score alone, 100 x (1 - p^0.25)"]["all"], "T1 churn score alone",
            "Final file t3_avg50: public linear 0.6962. The formula with fixed weights and no model: 0.6327. Method: docs/qoe_formula.md", card=c)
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
