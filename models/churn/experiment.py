"""Churn experiments on the two time backtests: which feature groups earn their place.

    python -m models.churn.experiment

Also answers Gate A of the plan: does the home site's network history improve churn prediction?
"""
from __future__ import annotations

import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from models.churn.train import DROP, LINES, PARAMS, load
from pipeline.common import paths


def groups(cols: list[str]) -> dict[str, list[str]]:
    net = [c for c in cols if c.startswith(("s4_", "s5_", "s3_", "s2_", "h_"))]
    fam = [c for c in cols if c.startswith(("c_typed", "c_tech", "c_com", "c_res", "c_days")) or c in ("months_since_tech", "months_since_res", "months_since_contact")]
    ctx = [c for c in cols if c in ("site_churn_rate_now", "site_customers", "site_active_share", "offer_churn_rate_now")]
    lag = [c for c in cols if c.endswith(("_lag2", "_mean6")) or c in ("data_vs_mean6", "data_delta2")]
    base = [c for c in cols if c not in set(net + fam + ctx + lag)]
    return {"base": base, "network": net, "families": fam, "site_context": ctx, "long_lags": lag}


def run(tr, te, feats, params=PARAMS, seeds=(7,)):
    p = np.zeros(len(te))
    its = []
    for s in seeds:
        m = lgb.train({**params, "seed": s, "metric": "average_precision"}, lgb.Dataset(tr[feats], tr["label_next"]), 3000,
                      valid_sets=[lgb.Dataset(te[feats], te["label_next"])], callbacks=[lgb.early_stopping(150, verbose=False)])
        p += m.predict(te[feats]) / len(seeds)
        its.append(m.best_iteration)
    return float(average_precision_score(te["label_next"], p)), p, int(np.mean(its))


def main() -> None:
    df = load()
    train_ids = set(pd.read_parquet(paths.SLIM / "task_churn_train.parquet")["msisdn"])
    cols = [c for c in df.columns if c not in DROP]
    g = groups(cols)
    lab = df[df["label_next"].notna()]
    variants = {
        "base": g["base"],
        "+long_lags": g["base"] + g["long_lags"],
        "+families": g["base"] + g["families"],
        "+site_context": g["base"] + g["site_context"],
        "+network (Gate A)": g["base"] + g["network"],
        "all": cols,
        "all - network": [c for c in cols if c not in g["network"]],
    }
    out = {}
    keep = {}
    for key, line in LINES.items():
        d = lab[lab["ligne_pdt"] == line]
        b_tr, b_te = d[d["as_of"] <= 202608], d[(d["as_of"] == 202609) & d["msisdn"].isin(train_ids)]
        a_tr, a_te = d[d["as_of"] <= 202607], d[d["as_of"] == 202608]
        out[key] = {}
        for name, feats in variants.items():
            ap_b, p, it = run(b_tr, b_te, feats)
            ap_a, _, _ = run(a_tr, a_te, feats)
            out[key][name] = {"B_oct": round(ap_b, 4), "A_sep": round(ap_a, 4), "rounds": it, "n_features": len(feats)}
            keep[(key, name)] = (b_te["label_next"].values, p)
            print(f"[{key}] {name:20s} B(Oct)={ap_b:.4f} A(Sep)={ap_a:.4f} feats={len(feats)} rounds={it}", flush=True)
        # training also on the panel after the target month (train customers have October and November rows)
        fut = df[(df["ligne_pdt"] == line) & (df["as_of"] == 202609) & df["label_next"].notna()]
        ap, _, _ = run(pd.concat([a_tr, fut]), a_te, cols)
        out[key]["all + later panel (test on Sep)"] = {"A_sep": round(ap, 4)}
        print(f"[{key}] all + later panel     A(Sep)={ap:.4f}", flush=True)
        # a few model sizes on the full feature set
        for tag, over in {"leaves31_min400": dict(num_leaves=31, min_data_in_leaf=400),
                          "leaves127_min100": dict(num_leaves=127, min_data_in_leaf=100),
                          "lr0.02": dict(learning_rate=0.02),
                          "feat0.5": dict(feature_fraction=0.5)}.items():
            ap_b, _, it = run(b_tr, b_te, cols, {**PARAMS, **over})
            out[key][f"all | {tag}"] = {"B_oct": round(ap_b, 4), "rounds": it}
            print(f"[{key}] all | {tag:16s} B(Oct)={ap_b:.4f} rounds={it}", flush=True)
        ap5, p5, _ = run(b_tr, b_te, cols, seeds=(7, 11, 23, 42, 99))
        out[key]["all | 5 seeds"] = {"B_oct": round(ap5, 4)}
        keep[(key, "all5")] = (b_te["label_next"].values, p5)
        print(f"[{key}] all | 5 seeds          B(Oct)={ap5:.4f}", flush=True)
    for name in ("base", "all", "all5"):
        y = np.concatenate([keep[(k, name)][0] for k in LINES]); p = np.concatenate([keep[(k, name)][1] for k in LINES])
        out[f"both_lines_{name}"] = round(float(average_precision_score(y, p)), 4)
        print(f"[both] {name:6s} B(Oct)={out[f'both_lines_{name}']:.4f}")
    (paths.MODELS / "cards").mkdir(parents=True, exist_ok=True)
    (paths.MODELS / "cards" / "churn_experiments.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
