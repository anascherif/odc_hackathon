"""T1 with later-dated data: several model variants on the same frame, blended on out-of-fold predictions.

    python -m models.churn.later_ensemble

Same data as models/churn/later_data.py (September BSS row, calendar months, clean panel score, session parameters of
22 November to 10 December), plus the device seen in the sessions. Each variant is validated on the same 5 folds of train
customers; the blend is a forward selection of variants on the out-of-fold average precision of both lines together.
"""
from __future__ import annotations

import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score as AP
from sklearn.model_selection import StratifiedKFold

from models.churn.direct import calendar_columns
from models.churn.later_data import PARAMS, session_parameters
from models.churn.train import DROP, EXCLUDED, LINES, load
from models.churn.with_smartcare import clean_scores
from models.common.cards import write_card
from models.common.submission import write_submission
from pipeline.common import paths


def main() -> None:
    t0 = time.time()
    full = load()
    base_all = [c for c in full.columns if c not in DROP and not c.startswith(EXCLUDED)]
    df = full[full["as_of"] == 202609].copy()
    df["p_clean"] = clean_scores(full, base_all)
    wide, ups = calendar_columns(), session_parameters()
    dev = pd.read_parquet(paths.mart("customer_device"))[["msisdn", "device_brand", "device_model", "device_os", "device_models"]]
    df = df.merge(wide, on="msisdn", how="left").merge(ups, on="msisdn", how="left").merge(dev, on="msisdn", how="left")
    df["up_seen"] = df["up_seen"].fillna(0)
    for c in ("device_brand", "device_model", "device_os"):
        top = df[c].value_counts()
        df[c] = df[c].where(df[c].isin(top[top >= 200].index)).astype("category")      # rare devices grouped as missing
    df["is_mobile"] = (df["ligne_pdt"] == "Mobile").astype(int)
    up_cols = [c for c in ups.columns if c != "msisdn"]
    cal = [c for c in wide.columns if c != "msisdn"]
    core = base_all + cal + ["p_clean"] + up_cols
    device = ["device_brand", "device_model", "device_os", "device_models"]
    train = pd.read_parquet(paths.SLIM / "task_churn_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_churn_test.parquet")
    tr = train[["msisdn", "churn_oct"]].merge(df, on="msisdn", how="inner").reset_index(drop=True)
    te = test[["msisdn"]].merge(df, on="msisdn", how="left").reset_index(drop=True)
    y = tr["churn_oct"].values
    mob_tr, mob_te = (tr["ligne_pdt"] == "Mobile").values, (te["ligne_pdt"] == "Mobile").values
    folds = list(StratifiedKFold(5, shuffle=True, random_state=7).split(tr, y.astype(str) + tr["ligne_pdt"].astype(str)))
    print(f"frame ready: train {len(tr):,} test {len(te):,} features {len(core)}  {time.time() - t0:,.0f}s", flush=True)

    variants = {
        "base": (core, {}, False),
        "device": (core + device, {}, False),
        "big trees": (core, {"num_leaves": 63, "min_data_in_leaf": 50}, False),
        "small trees": (core + device, {"num_leaves": 15, "min_data_in_leaf": 200, "feature_fraction": 0.3}, False),
        "no panel score": ([c for c in core if c != "p_clean"] + device, {}, False),
        "random splits": (core + device, {"extra_trees": True}, False),
        "one model, both lines": (core + device + ["is_mobile"], {}, True),
    }
    oofs, tests, scores = {}, {}, {}
    for name, (feats, extra, joint) in variants.items():
        p = {**PARAMS, **extra}
        oof, ts = np.zeros(len(tr)), np.zeros(len(te))
        groups = [(np.ones(len(tr), bool), np.ones(len(te), bool))] if joint else [(mob_tr, mob_te), (~mob_tr, ~mob_te)]
        for xm, tm in groups:
            its = []
            for a, b in folds:
                a, b = a[xm[a]], b[xm[b]]
                for sd in (7, 11):
                    m = lgb.train({**p, "seed": sd, "metric": "average_precision"}, lgb.Dataset(tr.iloc[a][feats], y[a]), 3000,
                                  valid_sets=[lgb.Dataset(tr.iloc[b][feats], y[b])], callbacks=[lgb.early_stopping(100, verbose=False)])
                    oof[b] += m.predict(tr.iloc[b][feats]) / 2
                    its.append(m.best_iteration)
            n = int(np.mean(its) * 1.1) + 1
            ts[tm] = np.mean([lgb.train({**p, "seed": sd}, lgb.Dataset(tr[xm][feats], y[xm]), n).predict(te[tm][feats]) for sd in (7, 11, 23)], axis=0)
        oofs[name], tests[name] = oof, ts
        scores[name] = {"both": float(AP(y, oof)), "mobile": float(AP(y[mob_tr], oof[mob_tr])), "maxbox": float(AP(y[~mob_tr], oof[~mob_tr]))}
        print(f"{name:24s} AP both={scores[name]['both']:.4f} mobile={scores[name]['mobile']:.4f} maxbox={scores[name]['maxbox']:.4f}  {time.time() - t0:,.0f}s", flush=True)

    # forward selection of variants (with repetition) on the out-of-fold AP of both lines together
    chosen, best = [], -1.0
    for _ in range(12):
        gains = {n: AP(y, np.mean([oofs[k] for k in chosen + [n]], axis=0)) for n in variants}
        n, v = max(gains.items(), key=lambda kv: kv[1])
        if v <= best + 1e-5:
            break
        chosen.append(n)
        best = v
    blend_oof = np.mean([oofs[k] for k in chosen], axis=0)
    blend_te = np.mean([tests[k] for k in chosen], axis=0)
    print(f"blend: {chosen}  AP both={best:.4f} mobile={AP(y[mob_tr], blend_oof[mob_tr]):.4f} maxbox={AP(y[~mob_tr], blend_oof[~mob_tr]):.4f}", flush=True)
    equal = np.mean(list(oofs.values()), axis=0)
    print(f"plain average of all variants: AP both={AP(y, equal):.4f}", flush=True)
    # how the two lines are mixed in one ranking: offset on the Maxbox log-odds
    lo = np.log(np.clip(blend_oof, 1e-9, 1 - 1e-9) / (1 - np.clip(blend_oof, 1e-9, 1 - 1e-9)))
    off = {c: round(float(AP(y, np.where(~mob_tr, lo + c, lo))), 4) for c in (-0.6, -0.3, 0.0, 0.3, 0.6)}
    print(f"Maxbox log-odds offset -> AP: {off}", flush=True)
    card = {"warning": "uses SmartCare data sessions dated after the predicted month; never used in the app", "variants": scores, "blend": chosen,
            "blend_average_precision": best, "plain_average_all": float(AP(y, equal)), "maxbox_offset_check": off,
            "submission": write_submission("churn", pd.DataFrame({"msisdn": te["msisdn"].values, "score": blend_te}), "t1_churn_later_ensemble"),
            "seconds": round(time.time() - t0, 1)}
    pd.DataFrame({"msisdn": te["msisdn"].values, "score": np.mean(list(tests.values()), axis=0)}).to_csv(paths.SUBMISSIONS / "t1_churn_later_average.csv", index=False)
    write_card("churn_later_ensemble", card)


if __name__ == "__main__":
    main()
