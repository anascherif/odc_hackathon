"""Minimal mock tables so the app renders before the real marts exist.

Writes data/mock/{dim_site,customer_scores,complaints}.parquet with the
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

OUT.mkdir(parents=True, exist_ok=True)
c.drop(columns=["site_health"]).to_parquet(OUT / "customer_scores.parquet", index=False)
dim_site.drop(columns=["site_health"]).to_parquet(OUT / "dim_site.parquet", index=False)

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
