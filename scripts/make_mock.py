"""Minimal mock tables so the app renders before the real marts exist.

Writes data/mock/{dim_site,kpi_site,customer_scores,complaints}.parquet with the
column names of architecture.md, section 3. Replace with data/marts/ when the
pipeline lands (DATA_MODE=real).
"""
import json
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "mock"
rng = np.random.default_rng(7)

reg = json.loads((ROOT / "frontend/public/geo/admin_registry.json").read_text(encoding="utf-8"))
delegs = pd.DataFrame(reg["delegations"])

# Sites: 2 per delegation
sites = delegs.loc[delegs.index.repeat(2)].reset_index(drop=True)
sites["site_code"] = [f"Z{int(g[2:]):02d}_{i:04d}" for i, g in enumerate(sites.gov_id)]
sites["site_health"] = np.clip(rng.normal(85, 8, len(sites)) - np.where(sites.gov_name == "Kassérine", 22, 0), 30, 99)
dim_site = sites.rename(columns={"gov_name": "gouvernorat", "deleg_name": "ville",
                                 "center_lat": "latitude", "center_lon": "longitude"})[
    ["site_code", "gouvernorat", "gov_id", "ville", "deleg_id", "latitude", "longitude", "site_health"]]

N = 3000
c = pd.DataFrame({"customer_ref": [f"C-{i:06d}" for i in range(1, N + 1)]})
c["msisdn"] = ["MSI" + hashlib.sha1(r.encode()).hexdigest() for r in c.customer_ref]
c["product"] = rng.choice(["mobile", "maxbox"], N)
site = dim_site.sample(N, replace=True, random_state=1).reset_index(drop=True)
c = pd.concat([c, site[["site_code", "gouvernorat", "gov_id", "ville", "deleg_id", "site_health"]]], axis=1)
c = c.rename(columns={"site_code": "home_site"})
c["offer_name"] = np.where(c["product"] == "maxbox", rng.choice(["Maxbox 5G 100", "Maxbox 5G 200"], N),
                           rng.choice(["Offre Edawa5", "Top du Top", "Offre Ami", "Forfait Pro"], N))
c["device_model"] = np.where(c["product"] == "maxbox", rng.choice(["H153-381", "X17M-OUTDOOR"], N, p=[.8, .2]),
                             rng.choice(["SAMSUNG A15", "IPHONE 13", "ITEL A70", "OPPO A17"], N))
c["life_time"] = rng.integers(1, 120, N)

bad_device = c.device_model.isin(["X17M-OUTDOOR", "ITEL A70"])
customer_issue = rng.random(N) < 0.08
c["qos"] = np.clip(c.site_health + rng.normal(0, 4, N), 20, 100).round(1)
qoe = 95 - (100 - c.site_health) * 1.1 - bad_device * 22 - customer_issue * 15 + rng.normal(0, 7, N)
c["qoe"] = np.clip(qoe, 15, 100).round(1)
c["behaviour"] = np.clip(rng.normal(78, 13, N) - customer_issue * 15, 10, 100).round(1)

measured = rng.random(N) < 0.75
c.loc[~measured, "qoe"] = np.nan
c["state"] = np.where(measured, "measured", "partial")
c["global"] = np.where(measured, 0.4 * c.behaviour + 0.2 * c.qos + 0.4 * c.qoe,
                       (0.4 * c.behaviour + 0.2 * c.qos) / 0.6).round(1)
c["global_prev"] = (c["global"] + rng.normal(2, 6, N)).clip(0, 100).round(1)

low = c.qoe < 65
c["verdict"] = np.select([low & (c.site_health < 70), low & bad_device, low & customer_issue, low],
                         ["network", "device", "customer_side", "undetermined"], None)
c["owner"] = c.verdict.map({"network": "Radio team", "device": "Commercial",
                            "customer_side": "Customer care", "undetermined": None})
c["action"] = c.verdict.map({"network": "Curative fix on the site (simulate in the twin)",
                             "device": "Device or box replacement offer",
                             "customer_side": "Call back with an adapted plan or top-up",
                             "undetermined": "None proposed: not enough data"})

logit = -3.6 + 0.04 * (70 - c.behaviour) + 0.03 * (70 - c.qoe.fillna(75))
c["churn_p"] = (1 / (1 + np.exp(-logit))).round(3)
c["value_month"] = np.where(c["product"] == "maxbox", rng.choice([69.0, 99.0], N),
                            rng.lognormal(3.0, 0.6, N)).round(1)
gravity = np.select([c.qoe >= 80, c.qoe >= 65, c.qoe >= 50, c.qoe < 50], [0, 0.5, 1, 2], 0)
c["priority_tnd"] = (c.value_month * 12 * c.churn_p * (1 + gravity)).round(0)
c["complaints_3m"] = rng.poisson(np.where(low, 0.6, 0.2))
c["promise_gap"] = np.where(measured, np.clip(rng.normal(0.85, 0.25, N) - low * 0.3, 0.1, 1.3), np.nan).round(2)
c["is_new"] = c.life_time <= 3

# Separate generator so the customer rows above stay identical.
rng2 = np.random.default_rng(11)

