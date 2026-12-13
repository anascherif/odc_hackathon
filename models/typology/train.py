"""M4. Typology of a contact (task T2): the CRM code, without text.

    python -m models.typology.train [--no-submit] [--fast] [--no-crowd] [--seeds N]

47,634 training contacts, mobile and Maxbox, about 110 codes. Metric: weighted F1 over codes.
Validation is grouped by customer, because a customer is in train or in test, never both.

Two stages, both using only what is dated before the contact:
  1. the contact from its own context (timing, the customer's earlier contacts, BSS months before,
     incidents and network days before on the home site, and what other customers called about
     in the days before, see models/typology/crowd.py);
  2. plus what stage 1 said about the same customer's EARLIER contacts. In train, a contact repeats
     the code of the customer's previous contact 52 % of the time (60 % within three days). A test
     customer has no labels, so the chain carries predictions, never labels.

Codes seen fewer than MIN_COUNT times are grouped: they weigh little in the metric and cannot be learned.
Class scores are rescaled on out-of-fold predictions to maximise weighted F1.
"""
from __future__ import annotations

import sys
import time

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupKFold

from models.common.cards import write_card
from models.common.submission import write_submission
from models.features.contact_context import CONTACT_CATS
from pipeline.common import paths

MIN_COUNT = 40
RARE = "RARE"
DROP = {"contact_id", "msisdn", "ts", "mi", "home_site", "in_task", "es", "site_mentionne"}
PARAMS = dict(objective="multiclass", learning_rate=0.06, num_leaves=31, min_data_in_leaf=25,
              feature_fraction=0.5, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, max_bin=127,
              max_cat_to_onehot=8, cat_smooth=30, verbose=-1, num_threads=8, seed=7)
STAGE2 = dict(objective="multiclass", learning_rate=0.05, num_leaves=15, min_data_in_leaf=40,
              feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0, max_bin=127,
              verbose=-1, num_threads=8, seed=7)
TOP_CHAIN = 14      # classes whose earlier-contact probabilities are carried one by one


def code_of(s: pd.Series) -> pd.Series:
    return s.str.split("-").str[0].str.strip()


def load_context(crowd: bool = False) -> pd.DataFrame:
    df = pd.read_parquet(paths.FEATURES / "contact_context.parquet")
    df["second_zero"] = (pd.to_datetime(df["ts"]).dt.second == 0).astype(int)
    if crowd:
        df = df.merge(pd.read_parquet(paths.FEATURES / "typology_crowd.parquet"), on="contact_id", how="left")
    for c in CONTACT_CATS:
        df[c] = df[c].astype("category")
    return df


def wf1(y: np.ndarray, pred: np.ndarray) -> float:
    return float(f1_score(y, pred, average="weighted", zero_division=0))


def tune_scaling(proba: np.ndarray, y: np.ndarray, never: int | None, passes: int = 2) -> tuple[np.ndarray, float]:
    """One multiplier per class, by coordinate search on out-of-fold weighted F1."""
    w = np.ones(proba.shape[1])
    if never is not None:
        w[never] = 0.0          # the grouped rare class is never an answer
    best = wf1(y, (proba * w).argmax(1))
    grid = [0.5, 0.7, 0.85, 1.0, 1.2, 1.5, 2.0, 3.0]
    order = np.argsort(-np.bincount(y, minlength=proba.shape[1]))
    for _ in range(passes):
        for k in order:
            if k == never:
                continue
            keep = w[k]
            for g in grid:
                w[k] = g
                s = wf1(y, (proba * w).argmax(1))
                if s > best + 1e-5:
                    best, keep = s, g
            w[k] = keep
    return w, best


def chain_features(frame: pd.DataFrame, proba: np.ndarray, classes: list[str], top: list[int]) -> pd.DataFrame:
    """What stage 1 said about the same customer's earlier contacts (never a label, never a later contact)."""
    fam = np.array([c[:3] if c != RARE else "RAR" for c in classes])
    d = frame[["contact_id", "msisdn", "es"]].copy()
    cols = {}
    for k in top:
        cols[f"p_{classes[k]}"] = proba[:, k]
    for f in ("RET", "REC", "RES"):
        cols[f"p_fam_{f}"] = proba[:, fam == f].sum(1)
    d = pd.concat([d, pd.DataFrame(cols, index=d.index)], axis=1)
    d["top_class"] = proba.argmax(1)
    d["top_p"] = proba.max(1)
    d = d.sort_values(["msisdn", "es"], kind="stable")
    g = d.groupby("msisdn", sort=False)
    n = g.cumcount()
    out = {"n_prev_task": n.values, "secs_since_prev_task": (d["es"] - g["es"].shift(1)).values,
           "prev_top_class": g["top_class"].shift(1).values, "prev_top_p": g["top_p"].shift(1).values,
           "prev2_top_class": g["top_class"].shift(2).values}
    for col in cols:
        out[f"prev_{col}"] = g[col].shift(1).values
        csum = g[col].cumsum() - d[col]
        out[f"mean_prev_{col}"] = (csum / n.replace(0, np.nan)).values
    res = pd.DataFrame(out, index=d["contact_id"].values)
    return res.loc[frame["contact_id"].values].reset_index(drop=True)


