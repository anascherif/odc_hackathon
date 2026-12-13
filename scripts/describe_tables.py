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
    "churn_scores": "Churn probability for December per customer, with the top reasons (JSON).",
    "priority_customers": "Customer priority in dinars (displayed rule), with value, churn, gravity, verdict.",
    "priority_sites": "Site priority `P = N x G x (1 + Rec)`, cause, verdict counts, dinar view.",
    "agg_zone": "Map aggregates per level (national, governorate, delegation, site) and product (mobile, maxbox, all).",
    "silent_sufferers": "Bad QoE, no contact in 3 months, churn risk in the top third.",
    "complaint_check": "Each technical contact against the measurements of the 7 days before.",
    "site_quadrant": "Sites by network score and customer pain, with quadrant name.",
}

con = duckdb.connect()
con.execute("SET threads=2")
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
