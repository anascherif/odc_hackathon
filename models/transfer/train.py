"""M7. KPI-to-QoE transfer model for the digital twin (plan idea 1, step 3).

    python -m models.transfer.train

Question it answers: when a cell's network KPIs change, how do the QoE notes of the sessions on
that cell change? One row per cell and day where both exist (the SmartCare days, 22 November to
10 December; daily KPIs cover them all, so Gate B of the plan passes).

Targets: the throughput, latency and reliability notes of the cell's sessions that day (0 to 100).
Inputs: the cell's daily KPIs. The model is constrained to be monotone: more load, more users or
more drops never improve a note; more throughput or better radio quality never lower it.
Checked twice: on the last days (held out in time) and on held-out sites.
"""
from __future__ import annotations

import time

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from models.common.cards import write_card
from pipeline.common import paths
from pipeline.common.db import connect

# feature -> direction of its effect on every note (+1 helps, -1 hurts)
# Sessions on 5G carry the name of their 4G anchor cell, so a 5G row has the anchor cell's 4G KPIs
# plus the 5G KPIs of the same site (mean of its 5G cells that day).
FEATURES = {
    "4g": {"dl_prb_load_pct": -1, "ul_prb_load_pct": -1, "dl_user_thr_mbps": 1, "avg_cqi": 1, "drop_rate_pct": -1,
           "avg_rrc_users": -1, "dl_radio_delay_ms": -1, "avg_ue_queued_dl": -1, "cssr_pct": 1},
    "5g": {"dl_prb_load_pct": -1, "avg_cqi": 1, "avg_rrc_users": -1, "drop_rate_pct": -1,
           "d5_prb": -1, "d5_thr": 1, "d5_drop": -1, "d5_access": 1, "d5_users": -1},
}
RAT = {"4g": "EUTRAN", "5g": "NR"}
TARGETS = {"throughput": ("thr_g", "thr_d", "thr_e"), "latency": ("lat_g", "lat_d", "lat_e"), "reliability": ("rel_g", "rel_d", "rel_e")}
MIN_EVENTS = 30
PARAMS = dict(objective="regression", learning_rate=0.05, num_leaves=15, min_data_in_leaf=100, feature_fraction=0.9,
              lambda_l2=5.0, verbose=-1, num_threads=8, seed=7, monotone_constraints_method="advanced")


def load(techno: str) -> pd.DataFrame:
    con = connect(threads=6)
    k_cols = [c for c in FEATURES[techno] if not c.startswith("d5_")]
    s_cols = [c for c in FEATURES[techno] if c.startswith("d5_")]
    feats = ", ".join([f"k.{c}" for c in k_cols] + [f"sd.{c}" for c in s_cols])
    site = "coalesce(c.site_code, left(q.cell, 8))"
    return con.execute(f"""
      WITH q AS (
        SELECT cell, day, sum(sessions) AS sessions, sum(customers) AS customers,
               {", ".join(f"sum({c}) AS {c}" for t in TARGETS.values() for c in t)}
        FROM '{paths.mart('qoe_cell_daily')}' WHERE rat = '{RAT[techno]}' GROUP BY 1, 2
      )
      SELECT q.*, {feats}, {site} AS site_code
      FROM q JOIN '{paths.SLIM}/kpi_daily/kpi_radio_4g_daily.parquet' k ON k.cell = q.cell AND k.date = q.day
      LEFT JOIN '{paths.mart('dim_cell')}' c ON c.cell_name = q.cell
      LEFT JOIN '{paths.FEATURES}/site_day.parquet' sd ON sd.site_code = {site} AND sd.date = q.day""").df()


def wmae(y, p, w) -> float:
    return float(np.sum(w * np.abs(y - p)) / np.sum(w))


def wr2(y, p, w) -> float:
    m = np.sum(w * y) / np.sum(w)
    return float(1 - np.sum(w * (y - p) ** 2) / np.sum(w * (y - m) ** 2))


def main() -> None:
    t0 = time.time()
    card: dict = {"unit": "cell x day", "min_events_per_row": MIN_EVENTS, "technologies": {}}
    for techno, spec in FEATURES.items():
        df = load(techno)
        feats = list(spec)
        mono = [spec[f] for f in feats]
        res = {"rows": int(len(df)), "cells": int(df["cell"].nunique()), "days": int(df["day"].nunique()), "targets": {}}
        last_days = sorted(df["day"].unique())[-4:]
        for name, (g, d, e) in TARGETS.items():
            x = df[df[e] >= MIN_EVENTS].copy()
            x["y"] = 100.0 * (x[g] + 0.5 * x[d]) / x[e]
            w = np.sqrt(x[e].values)
            params = {**PARAMS, "monotone_constraints": mono}
            # A. held out in time
            tr, te = x[~x["day"].isin(last_days)], x[x["day"].isin(last_days)]
            m = lgb.train(params, lgb.Dataset(tr[feats], tr["y"], weight=np.sqrt(tr[e].values)), 400)
            p = m.predict(te[feats])
            time_res = {"mae": wmae(te["y"].values, p, np.sqrt(te[e].values)), "r2": wr2(te["y"].values, p, np.sqrt(te[e].values)),
                        "mae_of_predicting_the_mean": wmae(te["y"].values, np.full(len(te), np.average(tr["y"], weights=np.sqrt(tr[e].values))), np.sqrt(te[e].values))}
            # B. held-out sites
            oof = np.zeros(len(x))
            for a, b in GroupKFold(5).split(x, groups=x["site_code"]):
                mm = lgb.train(params, lgb.Dataset(x.iloc[a][feats], x.iloc[a]["y"], weight=w[a]), 400)
                oof[b] = mm.predict(x.iloc[b][feats])
            resid = x["y"].values - oof
            site_res = {"mae": wmae(x["y"].values, oof, w), "r2": wr2(x["y"].values, oof, w),
                        "residual_p10": float(np.quantile(resid, 0.10)), "residual_p90": float(np.quantile(resid, 0.90))}
            final = lgb.train(params, lgb.Dataset(x[feats], x["y"], weight=w), 400)
            (paths.MODELS / "transfer").mkdir(parents=True, exist_ok=True)
            joblib.dump({"model": final, "features": feats, "monotone": mono, "residual_p10": site_res["residual_p10"], "residual_p90": site_res["residual_p90"]},
                        paths.MODELS / "transfer" / f"transfer_{techno}_{name}.joblib")
            imp = pd.Series(final.feature_importance("gain"), index=feats).sort_values(ascending=False)
            res["targets"][name] = {"rows": int(len(x)), "mean_note": float(np.average(x["y"], weights=w)), "held_out_days": time_res, "held_out_sites": site_res,
                                    "top_inputs": [(f, round(float(v / imp.sum()), 3)) for f, v in imp.head(4).items()]}
            print(f"[{techno}] {name:12s} rows={len(x):>7,} mean={res['targets'][name]['mean_note']:.1f} | held-out days MAE={time_res['mae']:.2f} "
                  f"(mean-only {time_res['mae_of_predicting_the_mean']:.2f}) R2={time_res['r2']:.3f} | held-out sites MAE={site_res['mae']:.2f} R2={site_res['r2']:.3f}", flush=True)
        card["technologies"][techno] = res
    card["seconds"] = round(time.time() - t0, 1)
    write_card("transfer", card)


if __name__ == "__main__":
    main()