def main(argv: list[str]) -> None:
    t0 = time.time()
    fast = "--fast" in argv
    seeds = (7, 11, 23, 31, 47)[: int(argv[argv.index("--seeds") + 1]) if "--seeds" in argv else 1]
    ctx = load_context(crowd="--no-crowd" not in argv)
    train = pd.read_parquet(paths.SLIM / "task_typology_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_typology_test.parquet")
    train["code"] = code_of(train["typologie"])
    counts = train["code"].value_counts()
    classes = [c for c in counts.index if counts[c] >= MIN_COUNT] + [RARE]
    idx = {c: i for i, c in enumerate(classes)}
    rare = idx[RARE]
    full_label = train.groupby("code")["typologie"].agg(lambda s: s.mode().iat[0]).to_dict()
    base_feats = [c for c in ctx.columns if c not in DROP]
    tr = train[["contact_id", "code"]].merge(ctx, on="contact_id", how="left").reset_index(drop=True)
    te = test[["contact_id"]].merge(ctx, on="contact_id", how="left").reset_index(drop=True)
    y = tr["code"].map(idx).fillna(rare).astype(int).values
    K = len(classes)
    print(f"train={len(tr):,} test={len(te):,} classes={K} (rare share {np.mean(y == rare):.3f}) features={len(base_feats)}", flush=True)
    folds = list(GroupKFold(n_splits=5).split(tr, y, tr["msisdn"]))
    p1 = {**PARAMS, "num_class": K}
    p2 = {**STAGE2, "num_class": K}

    oof1 = np.zeros((len(tr), K))
    rounds1 = []
    for i, (a, b) in enumerate(folds):
        for sd in seeds:
            m = lgb.train({**p1, "seed": sd}, lgb.Dataset(tr.iloc[a][base_feats], y[a]), 1500,
                          valid_sets=[lgb.Dataset(tr.iloc[b][base_feats], y[b])], callbacks=[lgb.early_stopping(40, verbose=False)])
            oof1[b] += m.predict(tr.iloc[b][base_feats]) / len(seeds)
            rounds1.append(m.best_iteration)
        print(f"  stage 1 fold {i}: rounds={m.best_iteration} wF1={wf1(y[b], oof1[b].argmax(1)):.4f}  {time.time() - t0:,.0f}s", flush=True)
    w1, f1_1 = tune_scaling(oof1, y, rare, passes=1 if fast else 2)
    print(f"stage 1 (context)         OOF weighted F1 raw={wf1(y, oof1.argmax(1)):.4f} tuned={f1_1:.4f}", flush=True)
    n1 = int(np.mean(rounds1) * 1.1) + 1
    models1 = [lgb.train({**p1, "seed": sd}, lgb.Dataset(tr[base_feats], y), n1) for sd in seeds]
    model1 = models1[0]
    p1_te = np.mean([m.predict(te[base_feats]) for m in models1], axis=0)

    top = list(np.argsort(-np.bincount(y, minlength=K))[:TOP_CHAIN])
    extra = ["product", "hour", "prior_contacts", "prior_in_task", "secs_since_prev", "month_index", "prior_1d", "prior_7d"]
    extra = [c for c in extra if c in tr.columns]
    own = [f"own_{c}" for c in classes]
    x2_tr = pd.concat([chain_features(tr, oof1, classes, top), pd.DataFrame(oof1, columns=own), tr[extra]], axis=1)
    x2_te = pd.concat([chain_features(te, p1_te, classes, top), pd.DataFrame(p1_te, columns=own), te[extra]], axis=1)
    oof2 = np.zeros((len(tr), K))
    rounds2 = []
    for i, (a, b) in enumerate(folds):
        for sd in seeds:
            m = lgb.train({**p2, "seed": sd}, lgb.Dataset(x2_tr.iloc[a], y[a]), 1500,
                          valid_sets=[lgb.Dataset(x2_tr.iloc[b], y[b])], callbacks=[lgb.early_stopping(40, verbose=False)])
            oof2[b] += m.predict(x2_tr.iloc[b]) / len(seeds)
            rounds2.append(m.best_iteration)
    w2, f1_2 = tune_scaling(oof2, y, rare, passes=1 if fast else 2)
    print(f"stage 2 (+ earlier calls) OOF weighted F1 raw={wf1(y, oof2.argmax(1)):.4f} tuned={f1_2:.4f}  {time.time() - t0:,.0f}s", flush=True)

    use2 = f1_2 > f1_1
    if use2:
        n2 = int(np.mean(rounds2) * 1.1) + 1
        models2 = [lgb.train({**p2, "seed": sd}, lgb.Dataset(x2_tr, y), n2) for sd in seeds]
        p_te, oof, w = np.mean([m.predict(x2_te) for m in models2], axis=0), oof2, w2
    else:
        models2, p_te, oof, w = [], p1_te, oof1, w1
    # how much of the rescaling gain survives on customers it was not tuned on
    nested = np.zeros(len(tr), dtype=int)
    for a, b in folds:
        wa, _ = tune_scaling(oof[a], y[a], rare, passes=1)
        nested[b] = (oof[b] * wa).argmax(1)
    f1_nested = wf1(y, nested)
    print(f"rescaling tuned on other folds: weighted F1 = {f1_nested:.4f} (raw {wf1(y, oof.argmax(1)):.4f})", flush=True)
    pred = (oof * w).argmax(1)
    prod = tr["product"].astype(str).values
    by_product = {p: wf1(y[prod == p], pred[prod == p]) for p in ("mobile", "maxbox")}
    per_class = f1_score(y, pred, average=None, labels=list(range(K)), zero_division=0)
    top_code = int(np.bincount(y).argmax())
    print(f"chosen: {'stage 2' if use2 else 'stage 1'}  by product {by_product}  always {classes[top_code]}: {wf1(y, np.full_like(y, top_code)):.4f}")

    (paths.MODELS / "typology").mkdir(parents=True, exist_ok=True)
    joblib.dump({"stage1": models1, "stage2": models2, "features": base_feats, "features2": list(x2_tr.columns),
                 "classes": classes, "class_weights": w.tolist()}, paths.MODELS / "typology" / "typology.joblib")
    te_code = [classes[i] for i in (p_te * w).argmax(1)]
    sub = pd.DataFrame({"contact_id": te["contact_id"].values, "typologie": [full_label[c] for c in te_code]})
    imp = pd.Series(model1.feature_importance("gain"), index=base_feats).sort_values(ascending=False)
    card = {
        "task": "T2 typology", "classes": K - 1, "grouped_rare_codes_share": float(np.mean(y == rare)),
        "validation": "5 folds grouped by customer", "train_rows": int(len(tr)),
        "oof_weighted_f1_stage1": f1_1, "oof_weighted_f1_stage2": f1_2, "chosen": "stage 2" if use2 else "stage 1",
        "oof_weighted_f1_rescaling_tuned_on_other_folds": f1_nested, "seeds": len(seeds),
        "always_most_frequent_code": wf1(y, np.full_like(y, top_code)), "weighted_f1_by_product": by_product,
        "per_class_f1": {classes[k]: round(float(per_class[k]), 4) for k in np.argsort(-np.bincount(y, minlength=K))[:25]},
        "n_features_stage1": len(base_feats),
        "note": "stage 2 uses stage-1 predictions for the same customer's earlier contacts; no label and no later contact is used",
        "top_features_stage1_by_gain": [{"feature": f, "gain_share": round(float(g / imp.sum()), 4)} for f, g in imp.head(25).items()],
        "predicted_test_distribution": pd.Series(te_code).value_counts().head(20).to_dict(),
        "seconds": round(time.time() - t0, 1),
    }
    if "--no-submit" not in argv:
        card["submission"] = write_submission("typology", sub, "t2_typology")
    write_card("typology", card)
    # probabilities per contact, out-of-fold for training contacts: the app shows "likely reason for the next contact"
    pd.concat([
        pd.DataFrame(oof, columns=classes).assign(contact_id=tr["contact_id"].values, source="out_of_fold"),
        pd.DataFrame(p_te, columns=classes).assign(contact_id=te["contact_id"].values, source="model"),
    ]).to_parquet(paths.FEATURES / "typology_proba.parquet", index=False)


if __name__ == "__main__":
    main(sys.argv[1:])
