"""Dev-only fixture tables for the app track, in the columns of architecture.md section 3.

Task S4 (AI and data track) owns the official mock tables (``scripts/make_mock.py``).
Until they land on ``main``, this generator lets the backend and frontend be built
and tested. It is deterministic (seeded) and small: a few thousand customers over
every delegation of ``frontend/public/geo/admin_registry.json``.

Usage: ``python -m tests.fixtures.dev_mock [out_dir]`` (default ``data/mock``).
Everything it writes is fictitious and labelled mock by the API.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO / "frontend" / "public" / "geo" / "admin_registry.json"

MOBILE_OFFERS = ["Offre Edawa5", "Top du Top", "Offre Ami", "Hayya", "Pro Data"]
MAXBOX_OFFERS = ["MAXBOX 5G", "MaxBox 5G Pro"]
SEGMENTS = ["S1_loyal_stable", "S2_value_exposed", "S3_network_pain", "S4_fading", "S5_new_fragile", "S6_quiet_low"]
TRAJECTORIES = ["loyal heavy user", "SOS-credit dependent", "slowly fading", "sudden drop", "steady light user"]
MONTHS = ["2026-09", "2026-10", "2026-11"]
WEEKS = ["2026-W45", "2026-W46", "2026-W47", "2026-W48"]
CAUSES = ["saturation", "availability", "coverage"]
ACTIONS = {
    "network": ("Radio team", "Curative fix, simulate in the digital twin"),
    "device": ("Commercial", "Device or box replacement offer"),
    "customer_side": ("Customer care", "Call back with an adapted top-up or plan offer"),
    "undetermined": (None, None),
}
FIXES = ["load_rebalancing", "neighbor_optimization", "tilt", "add_band", "add_sector"]


def _grid(s: float | None) -> str:
    if s is None or np.isnan(s):
        return "not_evaluated"
    return "very_good" if s >= 90 else "satisfactory" if s >= 80 else "degraded" if s >= 65 else "strongly_degraded" if s >= 50 else "critical"


def build(out: Path, n_customers: int = 4000, seed: int = 7) -> dict[str, int]:
    rng = np.random.default_rng(seed)
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    govs = {g["gov_id"]: g for g in reg["governorates"]}
    delegs = reg["delegations"]

    # ---- sites: 1-3 per delegation, with a hidden health factor ------------------
    site_rows = []
    for d in delegs:
        for k in range(int(rng.integers(1, 4))):
            code = f"Z{d['gov_id'][-2:]}_{len(site_rows):04d}"
            site_rows.append({
                "site_code": code,
                "gouvernorat": d["gov_name"],
                "ville": d["deleg_name"],
                "gov_id": d["gov_id"],
                "deleg_id": d["deleg_id"],
                "latitude": round(d["center_lat"] + rng.normal(0, 0.01), 2),  # rounded like the real inventory
                "longitude": round(d["center_lon"] + rng.normal(0, 0.01), 2),
                "technos": rng.choice(["2G,3G,4G", "2G,3G,4G,5G", "4G,5G", "3G,4G"]),
                "deleg_match": rng.choice(["ville_name", "ville_name", "ville_name", "spatial"]),
            })
    dim_site = pd.DataFrame(site_rows)
    # Some governorates are worse on average (makes the map interesting).
    gov_bias = {g: rng.normal(0, 6) for g in govs}
    gov_bias["TN42"] = -14  # Kasserine: the brief's "why is Kasserine red?" example
    site_health = rng.normal(0, 8, len(dim_site)) + dim_site["gov_id"].map(gov_bias).to_numpy()
    cause = rng.choice(CAUSES, len(dim_site), p=[0.5, 0.2, 0.3])
    dim_site["_health"], dim_site["_cause"] = site_health, cause

    # ---- cells ---------------------------------------------------------------
    cells = []
    for s in dim_site.itertuples():
        for c in range(1, int(rng.integers(2, 5))):
            techno = rng.choice(["4G", "4G", "5G", "3G"])
            cells.append({"cell_name": f"{s.site_code}_C{c:02d}_{rng.integers(100, 999)}_f1", "site_code": s.site_code,
                          "techno": techno, "bande": rng.choice(["L800", "L1800", "L2100", "N3500"])})
    dim_cell = pd.DataFrame(cells)

    # ---- customers -----------------------------------------------------------
    n = n_customers
    is_maxbox = rng.random(n) < 0.6
    site_idx = rng.integers(0, len(dim_site), n)
    home = dim_site.iloc[site_idx].reset_index(drop=True)
    life = rng.integers(1, 120, n)
    value = np.where(is_maxbox, rng.choice([89.0, 129.0], n), np.round(rng.gamma(2.0, 12.0, n), 1))
    dim_customer = pd.DataFrame({
        "msisdn": [f"MSI{rng.bytes(20).hex()}" for _ in range(n)],
        "customer_ref": [f"C-{i:06d}" for i in rng.permutation(np.arange(1000, 1000 + n * 7, 7))[:n]],
        "ligne_pdt": np.where(is_maxbox, "FWA 5G", "Mobile"),
        "type_offre": np.where(is_maxbox, "HYBRIDE", rng.choice(["PREPAYE", "PREPAYE", "HYBRIDE"], n)),
        "offer_name": np.where(is_maxbox, rng.choice(MAXBOX_OFFERS, n, p=[0.88, 0.12]), rng.choice(MOBILE_OFFERS, n)),
        "prgname": rng.choice(["Grand public", "Grand public", "Convention", "Pro"], n),
        "life_time": life,
        "home_site": home["site_code"].to_numpy(),
        "value_month": value,
        "is_new": life <= 3,
    })
    dim_customer.loc[rng.random(n) < 0.04, "home_site"] = None  # BSS site sometimes empty
    for prod in (True, False):
        m = is_maxbox == prod
        dim_customer.loc[m, "value_segment"] = pd.qcut(dim_customer.loc[m, "value_month"].rank(method="first"), 3, labels=["low", "medium", "high"]).astype(str)

    # ---- customer_cells: 1-3 cells, mostly on the home site --------------------
    cc = []
    cells_by_site = dim_cell.groupby("site_code")["cell_name"].apply(list).to_dict()
    for i, row in enumerate(dim_customer.itertuples()):
        if rng.random() < 0.25:  # no SmartCare rows
            continue
        site = row.home_site or home["site_code"].iat[i]
        pool = cells_by_site[site] + (cells_by_site[dim_site["site_code"].iat[int(rng.integers(len(dim_site)))]] if rng.random() < 0.3 else [])
        chosen = rng.choice(pool, size=min(len(pool), int(rng.integers(1, 4))), replace=False)
        w = rng.dirichlet(np.ones(len(chosen)))
        for cell, share in zip(chosen, w):
            cc.append({"msisdn": row.msisdn, "cell_name": cell, "site_code": cell[:8], "usage_share": float(share),
                       "n_events": int(rng.integers(5, 400))})
    customer_cells = pd.DataFrame(cc)

    # ---- scores ----------------------------------------------------------------
    h = home["_health"].to_numpy()
    measured_qoe = dim_customer["msisdn"].isin(customer_cells["msisdn"]).to_numpy()
    device_issue = rng.random(n) < 0.08
    qoe = np.clip(78 + h + rng.normal(0, 9, n) - device_issue * 18, 5, 100)
    qos = np.clip(80 + 0.8 * h + rng.normal(0, 5, n), 10, 100)
    behaviour = np.clip(rng.normal(74, 13, n), 5, 100)
    has_beh = rng.random(n) > 0.02
    qoe = np.where(measured_qoe, qoe, np.nan)
    behaviour = np.where(has_beh, behaviour, np.nan)
    state = np.where(~has_beh, "not_evaluated", np.where(measured_qoe, "measured", "partial"))
    glob = np.where(state == "measured", 0.4 * behaviour + 0.2 * qos + 0.4 * np.nan_to_num(qoe),
                    np.where(state == "partial", (0.4 * behaviour + 0.2 * qos) / 0.6, np.nan))
    qoe_voice = np.where(~is_maxbox & measured_qoe, np.clip(qoe + rng.normal(4, 6, n), 0, 100), np.nan)
    qoe_data = np.where(measured_qoe, np.clip(qoe + rng.normal(-2, 6, n), 0, 100), np.nan)
    qoe_video = np.where(measured_qoe & (rng.random(n) < 0.7), np.clip(qoe + rng.normal(-5, 8, n), 0, 100), np.nan)
    qoe_access = np.where(is_maxbox & measured_qoe, np.clip(qoe + rng.normal(2, 6, n), 0, 100), np.nan)

    verdict = np.full(n, None, dtype=object)
    bad = (state == "measured") & (glob < 65)
    verdict[bad] = "undetermined"
    verdict[bad & (h < -4)] = "network"
    verdict[bad & device_issue & (h >= -4)] = "device"
    verdict[bad & ~device_issue & (h >= -4) & (rng.random(n) < 0.6)] = "customer_side"
    evidence = []
    for i in range(n):
        v = verdict[i]
        if v is None:
            evidence.append(None)
            continue
        peers = int(rng.integers(8, 120))
        ev = {"cell_peers_mean_qoe": round(float(qoe[i] + rng.normal(8 if v != "network" else 1, 3)), 1),
              "cell_peers": peers, "site_qos": round(float(qos[i]), 1)}
        if v == "device":
            ev["device_model"] = rng.choice(["Galaxy A03", "Redmi 9A", "H153-381"])
            ev["device_mean_residual"] = round(float(rng.normal(-12, 2)), 1)
        if v == "customer_side":
            ev["bss_fact"] = rng.choice(["credit exhausted 9 days of 30", "data option expired", "plan speed cap reached"])
        if v == "undetermined":
            ev["reason"] = "fewer than 20 peers on the customer's cells"
        evidence.append(json.dumps(ev))
    owner = [ACTIONS[v][0] if v else None for v in verdict]
    action = [ACTIONS[v][1] if v else None for v in verdict]

    logit = -3.6 + 0.035 * (70 - np.nan_to_num(glob, nan=70)) + 0.4 * (life <= 6) + rng.normal(0, 0.5, n)
    churn_p = 1 / (1 + np.exp(-logit))
    reasons_pool = [("months_inactive_last_3", 1), ("recharge_trend_3m", 1), ("complaints_last_3m", 1),
                    ("home_site_qos_3m", 1), ("life_time", -1), ("total_option_last_3", -1), ("past_churn_flags", 1)]
    reasons = []
    for i in range(n):
        pick = rng.choice(len(reasons_pool), 3, replace=False)
        reasons.append(json.dumps([{"feature": reasons_pool[k][0], "contribution": round(float(reasons_pool[k][1] * abs(rng.normal(0.4, 0.2))), 3)} for k in pick]))
    qoe_grav = np.select([np.isnan(qoe), qoe >= 80, qoe >= 65, qoe >= 50], [0, 0, 0.5, 1], 2)
    priority = value * 12 * churn_p * (1 + qoe_grav)
    promise = np.where(measured_qoe, np.clip(rng.normal(0.85, 0.25, n) + h / 60, 0.1, 1.6), np.nan)

    customer_scores = pd.DataFrame({
        "msisdn": dim_customer["msisdn"], "qoe": qoe.round(1), "qoe_voice": qoe_voice.round(1),
        "qoe_data": qoe_data.round(1), "qoe_video": qoe_video.round(1), "qoe_access": qoe_access.round(1),
        "qos": qos.round(1), "qos_source": np.where(measured_qoe, "cells_used", "home_site"),
        "behaviour": behaviour.round(1), "global": glob.round(1), "state": state,
        "grid_label": [_grid(g) for g in glob], "promise_gap": promise.round(2),
        "verdict": verdict, "verdict_evidence": evidence, "churn_p": churn_p.round(4),
        "churn_top_reasons": reasons, "segment": rng.choice(SEGMENTS, n),
        "trajectory": rng.choice(TRAJECTORIES, n), "priority_tnd": priority.round(1),
        "action": action, "owner": owner,
        "coverage": np.where(state == "measured", 1.0, np.where(state == "partial", 0.6, 0.0)),
    })

    # ---- site QoS by day and week --------------------------------------------------
    days = pd.date_range("2026-11-01", "2026-11-30", freq="D")
    qsd = []
    for s, hh, cs in zip(dim_site["site_code"], site_health, cause):
        base = 82 + 0.9 * hh
        for d in days:
            fam = {"availability": base + rng.normal(4, 4), "saturation": base + rng.normal(0, 6), "coverage": base + rng.normal(2, 4)}
            fam[cs] -= 8
            fam = {k: float(np.clip(v, 5, 100)) for k, v in fam.items()}
            q = 0.40 * fam["availability"] + 0.35 * fam["saturation"] + 0.25 * fam["coverage"]
            low = min(fam, key=fam.get)
            qsd.append({"site_code": s, "date": d.date(), **{k: round(v, 1) for k, v in fam.items()}, "qos": round(q, 1),
                        "probable_cause": low if fam[low] < 80 else "none"})
    qos_site_day = pd.DataFrame(qsd)

    con = duckdb.connect()
    con.register("qsd", qos_site_day)
    qos_site_week = con.execute("""
        WITH w AS (SELECT site_code, strftime(date, '%G-W%V') AS week, count_if(qos < 65) AS days_below FROM qsd GROUP BY 1, 2)
        SELECT site_code, week, days_below >= 3 AS degraded,
               avg(CASE WHEN days_below >= 3 THEN 1 ELSE 0 END) OVER (PARTITION BY site_code ORDER BY week ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) AS rec
        FROM w ORDER BY 1, 2""").df()

    # ---- complaints (no text) -----------------------------------------------------
    nc = int(n * 0.6)
    who = rng.choice(n, nc)
    fam = rng.choice(["technical", "commercial", "termination", "other"], nc, p=[0.5, 0.3, 0.05, 0.15])
    complaints = pd.DataFrame({
        "contact_id": [f"CT{1_000_000 + i}" for i in range(nc)],
        "msisdn": dim_customer["msisdn"].to_numpy()[who],
        "creation_date": pd.to_datetime("2026-01-01") + pd.to_timedelta(rng.integers(0, 340, nc), unit="D"),
        "family": fam,
        "category": [{"technical": "TECH_LENTEUR", "commercial": "COM_RECHARGE", "termination": "RESILIATION", "other": "INFO"}[f] for f in fam],
        "label_source": rng.choice(["crm", "model", "task"], nc, p=[0.2, 0.7, 0.1]),
        "confirmed": np.where(fam == "technical", rng.choice(["confirmed", "not_confirmed", "not_measurable"], nc, p=[0.4, 0.25, 0.35]), None),
    })

    # ---- zone aggregates, built from customer_scores like the real pipeline does ----
    base = dim_customer[["msisdn", "ligne_pdt", "home_site"]].merge(customer_scores, on="msisdn")
    base = base.merge(dim_site[["site_code", "gov_id", "deleg_id", "gouvernorat", "ville", "_health"]],
                      left_on="home_site", right_on="site_code", how="inner")
    base["product"] = np.where(base["ligne_pdt"] == "FWA 5G", "maxbox", "mobile")
    periods = [("month", m) for m in MONTHS] + [("week", w) for w in WEEKS]
    frames = []
    for k, (ptype, period) in enumerate(periods):
        last = (ptype == "month" and period == MONTHS[-1]) or (ptype == "week" and period == WEEKS[-1])
        shift = 0 if last else rng.normal(0, 2) + (len(periods) - k) * 0.3
        b = base.copy()
        b["g"] = b["global"] + shift + rng.normal(0, 1.5, len(b)) * (not last)
        b["period_type"], b["period"] = ptype, period
        frames.append(b)
    allp = pd.concat(frames)
    con.register("allp", allp)
    con.register("cmp", complaints.merge(dim_customer[["msisdn", "home_site"]], on="msisdn"))
    agg = con.execute("""
        WITH levels AS (
            SELECT *, 'national' AS level, 'TN' AS zone_id, 'Tunisia' AS zone_name, NULL AS parent_id FROM allp
            UNION ALL SELECT *, 'governorate', gov_id, gouvernorat, 'TN' FROM allp
            UNION ALL SELECT *, 'delegation', deleg_id, ville, gov_id FROM allp
            UNION ALL SELECT *, 'site', site_code, site_code, deleg_id FROM allp),
        prods AS (SELECT *, product AS prod FROM levels UNION ALL SELECT *, 'all' FROM levels)
        SELECT level, zone_id, any_value(zone_name) AS zone_name, any_value(parent_id) AS parent_id,
               period_type, period, prod AS product, 'all' AS segment, 'all' AS usage,
               count(*) AS customers,
               count_if(state = 'measured') AS measured,
               count_if(state = 'measured' AND g < 65) AS below_65,
               count_if(state = 'measured' AND g < 65) / nullif(count_if(state = 'measured'), 0) AS share_below_65,
               round(avg(g) FILTER (WHERE state = 'measured'), 1) AS mean_score,
               round(sum(churn_p), 1) AS churn_expected
        FROM prods GROUP BY level, zone_id, period_type, period, prod""").df()
    agg = agg.sort_values(["level", "zone_id", "product", "period_type", "period"])
    agg["mean_prev"] = agg.groupby(["level", "zone_id", "product", "period_type"])["mean_score"].shift(1)
    agg["complaints_per_1000"] = np.round(rng.gamma(4, 6, len(agg)), 1)
    agg["bucket"] = [
        "not_evaluated" if not m or pd.isna(s) else "lt10" if s < .10 else "10to20" if s < .20 else "20to35" if s < .35 else "ge35"
        for s, m in zip(agg["share_below_65"], agg["measured"])]
    agg_zone_period = agg.reset_index(drop=True)

    # ---- priority sites (plan F5) -------------------------------------------------------
    cur = base.assign(grav=np.select([base["global"] < 50, base["global"] < 65], [2, 1], 0))
    cur = cur[(cur["state"] == "measured") & (cur["global"] < 65)]
    ps = cur.groupby("site_code").agg(n=("msisdn", "count"), g=("grav", "mean"), p_cust=("priority_tnd", "sum")).reset_index()
    rec = qos_site_week.sort_values("week").groupby("site_code")["rec"].last()
    ps["rec"] = ps["site_code"].map(rec).fillna(0).round(2)
    ps["p"] = (ps["n"] * ps["g"] * (1 + ps["rec"])).round(2)
    ps["p_tnd"] = (ps["p_cust"] * (1 + ps["rec"])).round(1)
    ps["cause"] = ps["site_code"].map(dict(zip(dim_site["site_code"], dim_site["_cause"])))
    ps["action"] = ps["cause"].map({"saturation": "load_rebalancing", "availability": "add_band", "coverage": "tilt"})
    priority_sites = ps.drop(columns="p_cust").sort_values("p", ascending=False).reset_index(drop=True)

    # ---- trust tables -------------------------------------------------------------------
    quality_report = pd.DataFrame([
        {"check": "rows", "dataset": "bss_month", "left": "bss", "right": None, "value": 1_573_000, "match_rate_lr": None, "match_rate_rl": None, "unmatched": None, "note": "mock"},
        {"check": "join", "dataset": "customer→home site", "left": "bss.site", "right": "inventaire_sites.site_code", "value": None, "match_rate_lr": 0.88, "match_rate_rl": 0.97, "unmatched": 412, "note": "mock"},
        {"check": "join", "dataset": "cell→site", "left": "smartcare.cell", "right": "inventaire_cellules.cell_name", "value": None, "match_rate_lr": 0.96, "match_rate_rl": 0.71, "unmatched": 1203, "note": "mock"},
        {"check": "missing", "dataset": "bss_month", "left": "site", "right": None, "value": 0.17, "match_rate_lr": None, "match_rate_rl": None, "unmatched": None, "note": "mock: share empty, mobile"},
    ])
    model_cards = pd.DataFrame([
        {"model": "churn_mobile", "task": "T1", "split": "train ≤ 2026-08, test 2026-09", "metric": "average_precision", "test_score": 0.21, "card_json": json.dumps({"note": "mock"})},
        {"model": "churn_maxbox", "task": "T1", "split": "train ≤ 2026-08, test 2026-09", "metric": "average_precision", "test_score": 0.18, "card_json": json.dumps({"note": "mock"})},
        {"model": "complaints", "task": "T2", "split": "time-ordered 80/20", "metric": "macro_f1", "test_score": 0.55, "card_json": json.dumps({"note": "mock"})},
    ])

    tables = {
        "dim_site": dim_site.drop(columns=["_health", "_cause"]),
        "dim_cell": dim_cell, "dim_customer": dim_customer, "customer_cells": customer_cells,
        "customer_scores": customer_scores, "qos_site_day": qos_site_day, "qos_site_week": qos_site_week,
        "complaints": complaints, "agg_zone_period": agg_zone_period, "priority_sites": priority_sites,
        "quality_report": quality_report, "model_cards": model_cards,
    }
    out.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name, df in tables.items():
        df.to_parquet(out / f"{name}.parquet", index=False, compression="zstd")
        counts[name] = len(df)
    return counts


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "data" / "mock"
    for name, rows in build(target).items():
        print(f"{name:18s} {rows:>8,d}")
    print(f"written to {target}")
