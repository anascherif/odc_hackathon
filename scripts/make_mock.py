"""Mock tables with the real schema, for development without data and as a labelled demo fallback.

    python scripts/make_mock.py [--customers 6000] [--out data/mock]

Everything here is invented. Nothing is read from the real tables: column names and types come from
`config/table_schemas.json`, geography from the public boundary registry. Mock customers are named
`M-000001` (real ones are `C-...`), mock sites `X..` (real ones `Z..`), so a mock screen can never be
mistaken for a real one. Point the app at it with NV_DATA_DIR=<out's parent> and data mode "mock".

The tables a screen reads first are built coherently (the map adds up to the customers): dim_site,
customer_card, customer_scores, triage, agg_zone, priority_sites, timeline_national. The others are
filled column by column with plausible values, enough for a screen to render.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(2026)
CATS = {
    "product": ["mobile", "maxbox"], "state": ["measured", "measured", "partial", "not_evaluated"],
    "verdict": ["network", "customer_side", "customer_side", "device", "undetermined"], "bucket": ["lt10", "lt10", "10_20", "20_35", "ge35"],
    "grid_label": ["very good", "satisfactory", "degraded", "strongly degraded", "critical"], "probable_cause": ["none", "saturation", "coverage", "availability"],
    "cause": ["saturation", "coverage", "availability"], "usage": ["data", "video"], "rat": ["EUTRAN", "NR"], "techno": ["4G", "5G", "3G", "2G"],
    "family": ["technique", "commerciale", "resiliation", "untyped"], "quadrant": ["green and calm", "green but angry", "red and angry", "red but calm"],
    "trajectory": ["steady user", "slowly fading", "growing", "went silent during the year", "dormant all year"],
    "profile": ["steady user", "slowly fading", "growing", "went silent during the year", "dormant all year"],
    "segment": ["S1_silent_line", "S2_stable_no_contact", "S3_stable_first_signs", "S4_occasional_caller", "S5_past_complainer", "S6_recent_complainer", "S7_repeat_complainer", "S8_open_case"],
    "check_result": ["confirmed by measurement", "not confirmed", "not measurable"], "level": ["governorate", "delegation", "site"],
    "offer_name": ["Mock Offer A", "Mock Offer B", "Mock Box 5G"], "type_offre": ["PREPAYE", "HYBRIDE"], "contract_status": ["a", "a", "a", "s"],
    "qos_source": ["cells used", "home site"], "geo_method": ["name"], "kind": ["forecast", "predicted against observed"],
}


def value(col: str, typ: str, n: int, pools: dict) -> np.ndarray:
    c = col.lower()
    for key in ("msisdn", "customer_ref", "site_code", "gov_id", "gov_name", "deleg_id", "deleg_name"):
        if c == key:
            return pools["cust" if key in ("msisdn", "customer_ref") else "site"][key].sample(n, replace=True, random_state=int(RNG.integers(1e9))).values
    if c in ("home_site", "main_site"):
        return pools["site"]["site_code"].sample(n, replace=True, random_state=int(RNG.integers(1e9))).values
    if c in ("cell", "cell_name"):
        return (pools["site"]["site_code"].sample(n, replace=True, random_state=int(RNG.integers(1e9))) + "_C01_1").values
    if c in CATS:
        return RNG.choice(CATS[c], n)
    if "DATE" in typ or "TIMESTAMP" in typ:
        d = pd.to_datetime("2026-11-22") + pd.to_timedelta(RNG.integers(0, 19, n), unit="D")
        return d.date if "DATE" == typ else d
    if typ == "BOOLEAN":
        return RNG.random(n) < 0.3
    if typ == "VARCHAR":
        return np.array([f"mock {col}"] * n)
    if any(k in c for k in ("share", "rate", "_pct", "coverage", "rank_pct", "churn_p", "promise_gap", "rec")) and "per_1000" not in c:
        v = RNG.beta(2, 8, n) * (100 if c.endswith("_pct") and "rank" not in c else 1)
    elif any(k in c for k in ("qoe", "qos", "behaviour", "global", "score", "note", "availability", "saturation", "coverage_", "b_", "data_", "video_", "voice_", "access_", "p10", "p50", "p90", "mean_")):
        v = np.clip(RNG.normal(80, 12, n), 0, 100)
    elif "tnd" in c:
        v = RNG.gamma(2, 20, n)
    else:
        v = RNG.gamma(2, 6, n)
    return np.round(v).astype("int64") if typ in ("BIGINT", "INTEGER", "HUGEINT", "UBIGINT") else v


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--customers", type=int, default=6000)
    ap.add_argument("--out", default=str(REPO / "data" / "mock"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    schemas = json.loads((REPO / "config" / "table_schemas.json").read_text())
    reg = json.loads((REPO / "frontend" / "public" / "geo" / "admin_registry.json").read_text())

    # ---- sites: 4 per delegation, around the delegation's centre
    rows = []
    for d in reg["delegations"]:
        for k in range(4):
            rows.append({"site_code": f"X{d['deleg_id'][2:4]}_{len(rows):04d}", "gouvernorat": d["gov_name"], "ville": d["deleg_name"],
                         "latitude": d["center_lat"] + RNG.normal(0, 0.02), "longitude": d["center_lon"] + RNG.normal(0, 0.02), "technos": "2G/3G/4G/5G",
                         "cellules_2g": 3, "cellules_3g": 6, "cellules_4g": 12, "cellules_5g": 3, "gov_id": d["gov_id"], "gov_name": d["gov_name"],
                         "deleg_id": d["deleg_id"], "deleg_name": d["deleg_name"], "geo_method": "name"})
    sites = pd.DataFrame(rows); sites["map_lon"], sites["map_lat"] = sites["longitude"], sites["latitude"]
    site_quality = pd.Series(np.clip(RNG.normal(0, 1, len(sites)), -2.5, 2.5), index=sites["site_code"])       # some sites are worse than others

    # ---- customers: coherent scores
    n = a.customers
    cust = pd.DataFrame({"msisdn": [f"MOCK_{i:012d}" for i in range(n)], "customer_ref": [f"M-{i + 1:06d}" for i in range(n)],
                         "product": RNG.choice(["mobile", "maxbox"], n, p=[0.45, 0.55]), "site_code": sites["site_code"].sample(n, replace=True, random_state=1).values})
    cust = cust.merge(sites[["site_code", "gov_id", "gov_name", "deleg_id", "deleg_name"]], on="site_code")
    sq = site_quality.loc[cust["site_code"]].values
    cust["qos"] = np.clip(92 + 4 * sq + RNG.normal(0, 3, n), 40, 100)
    cust["qoe"] = np.clip(80 + 5 * sq + RNG.normal(0, 11, n), 5, 100)
    cust["behaviour"] = np.clip(RNG.normal(np.where(cust["product"] == "maxbox", 83, 62), 18, n), 0, 100)
    has_qoe = RNG.random(n) < 0.7
    cust.loc[~has_qoe, "qoe"] = np.nan
    cust["state"] = np.where(has_qoe, "measured", "partial")
    cust["global"] = np.where(has_qoe, 0.4 * cust["behaviour"] + 0.2 * cust["qos"] + 0.4 * cust["qoe"], (0.4 * cust["behaviour"] + 0.2 * cust["qos"]) / 0.6)
    cust["grid_label"] = pd.cut(cust["global"], [-1, 50, 65, 80, 90, 101], labels=["critical", "strongly degraded", "degraded", "satisfactory", "very good"]).astype(str)
    cust["in_bss"] = 1
    bad = cust["qoe"] < 65
    cust["verdict"] = np.where(bad, np.where(sq < -0.8, "network", RNG.choice(["customer_side", "customer_side", "device", "undetermined"], n)), None)
    cust["churn_p"] = np.clip(RNG.beta(1, 30, n) * (1 + (cust["global"] < 65)), 0, 1)
    cust["value_month_tnd"] = np.where(cust["product"] == "maxbox", 64.9, RNG.gamma(2, 6, n))
    grav = np.select([cust["qoe"].isna() | (cust["qoe"] >= 80), cust["qoe"] >= 65, cust["qoe"] >= 50], [0, 0.5, 1.0], 2.0)
    cust["gravity"], cust["priority_tnd"] = grav, 12 * cust["value_month_tnd"] * cust["churn_p"] * (1 + grav)
    pools = {"cust": cust, "site": sites}

    con = duckdb.connect()
    con.register("c", cust)
    agg = []
    for level, zid, zname, parent in (("national", "'TN'", "'Tunisia'", "NULL"), ("governorate", "gov_id", "any_value(gov_name)", "'TN'"),
                                      ("delegation", "deleg_id", "any_value(deleg_name)", "any_value(gov_id)"), ("site", "site_code", "site_code", "any_value(deleg_id)")):
        for prod, grp in (("product", ", product"), ("'all'", "")):
            agg.append(con.execute(f"""SELECT '{level}' AS level, {zid} AS zone_id, {zname} AS zone_name, {parent} AS parent_id, {prod} AS product, count(*) AS customers,
                count(*) FILTER (state = 'measured') AS measured, count(*) FILTER (state = 'partial') AS partial,
                count(*) FILTER (state = 'measured' AND "global" < 65) AS below_65,
                count(*) FILTER (state = 'measured' AND "global" < 65) * 1.0 / nullif(count(*) FILTER (state = 'measured'), 0) AS share_below_65,
                avg("global") FILTER (state = 'measured') AS mean_score, count(qoe) AS qoe_measured, count(*) FILTER (qoe < 65) AS qoe_below_65,
                count(*) FILTER (qoe < 65) * 1.0 / nullif(count(qoe), 0) AS qoe_share_below_65, avg(qoe) AS mean_qoe, avg(qos) AS mean_qos, avg(behaviour) AS mean_behaviour,
                count(*) FILTER (verdict = 'network') AS verdict_network, count(*) FILTER (verdict = 'device') AS verdict_device,
                count(*) FILTER (verdict = 'customer_side') AS verdict_customer_side, count(*) FILTER (verdict = 'undetermined') AS verdict_undetermined
                FROM c GROUP BY {zid}{grp}""").df())
    agg = pd.concat(agg, ignore_index=True)
    agg["bucket"] = np.select([agg["measured"] == 0, agg["share_below_65"] < 0.10, agg["share_below_65"] < 0.20, agg["share_below_65"] < 0.35], ["not_evaluated", "lt10", "10_20", "20_35"], "ge35")
    coherent = {"dim_site": sites, "customer_card": cust, "customer_scores": cust, "triage": cust[bad.values], "agg_zone": agg,
                "priority_customers": cust, "churn_scores": cust.assign(at_risk=1, churn_rank_pct=cust["churn_p"].rank(pct=True), churn_reasons="[]")}
    days = pd.date_range("2026-02-14", "2027-01-07", freq="D")
    base = 91 + 1.5 * np.sin(np.arange(len(days)) / 20) - 12 * np.exp(-((np.arange(len(days)) - 157) / 6.0) ** 2) + RNG.normal(0, 0.4, len(days))
    fc = days > pd.Timestamp("2026-12-10")
    coherent["timeline_national"] = pd.DataFrame({"date": days.date, "qos": np.where(fc, np.nan, base), "share_sites_below_65": np.where(fc, np.nan, np.clip((92 - base) / 60, 0, 1)),
                                                  "forecast_p10": np.where(fc, base - 3, np.nan), "forecast_p50": np.where(fc, base, np.nan), "forecast_p90": np.where(fc, base + 2, np.nan),
                                                  "is_forecast": fc.astype(int), "events": None})

    written = 0
    for table, cols in schemas.items():
        src = coherent.get(table)
        m = len(src) if src is not None else {"quality_report": 40, "model_cards": 9}.get(table, 800)
        df = pd.DataFrame({name: (src[name].values if src is not None and name in src.columns else value(name, typ, m, pools)) for name, typ in cols})
        df.to_parquet(out / "marts" / f"{table}.parquet", index=False) if (out / "marts").mkdir(parents=True, exist_ok=True) is None else None
        written += 1
    print(f"mock tables written: {written} under {out / 'marts'}  ({n} invented customers, {len(sites)} invented sites)")


if __name__ == "__main__":
    main()
