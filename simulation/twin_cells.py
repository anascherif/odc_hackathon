"""Digital twin, per-cell engine (B6, Mindctrll, origin/ai 6305a71), used by the app in real mode.

Changes for the app: config from config/ai/, per-cell KPIs from marts/kpi_cell_window.parquet when the
daily KPI file is not on the machine, and site KPI averages before/after in the result.

Digital twin: test a fix on a site before touching the network (plan idea 1).

    from simulation.twin import simulate
    simulate("Z55_0055", "load_rebalancing")

The chain, each step explicit:
  1. fix -> new KPIs of the site's 4G cells      reference recovery rates, then physical bounds
  2. new KPIs -> network score (QoS)             same thresholds as the engine (config/thresholds.yaml)
  3. new KPIs -> QoE notes of each cell          the trained, monotone transfer model (4G sessions only)
  4. cell notes -> each customer's QoE           applied as a difference, weighted by the customer's own sessions
  5. customers below 65, customers helped, value of the customers brought above 65

What the twin does NOT claim, because the data does not support it:
  - churn avoided: home-site network history does not improve churn prediction (Gate A failed)
  - any gain on 5G sessions: no measurable link between KPIs and 5G session quality
  - any gain for customers whose bad experience is probably on the device or customer side
Every result is a hypothesis, given as a range: from half of the reference recovery rate to the full rate.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import duckdb
import joblib
import numpy as np
import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("NV_DATA_DIR", REPO / "data"))
M, SLIM = (DATA / "marts").as_posix(), DATA / "slim"
WINDOW = ("2026-11-22", "2026-12-10")
KPI = ["dl_prb_load_pct", "ul_prb_load_pct", "dl_user_thr_mbps", "avg_cqi", "drop_rate_pct", "avg_rrc_users",
       "dl_radio_delay_ms", "avg_ue_queued_dl", "cssr_pct", "intra_ho_sr_pct", "integrity_pct"]


@lru_cache
def _cfg():
    cfg = REPO / "config" / "ai"
    return (yaml.safe_load((cfg / "fix_catalog.yaml").read_text(encoding="utf-8")),
            yaml.safe_load((cfg / "thresholds.yaml").read_text(encoding="utf-8")))


@lru_cache
def _models():
    return {d: joblib.load(DATA / "models" / "transfer" / f"transfer_4g_{d}.joblib") for d in ("throughput", "latency", "reliability")}


def fixes() -> list[dict]:
    cat, _ = _cfg()
    return [{"fix": k, **v, "cost_is_an_assumption": True} for k, v in cat["fixes"].items()]


def _apply_fix(cells: pd.DataFrame, fix: dict, strength: float, bounds: dict) -> pd.DataFrame:
    """Step 1. New KPIs of the cells in scope. `strength` scales the recovery rate (1 = full, 0.5 = half)."""
    after = cells.copy()
    rr = fix["recovery"] * strength
    in_scope = np.ones(len(cells), bool) if fix["scope"] == "all" else ((cells["dl_prb_load_pct"] > 50) | (cells["dl_user_thr_mbps"] < 5)).values
    after.loc[in_scope, "dl_prb_load_pct"] *= (1 - rr)
    after.loc[in_scope, "ul_prb_load_pct"] *= (1 - rr)
    after.loc[in_scope, "avg_rrc_users"] *= (1 - rr)
    after.loc[in_scope, "avg_ue_queued_dl"] *= (1 - rr)
    after.loc[in_scope, "dl_user_thr_mbps"] *= (1 + rr)
    for col, (lo, hi) in bounds.items():
        after[col] = after[col].clip(lo, hi)
    after["in_scope"] = in_scope
    return after


def _qos(cells: pd.DataFrame, T: dict) -> dict:
    """Step 2. Site network score from its 4G cells, with the engine's thresholds and family weights."""
    rules, fam_w = T["qos"]["kpis"]["4g"]["rules"], T["qos"]["family_weights"]
    w = cells["avg_rrc_users"].clip(lower=1).values
    notes: dict[str, list] = {}
    for fam, col, good, deg, higher in rules:
        v = cells[col].values
        ok = ~np.isnan(v)
        cls = np.where(v >= good, 1.0, np.where(v >= deg, 0.5, 0.0)) if higher else np.where(v <= good, 1.0, np.where(v <= deg, 0.5, 0.0))
        if ok.any():
            notes.setdefault(fam, []).append((100 * np.sum(w[ok] * cls[ok]), np.sum(w[ok])))
    fam = {f: sum(a for a, _ in v) / sum(b for _, b in v) for f, v in notes.items()}
    score = sum(fam[f] * fam_w[f] for f in fam) / sum(fam_w[f] for f in fam)
    return {"qos": round(score, 1), **{f: round(v, 1) for f, v in fam.items()}}


def _notes(cells: pd.DataFrame) -> pd.DataFrame:
    """Step 3. Predicted QoE notes of each cell's 4G sessions."""
    out = cells[["cell"]].copy()
    for dim, pack in _models().items():
        out[dim] = pack["model"].predict(cells[pack["features"]])
    return out


