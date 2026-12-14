"""Writes notebooks/netvision_submission.ipynb. Run it, then execute the notebook on the workspace kernel.

    python notebooks/build_notebook.py
    jupyter nbconvert --to notebook --execute --inplace notebooks/netvision_submission.ipynb

The notebook only reads tables, logs and model cards that the pipeline wrote. It shows aggregates, never a customer identifier.
"""
import json
from pathlib import Path

cells = []


def md(text):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)})


def code(text):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text.strip("\n").splitlines(keepends=True)})


md("""
# NetVision — CX Pulse 2026

**From cells to customers.** Every customer gets a score out of 100, a probable origin for a bad experience (network, device or customer side), a churn risk with its reasons, and a priority in dinars.

This notebook is the reproducibility record of the calculation engine (deliverable 1). It reads only what the pipeline wrote on the workspace: tables, job logs and model cards. It shows aggregates, never a customer identifier.

1. Data and joins
2. Score formulas and thresholds
3. Scores obtained
4. Explaining bad experiences
5. Models: time splits and test-period results
6. The four scored tasks
7. Digital twin and forecast
8. How to rebuild everything
""")
code("""
import os, json, sys
from pathlib import Path
import duckdb, pandas as pd, yaml
pd.set_option("display.max_rows", 200); pd.set_option("display.max_colwidth", 90); pd.set_option("display.width", 200)
REPO = Path.cwd() if (Path.cwd() / "config").exists() else Path.cwd().parent
DATA = Path(os.environ.get("NV_DATA_DIR", "/home/ubuntu/nv_data"))
M, CARDS, SUB = DATA / "marts", DATA / "models" / "cards", DATA / "submissions"
con = duckdb.connect(); con.execute("SET threads=4")
q = lambda sql: con.execute(sql).df()
t = lambda name: f"'{M / (name + '.parquet')}'"
card = lambda name: json.loads((CARDS / f"{name}.json").read_text())
T = yaml.safe_load((REPO / "config" / "thresholds.yaml").read_text())
print("tables:", len(list(M.glob("*.parquet"))), "| model cards:", len(list(CARDS.glob("*.json"))))
""")
md("""
## 1. Data and joins

The raw lot (about 22 GB) is read once and reduced to slim extracts; every later step reads those. The table below is the quality report: volumes, missing keys, duplicates, and the match rate of every join. Unmatched rows are counted, never dropped: downstream they become "not evaluated".
""")
code("""
qr = q(f"SELECT section, \\"check\\", total, matched, rate_pct, note FROM {t('quality_report')}")
qr[qr.section == "volumes"][["check", "total"]]
""")
code("""
qr[qr.section.isin(["missing", "duplicates", "join"])][["section", "check", "total", "matched", "rate_pct"]]
""")
code("""
qr[qr.section.isin(["geography", "consistency", "coverage"])][["section", "check", "total", "matched", "rate_pct"]]
""")
md("""
**What the joins show**

- One customer key (`msisdn`) links BSS, contacts, voice and data sessions.
- A customer is attached to the cells they really used (session data), not only to the home site of BSS. The two agree for about 4 customers in 5.
- About half of the Maxbox boxes seen in session data have no BSS row in the lot. They get a QoE but no behaviour score, so their global score is "not evaluated".
- The inventory has no delegation column: sites are attached to the 264 delegations by town name, then by position.
""")
md("""
## 2. Score formulas and thresholds

- **Note of an indicator** = 100 × (good + 0.5 × degraded) / eligible events (the brief's formula).
- **Score of a usage or family** = weighted mean of its notes. A note with nothing eligible gives its weight to the others.
- **Global score** = 0.4 × behaviour + 0.2 × QoS + 0.4 × QoE.
- **States**: *measured* (three parts exist), *partial* (QoE not measured; never mixed into averages), *not evaluated*.

Every threshold and weight is in `config/thresholds.yaml`. Where the organisers' dictionary is missing, the value is the team's proposal and is marked so in the file.
""")
code("""
print("Global weights:", T["global_weights"], "| grid:", T["grid"])
rows = []
for usage in ("data", "video", "access", "voice"):
    for dim, w in T["qoe"][usage]["weights"].items():
        rows.append({"score": "QoE", "usage or family": usage, "dimension": dim, "weight %": w})
for fam, w in T["qos"]["family_weights"].items():
    rows.append({"score": "QoS", "usage or family": fam, "dimension": ", ".join(sorted({r[1] for tech in T["qos"]["kpis"].values() for r in tech["rules"] if r[0] == fam}))[:80], "weight %": w})
for line in ("mobile", "maxbox"):
    for comp, w in T["behaviour"][f"{line}_weights"].items():
        rows.append({"score": "Behaviour", "usage or family": line, "dimension": comp, "weight %": w})
pd.DataFrame(rows)
""")
code("""
rows = [{"technology": tech, "family": r[0], "KPI": r[1], "good": r[2], "degraded": r[3], "higher is better": r[4]} for tech, spec in T["qos"]["kpis"].items() for r in spec["rules"]]
pd.DataFrame(rows)
""")
md("""
## 3. Scores obtained
""")
code("""
q(f\"\"\"SELECT product, state, (in_bss = 1) AS in_bss, count(*) AS customers, round(avg(global), 1) AS global_score, round(avg(behaviour), 1) AS behaviour,
               round(avg(qos), 1) AS qos, round(avg(qoe), 1) AS qoe, round(100 * avg((global < 65)::INT), 1) AS pct_below_65
        FROM {t('customer_scores')} WHERE product IS NOT NULL GROUP BY 1, 2, 3 ORDER BY 1, 2, 3\"\"\")
""")
code("""
q(f\"\"\"SELECT product, count(qoe) AS customers_with_qoe, round(avg(qoe), 1) AS qoe, round(avg(qoe_data), 1) AS data, round(avg(qoe_video), 1) AS video,
               round(avg(qoe_voice), 1) AS voice, round(avg(qoe_access), 1) AS maxbox_access, round(100 * avg((qoe < 65)::INT), 1) AS pct_qoe_below_65
        FROM {t('customer_scores')} WHERE qoe IS NOT NULL GROUP BY 1 ORDER BY 1\"\"\")
""")
code("""
# network score over the year: one method for all months
q(f\"\"\"SELECT strftime(date, '%Y-%m') AS month, round(avg(qos), 2) AS national_network_score, round(100 * avg(share_sites_below_65), 2) AS pct_sites_below_65,
               round(sum(incident_min) / 60) AS incident_hours FROM {t('timeline_national')} WHERE is_forecast = 0 GROUP BY 1 ORDER BY 1\"\"\")
""")
code("""
# map: governorates by share of measured customers below 65
q(f\"\"\"SELECT zone_name AS governorate, measured, below_65, round(100 * share_below_65, 1) AS pct_below_65, bucket, round(mean_qoe, 1) AS qoe, round(mean_qos, 1) AS qos
        FROM {t('agg_zone')} WHERE level = 'governorate' AND product = 'all' ORDER BY share_below_65 DESC\"\"\")
""")
md("""
## 4. Explaining bad experiences

**Triage.** For each customer with a QoE below 65, own QoE is compared with the other customers on the same cells. *Network*: the peers are bad too, or the network score there is low. *Device*: the place is fine and the device model does worse than same-cell peers across many sites. *Customer side*: the place and the device model are fine. *Undetermined*: too few peers. The verdict is always "probable".
""")
code("""
q(f\"\"\"SELECT product, verdict, count(*) AS customers, round(avg(qoe), 1) AS own_qoe, round(avg(peer_qoe), 1) AS same_cell_peers_qoe, round(avg(qos), 1) AS network_score
        FROM {t('triage')} GROUP BY 1, 2 ORDER BY 1, 3 DESC\"\"\")
""")
code("""
print("Silent sufferers (QoE below 65, no contact in 3 months, churn risk in the top third):")
display(q(f"SELECT product, count(*) AS customers, round(sum(12 * value_month_tnd * churn_p)) AS value_at_churn_risk_tnd_per_year FROM {t('silent_sufferers')} GROUP BY 1 ORDER BY 1"))
print("Technical complaints against the measurements of the 7 days before:")
display(q(f"SELECT product, check_result, count(*) AS contacts FROM {t('complaint_check')} GROUP BY 1, 2 ORDER BY 1, 3 DESC"))
print("Sites by network score and customer pain:")
display(q(f"SELECT quadrant, count(*) AS sites, sum(bad) AS customers_with_bad_qoe FROM {t('site_quadrant')} GROUP BY 1 ORDER BY 2 DESC"))
""")
md("""
## 5. Models: time splits and test-period results

Every model is split by time (or by customer where the task says customers never overlap), and its test result is published here as written by the training job. Association is not causality: reasons given for a churn risk are associations found by the model.
""")
code("""
c = card("churn")
print("Definition:", c["definition"])
print("Gate A (does site network history help predict churn?):", c["gate_A"])
rows = []
for line, v in c["lines"].items():
    for name, key in (("train to August, test September", "backtest_A_label_sep"), ("train to September, test October", "backtest_B_label_oct")):
        b = v[key]
        rows.append({"line": line, "split": name, "test rows": b["rows"], "churn rate": round(b["churn_rate"], 4), "average precision": round(b["average_precision"], 4),
                     "lift in top 10 %": round(b["lift_top10"], 1), "simple rule (reference)": round(b.get("baseline_rule_average_precision", float("nan")), 4)})
display(pd.DataFrame(rows))
print("Both lines, October:", round(c["backtest_B_both_lines"]["average_precision"], 4))
display(pd.DataFrame(c["lines"]["mobile"]["backtest_B_label_oct"]["calibration_deciles"]).tail(5).rename(columns={"predicted": "predicted (mobile, top deciles)"}))
""")
code("""
a = json.loads((CARDS / "train_test_audit.json").read_text())
print("Train-versus-test audit (0.5 = a model cannot tell a training row from a test row):")
display(pd.DataFrame([{"task": k, "AUC": round(v["auc"], 3)} for k, v in a.items()]))
""")
code("""
c = card("contact_reason")
print("Contact reason:", c["validation"], "| macro-F1:", round(c["oof_macro_f1_stage2"], 4), "| always 'technique':", round(c["always_technique_macro_f1"], 4), "| per class:", c["per_class_f1"])
c = card("typology")
print("Typology:", c["validation"], "| weighted F1 by candidate:", {k: round(v, 4) for k, v in c["oof_weighted_f1"].items()})
c = card("segmentation")
print("Segmentation:", c["label"], "| hub-like AUC:", round(c["mean_auc_hub_like"], 4), {k: round(v["hub_like_auc_by_layout"][v["layout"]], 4) for k, v in c["lines"].items()})
display(pd.DataFrame([{"segment": k, "share": v["share"], "who": v["who"], "action": v["action"]} for k, v in c["segments"].items()]))
""")
code("""
c = card("transfer")
rows = [{"technology": tech, "note": name, "rows": v["rows"], "error on held-out days": round(v["held_out_days"]["mae"], 2), "error of the mean": round(v["held_out_days"]["mae_of_predicting_the_mean"], 2),
         "R2 held-out days": round(v["held_out_days"]["r2"], 3), "R2 held-out sites": round(v["held_out_sites"]["r2"], 3)} for tech, t_ in c["technologies"].items() for name, v in t_["targets"].items()]
print("KPI-to-QoE transfer model (digital twin). Usable on 4G; no measurable link on 5G, so the twin does not estimate 5G sessions.")
display(pd.DataFrame(rows))
c = card("forecast")
print("Degradation forecast, tested on the last 8 weeks:")
display(pd.DataFrame([{"lead (days)": k, "mean error": round(v["mae_model"], 2), "same weekday reference": round(v["mae_same_weekday_last_known_week"], 2),
                       "4-week weekday mean reference": round(v["mae_mean_of_4_same_weekdays"], 2), "% of real values inside the range": round(100 * v["share_inside_p10_p90"], 1)} for k, v in c["by_lead_days"].items()]))
c = card("cx_kpi")
print("Predictive CX KPIs, predicted against observed:")
display(pd.DataFrame([{"KPI": k, **{a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items() if a != "note"}} for k, v in c.items() if isinstance(v, dict)]))
""")
md("""
## 6. The four scored tasks

Each file is checked against the organisers' sample: same columns, same identifiers, every row present once, no missing value.
""")
code("""
S = DATA / "slim"
rows = []
for task, fname in (("churn", "t1_churn"), ("typology", "t2_typology"), ("contact_reason", "t3_contact_reason"), ("segmentation", "t4_segmentation")):
    sub = pd.read_csv(SUB / f"{fname}.csv"); sample = pd.read_parquet(S / f"task_{task}_sample_submission.parquet")
    key = sample.columns[0]
    rows.append({"file": fname + ".csv", "rows": len(sub), "expected rows": len(sample), "same columns": list(sub.columns) == list(sample.columns),
                 "same identifiers": set(sub[key]) == set(sample[key]), "missing values": int(sub.isna().sum().sum()), "distinct answers": sub.iloc[:, 1].nunique()})
display(pd.DataFrame(rows))
seg = pd.read_csv(SUB / "t4_segmentation.csv").merge(pd.read_parquet(S / "task_segmentation_customers.parquet"), on="msisdn")
print("Segment shares per product (each must be at least 1 %):")
display((100 * seg.groupby("product")["segment"].value_counts(normalize=True).unstack()).round(1))
""")
md("""
## 7. Digital twin and forecast

The twin chains: fix → new KPIs (reference recovery rates, physical bounds) → network score (engine thresholds) → QoE notes (transfer model, 4G sessions) → customers. Results are a hypothesis, given as a range. It does not claim churn avoided (Gate A failed), nor any gain on 5G sessions, nor any gain for customers whose problem is probably on the device or customer side.
""")
code("""
sys.path.insert(0, str(REPO))
from simulation.twin import simulate
r = simulate("Z55_0055", "load_rebalancing")
pd.Series({"site": r["site"], "fix": r["fix_label"], "network score before": r["before"]["network_score"]["qos"], "network score after (range)": r["after"]["network_score_range"],
           "customers with QoE below 65": r["before"]["customers_qoe_below_65"], "by probable verdict": r["before"]["unhappy_by_probable_verdict"],
           "customers helped (range)": r["customers_helped_range"], "brought above 65 (range)": r["customers_brought_above_65_range"],
           "assumed cost (TND)": r["fix_cost_tnd"], "label": r["label"]})
""")
code("""
print("Forecast band for the next 4 weeks (national mean of sites):")
display(q(f"SELECT date, round(forecast_p10, 1) AS low, round(forecast_p50, 1) AS expected, round(forecast_p90, 1) AS high, forecast_sites_at_risk AS sites_at_risk, events FROM {t('timeline_national')} WHERE is_forecast = 1 ORDER BY date LIMIT 10"))
print("Events: network score before, during and after (an observed gap, not a learned effect):")
display(q(f"SELECT event, date_from, date_to, round(qos_before, 2) AS before, round(qos_during, 2) AS during, round(qos_after, 2) AS after, days_before_available FROM {t('event_effects')} ORDER BY date_from"))
""")
md("""
## 8. How to rebuild everything

On the workspace, from the repository root, with `source ~/ali/env.sh`:

```
python -m pipeline.extract.fetch_raw all          # copy the raw files once (about 22 GB)
python -m pipeline.extract.small_tables && python -m pipeline.extract.voice
python -m pipeline.extract.kpi && python -m pipeline.extract.userplane
python -m pipeline.run_all                        # joins, scores, insights, aggregates
```

Model trainings are run one at a time, in the order listed at the top of `pipeline/run_all.py`. Thresholds and weights: `config/thresholds.yaml`. Table reference: `docs/data_tables.md`.
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "ODC Hackathon (EC2)", "language": "python", "name": "odc-hackathon"},
                                  "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
out = Path(__file__).parent / "netvision_submission.ipynb"
out.write_text(json.dumps(nb, indent=1))
print(f"written: {out}  ({len(cells)} cells)")
