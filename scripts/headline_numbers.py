"""Headline numbers for the pitch, computed through the app's own services on the real tables.

    DATA_MODE=real python scripts/headline_numbers.py > docs/headline_numbers.md

Every figure printed here is the one the screens show, so the pitch and the demo cannot disagree.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("DATA_MODE", "real")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.deps import query, query_one  # noqa: E402
from backend.services import insights, zones  # noqa: E402
from backend.services.common import Filters  # noqa: E402
from simulation import twin  # noqa: E402

f = Filters()
d = zones.dashboard(f)
n = d["national"]
govs = zones.list_zones("governorate", f)
worst = [g for g in govs if (g["measured"] or 0) >= 20][:3]
sites = insights.priority_sites(f, limit=3)["rows"]
quad = insights.quadrant(f)
comp = insights.complaints(f)
hero = sites[0]["site_code"]
plan = twin.plan(hero)
rec = next(r for r in plan["fixes"] if r["fix"]["id"] == plan["recommended"]) if plan["recommended"] else None
silent_value = query_one("SELECT round(sum(priority_tnd)) AS v, count(*) AS n FROM customer_scores WHERE is_silent")
verdicts = {v["verdict"]: v["n"] for v in d["verdicts"]}

print("# Headline numbers\n")
print("Computed by `scripts/headline_numbers.py` through the app's services on the real tables "
      "(SmartCare window 22 Nov to 10 Dec 2026). Re-run it after every rebuild.\n")
print("## The country\n")
print(f"- **{n['customers']:,} customers**, of whom **{n['measured']:,} have a measured experience** ({n['coverage']} %). The others are never averaged.")
print(f"- **{n['below_65']:,} measured customers are below 65** ({n['share_below_65']} %); national mean score **{n['mean_score']}/100**.")
print(f"- Why they are below 65: **{verdicts.get('low_usage', 0):,} have a good experience but a little-used line** "
      f"(a usage and offer matter); network {verdicts.get('network', 0)}, device {verdicts.get('device', 0)}, "
      f"customer side {verdicts.get('customer_side', 0)}, undetermined {verdicts.get('undetermined', 0)}.")
print(f"- Value at risk (value × churn × (1 + gravity)): **{n['priority_tnd']:,.0f} TND**; expected churners **{n['churn_expected']:,.0f}**.")
print("\n## Where it hurts\n")
for g in worst:
    print(f"- **{g['name']}**: {g['share_below_65']} % of measured customers below 65 ({g['below_65']} of {g['measured']}).")
print(f"- Sites where the network looks fine but customers are unhappy: **{quad['counts']['green_angry']}** "
      "(look at devices and offers there, not the radio).")
print("\n## The hero site\n")
s0 = sites[0]
print(f"- **{hero}**, {s0['ville']} ({s0['gouvernorat']}): first by the site rule P = N × G × (1 + Rec), "
      f"P = {s0['p']}, {s0['n']} customers below 65, recurrence {s0['rec']}.")
if rec:
    net, c = rec["network"], rec["customers"]
    print(f"- Digital twin, recommended fix **{rec['fix']['name']}**: network score {net['before']['health']} → "
          f"{net['ranges']['network_score_after'][0] if net.get('ranges') else net['after']['health']}–{net['after']['health']}; "
          f"QoE improved for {c.get('improved', c['helped'])['low']}–{c.get('improved', c['helped'])['high']} customers; "
          f"brought above 65: {c['helped']['low']}–{c['helped']['high']}.")
    print(f"- Why so modest: {rec['warnings'][0] if rec['warnings'] else plan['reason']}")
print("\n## Silent pain and complaints\n")
print(f"- **{silent_value['n']:,} silent sufferers** (bad QoE, no contact in 3 months, churn risk in the top third), "
      f"worth **{silent_value['v']:,.0f} TND** by the priority rule. They will not call; we call them.")
conf = {c["confirmed"]: c["n"] for c in comp["confirmed"] if c["confirmed"]}
measurable = conf.get("confirmed", 0) + conf.get("not_confirmed", 0)
if measurable:
    print(f"- Technical complaints confirmed by the customer's own measurements: **{100 * conf.get('confirmed', 0) / measurable:.0f} %** "
          f"of the measurable ones ({conf.get('confirmed', 0):,} of {measurable:,}).")
print(f"- Repeat callers: **{comp['multi_complainers']:,}**; unresolved (same family the next month): **{comp['unresolved']:,}**.")
if comp.get("journeys"):
    j = comp["journeys"]
    print(f"- Bad starts: **{j['bad_starts']:,}** of {j['new_customers']:,} new customers; first reason: {j['reasons'][0]['reason']}.")