def simulate(site: str, fix_name: str, cost_tnd: float | None = None) -> dict:
    cat, T = _cfg()
    if fix_name not in cat["fixes"]:
        return {"error": f"unknown fix '{fix_name}'. Available: {list(cat['fixes'])}"}
    fix = cat["fixes"][fix_name]
    con = duckdb.connect()
    con.execute("SET threads=4")
    daily = SLIM / "kpi_daily" / "kpi_radio_4g_daily.parquet"
    if daily.exists():
        cells = con.execute(f"""
          SELECT k.cell, {", ".join(f"avg(k.{c}) AS {c}" for c in KPI)}, count(*) AS days
          FROM '{daily.as_posix()}' k JOIN '{M}/dim_cell.parquet' c ON c.cell_name = k.cell
          WHERE c.site_code = ? AND k.date BETWEEN DATE '{WINDOW[0]}' AND DATE '{WINDOW[1]}' GROUP BY 1""", [site]).df()
    else:  # same averages, precomputed per cell over the window (scripts/fetch_marts.sh)
        cells = con.execute(f"""SELECT cell, {", ".join(KPI)}, days FROM '{M}/kpi_cell_window.parquet' WHERE site_code = ?""", [site]).df()
    cells = cells.dropna(subset=["dl_prb_load_pct", "dl_user_thr_mbps"])
    if cells.empty:
        return {"error": f"site '{site}' has no 4G KPI in the window, so the fix cannot be simulated"}
    # customers of the site: their sessions per cell and technology, their scores and verdict
    cust = con.execute(f"""
      WITH sc AS (SELECT r.msisdn, r.cell, r.rat, r.sessions FROM '{M}/customer_cell_rat.parquet' r
                  WHERE r.msisdn IN (SELECT msisdn FROM '{M}/customer_scores.parquet' WHERE site_code = ?)),
           tot AS (SELECT msisdn, sum(sessions) AS total FROM sc GROUP BY 1)
      SELECT sc.msisdn, sc.cell, sc.rat, sc.sessions, tot.total FROM sc JOIN tot USING (msisdn)""", [site]).df()
    base = con.execute(f"""
      SELECT s.msisdn, s.customer_ref, s.product, s.state, s.global, s.qoe, s.qos, s.behaviour, s.qoe_data, s.qoe_voice, s.qoe_video, s.qoe_access,
             t.verdict, p.value_month_tnd
      FROM '{M}/customer_scores.parquet' s LEFT JOIN '{M}/triage.parquet' t USING (msisdn)
      LEFT JOIN '{M}/priority_customers.parquet' p USING (msisdn) WHERE s.site_code = ?""", [site]).df()
    dw = T["qoe"]["data"]["weights"]
    uw = T["qoe"]["usage_weights"]
    gw = T["global_weights"]
    before_notes = _notes(cells)
    qos_before = _qos(cells, T)

    def run(strength: float) -> dict:
        after = _apply_fix(cells, fix, strength, cat["bounds"])
        delta = _notes(after).set_index("cell")[["throughput", "latency", "reliability"]] - before_notes.set_index("cell")[["throughput", "latency", "reliability"]]
        delta = delta.clip(lower=0)                         # a fix never lowers a note (the model is monotone; this guards rounding)
        d = cust[cust["rat"] == "EUTRAN"].merge(delta.reset_index(), on="cell", how="inner")
        d["share"] = d["sessions"] / d["total"]
        for dim in ("throughput", "latency", "reliability"):
            d[dim] = d[dim] * d["share"]
        g = d.groupby("msisdn")[["throughput", "latency", "reliability", "share"]].sum()
        g["d_data"] = (g["throughput"] * dw["throughput"] + g["latency"] * dw["latency"] + g["reliability"] * dw["reliability"]) / 100
        b = base.merge(g[["d_data", "throughput", "share"]].rename(columns={"throughput": "d_thr", "share": "share_4g_on_site"}), left_on="msisdn", right_index=True, how="left").fillna({"d_data": 0, "d_thr": 0, "share_4g_on_site": 0})
        # usage weights actually used for each customer (only the usages that were evaluated)
        mob = b["product"] == "mobile"
        w_tot = np.where(mob, b["qoe_data"].notna() * uw["mobile"]["data"] + b["qoe_voice"].notna() * uw["mobile"]["voice"] + b["qoe_video"].notna() * uw["mobile"]["video"],
                         b["qoe_data"].notna() * uw["maxbox"]["data"] + b["qoe_access"].notna() * uw["maxbox"]["access"] + b["qoe_video"].notna() * uw["maxbox"]["video"])
        w_data = np.where(mob, uw["mobile"]["data"], uw["maxbox"]["data"])
        d_qoe = np.where(w_tot > 0, b["d_data"] * w_data / np.where(w_tot > 0, w_tot, 1), 0.0)
        # Maxbox access: its throughput dimension moves with the same throughput note
        acc_w = T["qoe"]["access"]["weights"]["throughput"] / 100
        d_qoe = d_qoe + np.where((~mob) & b["qoe_access"].notna() & (w_tot > 0), b["d_thr"] * acc_w * uw["maxbox"]["access"] / np.where(w_tot > 0, w_tot, 1), 0.0)
        # a fix on the network does not help a problem that is probably on the device or the customer side
        blocked = b["verdict"].isin(["device", "customer_side"]).values
        d_qoe = np.where(blocked | b["qoe"].isna().values, 0.0, d_qoe)
        qoe_after = (b["qoe"] + d_qoe).clip(upper=100)
        global_after = np.where(b["state"] == "measured", b["global"] + gw["qoe"] * d_qoe + gw["qos"] * (_qos(after, T)["qos"] - qos_before["qos"]) * 0, b["global"])
        unhappy = (b["qoe"] < 65).values
        helped = unhappy & (d_qoe >= 1.0)
        lifted = unhappy & (qoe_after >= 65).values
        g_lifted = (b["state"] == "measured").values & (b["global"] < 65).values & (global_after >= 65)
        return {
            "kpi_after": {"prb": float(after["dl_prb_load_pct"].mean()), "thr": float(after["dl_user_thr_mbps"].mean())},
            "qos_after": _qos(after, T), "cells_in_scope": int(after["in_scope"].sum()),
            "qoe_below_65_after": int((qoe_after < 65).sum()), "global_below_65_after": int(((b["state"] == "measured").values & (global_after < 65)).sum()),
            "customers_helped": int(helped.sum()), "customers_brought_above_65_qoe": int(lifted.sum()),
            "customers_brought_above_65_global": int(g_lifted.sum()),
            "value_exposed_tnd_per_year": float(12 * b.loc[lifted | g_lifted, "value_month_tnd"].fillna(0).sum()),
            "mean_qoe_gain_of_helped": float(d_qoe[helped].mean()) if helped.any() else 0.0,
        }

    low, high = run(0.5), run(1.0)
    unhappy = base[base["qoe"] < 65]
    total_sessions = cust.groupby("rat")["sessions"].sum()
    share_5g = float(total_sessions.get("NR", 0) / max(total_sessions.sum(), 1))
    cost = float(cost_tnd if cost_tnd is not None else fix["cost_tnd"])
    rng = lambda k, nd=0: [round(min(low[k], high[k]), nd), round(max(low[k], high[k]), nd)]
    return {
        "label": "simulation, hypothesis", "site": site, "fix": fix_name, "fix_label": fix["label"],
        "recovery_rate_reference": fix["recovery"], "range_meaning": "from half of the reference recovery rate to the full rate",
        "cells_4g": int(len(cells)), "cells_in_scope": high["cells_in_scope"],
        "site_kpis": {"prb_before": float(cells["dl_prb_load_pct"].mean()), "thr_before": float(cells["dl_user_thr_mbps"].mean()),
                      "cqi": float(cells["avg_cqi"].mean()),
                      "prb_after_range": [high["kpi_after"]["prb"], low["kpi_after"]["prb"]],
                      "thr_after_range": [low["kpi_after"]["thr"], high["kpi_after"]["thr"]]},
        "before": {"network_score": qos_before, "customers_measured": int(base["qoe"].notna().sum()),
                   "customers_qoe_below_65": int(len(unhappy)),
                   "customers_global_below_65": int(((base["state"] == "measured") & (base["global"] < 65)).sum()),
                   "unhappy_by_probable_verdict": unhappy["verdict"].fillna("not triaged").value_counts().to_dict()},
        "after": {"network_score_range": [low["qos_after"]["qos"], high["qos_after"]["qos"]],
                  "saturation_note_range": [low["qos_after"].get("saturation"), high["qos_after"].get("saturation")],
                  "customers_qoe_below_65_range": rng("qoe_below_65_after")[::-1],
                  "customers_global_below_65_range": rng("global_below_65_after")[::-1]},
        "customers_helped_range": rng("customers_helped"), "of_unhappy_customers": int(len(unhappy)),
        "customers_brought_above_65_range": rng("customers_brought_above_65_qoe"),
        "mean_qoe_gain_of_helped_range": rng("mean_qoe_gain_of_helped", 1),
        "value_exposed_tnd_per_year_range": rng("value_exposed_tnd_per_year"),
        "fix_cost_tnd": cost, "fix_cost_is_an_assumption": True, "capex": fix["capex"],
        "not_estimated": {"share_of_site_sessions_on_5g": round(share_5g, 2),
                          "why": "no measurable link between network KPIs and the quality of 5G sessions in the data",
                          "churn": "not estimated: site network history does not improve churn prediction"},
        "method": "fix -> KPIs (reference recovery rates, physical bounds) -> QoS (engine thresholds) -> QoE (transfer model, 4G sessions) -> customers",
    }
