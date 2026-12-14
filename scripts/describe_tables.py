"""Write docs/data_tables.md from the real Parquet tables, so the page never drifts from the files.

    python scripts/describe_tables.py > docs/data_tables.md
"""
import glob
import os
import sys

import duckdb

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.common import paths  # noqa: E402

NOTES = {
    "dim_site": "One row per site, attached to a governorate and a delegation of the map. `geo_method` says how. `map_lon` / `map_lat` spread sites that share a point.",
    "dim_cell": "One row per cell, with its site.",
    "dim_customer": "One row per BSS customer, latest month. `customer_ref` is the ID to show.",
    "customer_scores": "**The central table.** One row per customer: behaviour, QoS, QoE, global score, state, grid label.",
    "customer_qoe": "QoE per customer over the whole SmartCare window, with every dimension note.",
    "customer_qoe_to_nov30": "Same, cut at 30 November (the segmentation task's rule).",
    "qoe_data_daily": "Good / degraded / eligible counts per customer, day and usage (data, video). Any period is a re-sum.",
    "qoe_voice_daily": "Same for voice calls.",
    "qoe_access_daily": "Maxbox: hours seen and cells used per box and day.",
    "qoe_refs": "Frozen throughput references.",
    "customer_cell_sessions": "Cells each customer really used, with session counts.",
    "customer_device": "Most frequent device per customer.",
    "qos_cell_day": "Network score per cell and day, by family.",
    "qos_site_day": "Network score per site and day, probable cause, degraded KPIs, incident minutes.",
    "qos_site_week": "Weekly site score, degraded flag and recurrence over 4 weeks.",
    "rca_site_day": "August to November: hours not normal per site and day, by family, from the hourly root-cause code.",
    "behaviour_month": "Behaviour score and its components per customer and month.",
    "triage": "One row per customer with QoE below 65: probable verdict and its evidence.",
    "device_effects": "Device models: gap to same-cell peers, flagged or not.",
    "churn_scores": "Churn probability for November per customer (T1 panel model on the October row), with the top reasons (JSON).",
    "qoe_formula_score": "**T3 final QoE score.** One row per customer of the T3 list: the note of every term of `config/qoe_formula.yaml`, "
                         "`formula_score`, `joint_score` and the final `score` (the two averaged). Method: `docs/qoe_formula.md`.",
    "priority_customers": "Customer priority in dinars (displayed rule), with value, churn, gravity, verdict.",
    "priority_sites": "Site priority `P = N x G x (1 + Rec)`, cause, verdict counts, dinar view.",
    "agg_zone": "Map aggregates per level (national, governorate, delegation, site) and product (mobile, maxbox, all).",
    "silent_sufferers": "Bad QoE, no contact in 3 months, churn risk in the top third.",
    "complaint_check": "Each technical contact against the measurements of the 7 days before.",
    "site_quadrant": "Sites by network score and customer pain, with quadrant name.",
    "customer_promise": "Promise gap per customer: median of (session throughput / reference). 1.0 = receives what customers on the same offer or technology typically receive.",
    "model_cards": "One row per model: what it predicts, how it was split, headline result next to its reference, and the full card as JSON.",
    "threshold_calibration": "Each threshold in force and the share of real events it classes good, degraded and bad.",
    "customer_card": "**Read this for the scorecard.** `customer_scores` plus verdict, owner and action, December churn risk and reasons, priority in dinars, segment with its description and action, trajectory profile, bad-start flag, silent-sufferer flag.",
    "agg_zone_day": "Governorate and delegation x day x product x usage: QoE counts that can be re-summed to any day, week or month.",
    "qos_zone_day": "Governorate and delegation x day: network score, share of sites under 65, incident minutes. Covers 14 February to 10 December.",
    "timeline_national": "One row per day: national network score, share of sites under 65, incident minutes, events of the day, then the 4-week forecast with its range (`is_forecast = 1`).",
    "event_effects": "Each calendar event: mean network score in the 14 days before, during, and the 14 days after. An observed gap, not a learned effect.",
    "forecast_site_day": "Forecast of each site's network score for the next 28 days: low (P10), expected (P50), high (P90), and `at_risk` when the low end is under 65.",
    "forecast_backtest": "Test weeks: national predicted against observed network score, per day and lead time.",
    "forecast_backtest_site": "Test weeks: predicted against observed per site, day and lead time.",
    "cx_kpi_pred": "Predictive CX KPIs per governorate and product: churn rate, technical complaints per 1,000, repeat rate. `kind` says whether a row is 'predicted against observed' or 'forecast'.",
    "trajectories": "Usage trajectory profile per customer (named from cluster centres) and the month their pattern broke.",
    "bad_starts": "Customers who joined during the year: first-three-month measures, an unusualness score, the bad-start flag and its reasons.",
    "complaints": "One row per contact: family, where the family comes from (organisers, CRM, our model, or untyped), typology when known, measurement check.",
    "complaint_flags": "Customer x month: multi-complainer (3 or more contacts of one family) and unresolved (same family two months running).",
    "complaint_kpi_month": "Product x month: contacts, typed complaints by family, rates per 1,000 customers, multi-complainers, unresolved.",
    "quality_report": "Volumes, missing keys, duplicates, every join rate in both directions, geography matching, score coverage.",
    "qoe_cell_daily": "QoE counts per cell, day, product and technology (input of the twin's transfer model).",
    "customer_cell_rat": "Sessions of each customer per cell and technology (the twin uses it to know which sessions a 4G fix reaches).",
}

con = duckdb.connect()
con.execute("SET threads=2")
if "--schemas" in sys.argv:      # column names and types only, for scripts/make_mock.py
    import json
    print(json.dumps({os.path.basename(f)[:-8]: [[c[0], c[1]] for c in con.execute(f"DESCRIBE SELECT * FROM '{f}'").fetchall()]
                      for f in sorted(glob.glob(str(paths.MARTS / "*.parquet")))}, indent=1))
    sys.exit(0)
print("# Data tables\n")
print("Real tables built by the `ai` branch. They live on the workspace `odc-data` under `/home/ubuntu/nv_data/marts/` "
      "(Parquet). Read them with DuckDB, read-only. This page is generated from the files by `scripts/describe_tables.py`.\n")
print("Rules for every screen and every agent tool:\n")
print("- Show `customer_ref`, never `msisdn`.")
print("- Only rows with `state = 'measured'` enter averages and map colours.")
print("- Mobile is a sample: show rates, not totals.")
print("- Maxbox value uses an assumed monthly price (`config/offers.yaml`): label it as an assumption.")
print("- Thresholds and weights are in `config/thresholds.yaml`.\n")
for f in sorted(glob.glob(str(paths.MARTS / "*.parquet"))):
    name = os.path.basename(f)[:-8]
    n = con.execute(f"SELECT count(*) FROM '{f}'").fetchone()[0]
    print(f"## `{name}`\n\n{NOTES.get(name, '')} Rows: {n:,}.\n")
    print("| Column | Type |\n|---|---|")
    for col in con.execute(f"DESCRIBE SELECT * FROM '{f}'").fetchall():
        print(f"| `{col[0]}` | {col[1]} |")
    print()
