"""M3. Contact reason (task T3): technical, commercial or termination, without text.

    python -m models.contact_reason.train [--no-submit]

Validation is grouped by customer, because a customer is in train or in test, never both.

Two stages. Stage 1 scores a contact from its own context. Stage 2 adds what stage 1 said about
the same customer's earlier contacts, because a customer's contacts usually belong to one case.

The metric is macro-F1, so class scores are rescaled after training; the scaling is chosen on
out-of-fold predictions only.
"""
from __future__ import annotations

import itertools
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

CLASSES = ["technique", "commerciale", "resiliation"]
DROP = {"contact_id", "msisdn", "ts", "mi", "home_site", "in_task", "es"}
PARAMS = dict(objective="multiclass", num_class=3, learning_rate=0.03, num_leaves=31, min_data_in_leaf=40,
              feature_fraction=0.6, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0,
              max_cat_to_onehot=8, cat_smooth=30, verbose=-1, num_threads=8, seed=7)


def load_context() -> pd.DataFrame:
    df = pd.read_parquet(paths.FEATURES / "contact_context.parquet")
    for c in CONTACT_CATS:
        df[c] = df[c].astype("category")
    return df


def _scale_one(proba: np.ndarray, y: np.ndarray) -> np.ndarray:
    grid = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0]
    best_w, best = np.ones(3), -1.0
    for w1, w2 in itertools.product(grid, grid):
        w = np.array([1.0, w1, w2])
        s = f1_score(y, (proba * w).argmax(1), average="macro", labels=[0, 1, 2], zero_division=0)
        if s > best:
            best, best_w = s, w
    return best_w


def best_scaling(proba: np.ndarray, y: np.ndarray, product: np.ndarray | None = None) -> tuple[dict, float]:
    """Class weights that maximise macro-F1. One set overall, or one per product when that scores higher overall."""
    w_all = _scale_one(proba, y)
    one = {"all": w_all.tolist()}
    s_one = float(f1_score(y, apply_scaling(proba, one, product).argmax(1), average="macro"))
    if product is None:
        return one, s_one
    # per product: choose jointly by coordinate search on the overall macro-F1 (the metric is computed on all rows)
    per = {p: w_all.copy() for p in np.unique(product)}
    grid = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0]
    best = float(f1_score(y, apply_scaling(proba, {k: v.tolist() for k, v in per.items()}, product).argmax(1), average="macro"))
    for _ in range(2):
        for p in per:
            for w1, w2 in itertools.product(grid, grid):
                trial = {**per, p: np.array([1.0, w1, w2])}
                s = float(f1_score(y, apply_scaling(proba, {k: v.tolist() for k, v in trial.items()}, product).argmax(1), average="macro"))
                if s > best + 1e-9:
                    best, per = s, trial
    # keep the per-product weights only if they help by a clear margin: fewer knobs transfer better
    if best >= s_one + 0.004:
        return {k: v.tolist() for k, v in per.items()}, best
    return one, s_one


def apply_scaling(proba: np.ndarray, weights: dict, product: np.ndarray | None) -> np.ndarray:
    if "all" in weights or product is None:
        return proba * np.array(weights.get("all", [1, 1, 1]))
    out = proba.copy()
    for p, w in weights.items():
        out[product == p] *= np.array(w)
    return out


def chain_features(frame: pd.DataFrame, proba: np.ndarray) -> pd.DataFrame:
    """What the model already said about the same customer's EARLIER contacts.

    In the training data, a customer's consecutive contacts have the same type about 9 times in 10.
    A test customer has no labels, so the chain carries predictions, never labels, and only from
    contacts dated before the current one.
    """
    d = frame[["contact_id", "msisdn", "es"]].copy()
    for i, c in enumerate(CLASSES):
        d[f"p_{c}"] = proba[:, i]
    d = d.sort_values(["msisdn", "es"])
    g = d.groupby("msisdn", sort=False)
    out = d[["contact_id"]].copy()
    for c in CLASSES:
        col = f"p_{c}"
        out[f"own_{col}"] = d[col].values
        out[f"prev_{col}"] = g[col].shift(1).values
        csum = g[col].cumsum() - d[col]
        n = g.cumcount()
        out[f"mean_prev_{col}"] = (csum / n.replace(0, np.nan)).values
        out[f"mean_prev3_{col}"] = g[col].transform(lambda x: x.shift(1).rolling(3, min_periods=1).mean()).values
    out["n_prev_typed"] = g.cumcount().values
    out["secs_since_prev_typed"] = (d["es"] - g["es"].shift(1)).values
    return frame[["contact_id"]].merge(out, on="contact_id", how="left").drop(columns=["contact_id"])