# Sites of one delegation share its centre in the registry: spread them a little.
dim_site["latitude"] = dim_site.latitude + rng2.normal(0, 0.025, len(dim_site))
dim_site["longitude"] = dim_site.longitude + rng2.normal(0, 0.025, len(dim_site))

# Busy-hour network KPIs per site, the digital twin's input (real mode: kpi_site from kpi_cell_day).
h = dim_site.site_health
kpi_site = pd.DataFrame({
    "site_code": dim_site.site_code,
    "prb_load": np.clip(108 - h * 0.85 + rng2.normal(0, 4, len(h)), 12, 99).round(1),
    "cqi": np.clip(3 + (h - 30) / 69 * 10 + rng2.normal(0, 0.6, len(h)), 2, 14).round(1),
    "throughput_kbps": np.clip(h * 380 + rng2.normal(0, 1500, len(h)), 2000, 60000).round(0),
    "active_users": rng2.integers(25, 180, len(h)),
    "tilt": rng2.integers(2, 8, len(h)),
    "band": rng2.choice([3, 7, 20], len(h), p=[.5, .3, .2]),
})

# QoE per usage (architecture.md: qoe_voice, qoe_data, qoe_video, qoe_access). Weighted mean = qoe.
# Weights from config/thresholds.yaml: mobile data .5 voice .3 video .2; maxbox access .4 data .4 video .2.
rng3 = np.random.default_rng(13)
W = {"mobile": {"voice": .3, "data": .5, "video": .2}, "maxbox": {"access": .4, "data": .4, "video": .2}}
for u in ["voice", "data", "video", "access"]:
    c[f"qoe_{u}"] = np.nan
for prod, w in W.items():
    rows = (c["product"] == prod) & c.qoe.notna()
    n = int(rows.sum())
    observed = {u: rng3.random(n) > (0.25 if u == "video" else 0.0) for u in w}  # video not always seen
    raw = {u: c.loc[rows, "qoe"].to_numpy() + rng3.normal(0, 8, n) - (bad_device[rows].to_numpy() * 6 if u in ("data", "video") else 0) for u in w}
    wsum = sum(w[u] * observed[u] for u in w)
    shift = (sum(w[u] * raw[u] * observed[u] for u in w) / wsum) - c.loc[rows, "qoe"].to_numpy()
    for u in w:
        c.loc[rows, f"qoe_{u}"] = np.where(observed[u], np.clip(raw[u] - shift, 0, 100), np.nan).round(1)

# National weekly series for the executive timeline (real mode: timeline_national from D16).
weeks = pd.date_range("2026-01-05", "2026-12-07", freq="7D")
events = {"2026-02-23": "Ramadan starts", "2026-07-06": "Summer peak", "2026-09-14": "Kasserine sites degraded"}
tl = []
for prod in ["all", "mobile", "maxbox"]:
    cur = c if prod == "all" else c[c["product"] == prod]
    m = cur[cur.state == "measured"]
    end_score, end_share = m["global"].mean(), (m["global"] < 65).mean() * 100
    t = np.arange(len(weeks))
    season = -2.2 * np.exp(-((t - 27) / 4) ** 2) - 1.4 * np.exp(-((t - 8) / 3) ** 2) - 2.0 * (t >= 36) * np.exp(-(t - 36) / 6)
    drift = (len(weeks) - 1 - t) * 0.03
    score = end_score + drift + season - season[-1] + rng3.normal(0, 0.25, len(t))
    share = np.clip(end_share - (score - end_score) * 1.3 + rng3.normal(0, 0.4, len(t)), 0, 100)
    score[-1], share[-1] = end_score, end_share
    for i, wk in enumerate(weeks):
        tl.append({"week": wk.date(), "product": prod, "mean_score": round(float(score[i]), 1),
                   "share_below_65": round(float(share[i]), 1), "measured": int(cur.qoe.notna().sum()),
                   "event": events.get(str(wk.date()))})
timeline = pd.DataFrame(tl)

OUT.mkdir(parents=True, exist_ok=True)
timeline.to_parquet(OUT / "timeline_national.parquet", index=False)
c.drop(columns=["site_health"]).to_parquet(OUT / "customer_scores.parquet", index=False)
dim_site.drop(columns=["site_health"]).to_parquet(OUT / "dim_site.parquet", index=False)
kpi_site.to_parquet(OUT / "kpi_site.parquet", index=False)

n_cont = 1500
comp = pd.DataFrame({"contact_id": [f"K{i:06d}" for i in range(n_cont)],
                     "msisdn": c.msisdn.sample(n_cont, replace=True, random_state=2).values,
                     "creation_date": pd.Timestamp("2026-01-01") + pd.to_timedelta(rng.integers(0, 340, n_cont), "D"),
                     "family": rng.choice(["technical", "commercial", "termination"], n_cont, p=[.55, .35, .10]),
                     "label_source": rng.choice(["crm", "model"], n_cont, p=[.2, .8])})
comp["confirmed"] = np.where(comp.family == "technical",
                             rng.choice(["confirmed", "not_confirmed", "not_measurable"], n_cont, p=[.45, .3, .25]), None)
comp.to_parquet(OUT / "complaints.parquet", index=False)
print(f"mock: {len(dim_site)} sites, {N} customers, {n_cont} contacts -> {OUT}")