STAGE2 = dict(objective="multiclass", num_class=3, learning_rate=0.03, num_leaves=15, min_data_in_leaf=60,
              feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0, verbose=-1, num_threads=8, seed=7)


def main(argv: list[str]) -> None:
    t0 = time.time()
    ctx = load_context()
    train = pd.read_parquet(paths.SLIM / "task_contact_reason_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_contact_reason_test.parquet")
    base_feats = [c for c in ctx.columns if c not in DROP]
    tr = train[["contact_id", "type_reclamation", "label_source"]].merge(ctx, on="contact_id", how="left").reset_index(drop=True)
    te = test[["contact_id"]].merge(ctx, on="contact_id", how="left").reset_index(drop=True)
    y = tr["type_reclamation"].map({c: i for i, c in enumerate(CLASSES)}).values
    folds = list(GroupKFold(n_splits=5).split(tr, y, tr["msisdn"]))
    seeds = (7, 11, 23)

    # stage 1: the contact alone, from its context
    oof1 = np.zeros((len(tr), 3))
    rounds1 = []
    for a, b in folds:
        for s in seeds:
            m = lgb.train({**PARAMS, "seed": s}, lgb.Dataset(tr.iloc[a][base_feats], y[a]), 2500,
                          valid_sets=[lgb.Dataset(tr.iloc[b][base_feats], y[b])], callbacks=[lgb.early_stopping(120, verbose=False)])
            oof1[b] += m.predict(tr.iloc[b][base_feats]) / len(seeds)
            rounds1.append(m.best_iteration)
    prod_tr, prod_te = tr["product"].astype(str).values, te["product"].astype(str).values
    w1, f1_stage1 = best_scaling(oof1, y, prod_tr)
    print(f"stage 1 (context)          OOF macro-F1 raw={f1_score(y, oof1.argmax(1), average='macro'):.4f} tuned={f1_stage1:.4f}", flush=True)
    n1 = int(np.mean(rounds1) * 1.1) + 1
    models1 = [lgb.train({**PARAMS, "seed": s}, lgb.Dataset(tr[base_feats], y), n1) for s in seeds]
    p1_te = np.mean([m.predict(te[base_feats]) for m in models1], axis=0)

    # stage 2: add what stage 1 said about the same customer's earlier contacts
    ch_tr, ch_te = chain_features(tr, oof1), chain_features(te, p1_te)
    extra = ["product", "hour", "prior_contacts", "prior_in_task", "secs_since_prev", "month_index"]
    x2_tr = pd.concat([ch_tr, tr[extra]], axis=1)
    x2_te = pd.concat([ch_te, te[extra]], axis=1)
    feats2 = list(x2_tr.columns)
    oof2 = np.zeros((len(tr), 3))
    rounds2 = []
    for a, b in folds:
        for s in seeds:
            m = lgb.train({**STAGE2, "seed": s}, lgb.Dataset(x2_tr.iloc[a], y[a]), 2000,
                          valid_sets=[lgb.Dataset(x2_tr.iloc[b], y[b])], callbacks=[lgb.early_stopping(100, verbose=False)])
            oof2[b] += m.predict(x2_tr.iloc[b]) / len(seeds)
            rounds2.append(m.best_iteration)
    w2, f1_stage2 = best_scaling(oof2, y, prod_tr)
    print(f"stage 2 (+ earlier calls)  OOF macro-F1 raw={f1_score(y, oof2.argmax(1), average='macro'):.4f} tuned={f1_stage2:.4f}", flush=True)

    use2 = f1_stage2 > f1_stage1
    oof, w = (oof2, w2) if use2 else (oof1, w1)
    if use2:
        n2 = int(np.mean(rounds2) * 1.1) + 1
        models2 = [lgb.train({**STAGE2, "seed": s}, lgb.Dataset(x2_tr, y), n2) for s in seeds]
        p_te = np.mean([m.predict(x2_te) for m in models2], axis=0)
    else:
        models2, p_te = [], p1_te
    pred = apply_scaling(oof, w, prod_tr).argmax(1)
    per_class = dict(zip(CLASSES, f1_score(y, pred, average=None).round(4).tolist()))
    by_product = {p: float(f1_score(y[(tr["product"] == p).values], pred[(tr["product"] == p).values], average="macro")) for p in ("mobile", "maxbox")}
    crm = (tr["label_source"] == "crm").values
    majority = float(f1_score(y, np.zeros_like(y), average="macro"))
    print(f"chosen: {'stage 2' if use2 else 'stage 1'}  per class {per_class}  by product {by_product}")

    (paths.MODELS / "contact_reason").mkdir(parents=True, exist_ok=True)
    joblib.dump({"stage1": models1, "stage2": models2, "features": base_feats, "features2": feats2,
                 "classes": CLASSES, "class_weights": w}, paths.MODELS / "contact_reason" / "contact_reason.joblib")
    sub = pd.DataFrame({"contact_id": te["contact_id"].values, "type_reclamation": [CLASSES[i] for i in apply_scaling(p_te, w, prod_te).argmax(1)]})
    imp = pd.Series(models1[0].feature_importance("gain"), index=base_feats).sort_values(ascending=False)
    card = {
        "task": "T3 contact reason", "classes": CLASSES, "validation": "5 folds grouped by customer",
        "train_rows": int(len(tr)), "oof_macro_f1_stage1": f1_stage1, "oof_macro_f1_stage2": f1_stage2,
        "chosen": "stage 2" if use2 else "stage 1", "always_technique_macro_f1": majority,
        "class_weights": w, "per_class_f1": per_class, "macro_f1_by_product": by_product,
        "macro_f1_on_crm_labels": float(f1_score(y[crm], pred[crm], average="macro")) if crm.sum() else None,
        "crm_labelled_rows": int(crm.sum()), "n_features_stage1": len(base_feats),
        "tested_without_gain": ["what neighbours on the same site called about in the days before (rebuilt per fold)"],
        "note": "stage 2 uses stage-1 predictions for the same customer's earlier contacts; no label and no later contact is used",
        "top_features_stage1_by_gain": [{"feature": f, "gain_share": round(float(g / imp.sum()), 4)} for f, g in imp.head(20).items()],
        "predicted_test_distribution": sub["type_reclamation"].value_counts().to_dict(),
        "seconds": round(time.time() - t0, 1),
    }
    if "--no-submit" not in argv:
        card["submission"] = write_submission("contact_reason", sub, "t3_contact_reason")
    write_card("contact_reason", card)
    # stage-1 probabilities for every contact of the complaint files (out-of-fold for the training contacts),
    # so that other models can use "what kind of contact this looks like" without seeing a label
    rest = ctx[~ctx["contact_id"].isin(tr["contact_id"])]
    p_rest = np.mean([m.predict(rest[base_feats]) for m in models1], axis=0)
    proba = pd.concat([
        pd.DataFrame(oof1, columns=[f"p_{c}" for c in CLASSES]).assign(contact_id=tr["contact_id"].values, source="out_of_fold"),
        pd.DataFrame(p_rest, columns=[f"p_{c}" for c in CLASSES]).assign(contact_id=rest["contact_id"].values, source="model"),
    ])
    proba.to_parquet(paths.FEATURES / "contact_family_proba.parquet", index=False)
    lab = tr[["contact_id"]].assign(family=tr["type_reclamation"].values, family_source=tr["label_source"].values)
    prd = sub.rename(columns={"type_reclamation": "family"}).assign(family_source="model")
    pd.concat([lab, prd]).to_parquet(paths.FEATURES / "contact_family.parquet", index=False)


if __name__ == "__main__":
    main(sys.argv[1:])
