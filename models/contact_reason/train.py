"""M3. Contact reason (task T3): technical, commercial or termination, without text.

    python -m models.contact_reason.train

Validation is grouped by customer, because a customer is in train or in test, never both.
The metric is macro-F1, so class scores are rescaled after training to balance the three classes;
the scaling is chosen on out-of-fold predictions only.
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
DROP = {"contact_id", "msisdn", "ts", "mi", "home_site", "in_task"}
PARAMS = dict(objective="multiclass", num_class=3, learning_rate=0.04, num_leaves=31, min_data_in_leaf=40,
              feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0,
              max_cat_to_onehot=8, cat_smooth=30, verbose=-1, num_threads=8, seed=7)


def load_context() -> pd.DataFrame:
    df = pd.read_parquet(paths.FEATURES / "contact_context.parquet")
    for c in CONTACT_CATS:
        df[c] = df[c].astype("category")
    return df


def best_scaling(proba: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, float]:
    """Multiply class probabilities by weights that maximise macro-F1."""
    grid = [0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0]
    best_w, best = np.ones(3), f1_score(y, proba.argmax(1), average="macro")
    for w1, w2 in itertools.product(grid, grid):
        w = np.array([1.0, w1, w2])
        s = f1_score(y, (proba * w).argmax(1), average="macro")
        if s > best:
            best, best_w = s, w
    return best_w, float(best)


def main(argv: list[str]) -> None:
    t0 = time.time()
    ctx = load_context()
    train = pd.read_parquet(paths.SLIM / "task_contact_reason_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_contact_reason_test.parquet")
    feats = [c for c in ctx.columns if c not in DROP]
    tr = train[["contact_id", "type_reclamation", "label_source"]].merge(ctx, on="contact_id", how="left")
    te = test[["contact_id"]].merge(ctx, on="contact_id", how="left")
    y = tr["type_reclamation"].map({c: i for i, c in enumerate(CLASSES)}).values

    oof = np.zeros((len(tr), 3))
    rounds = []
    for fold, (a, b) in enumerate(GroupKFold(n_splits=5).split(tr, y, tr["msisdn"])):
        dtr = lgb.Dataset(tr.iloc[a][feats], y[a])
        dva = lgb.Dataset(tr.iloc[b][feats], y[b], reference=dtr)
        m = lgb.train(PARAMS, dtr, 2000, valid_sets=[dva], callbacks=[lgb.early_stopping(100, verbose=False)])
        oof[b] = m.predict(tr.iloc[b][feats])
        rounds.append(m.best_iteration)
    raw_f1 = float(f1_score(y, oof.argmax(1), average="macro"))
    w, tuned_f1 = best_scaling(oof, y)
    pred = (oof * w).argmax(1)
    per_class = dict(zip(CLASSES, f1_score(y, pred, average=None).round(4).tolist()))
    by_product = {p: float(f1_score(y[(tr["product"] == p).values], pred[(tr["product"] == p).values], average="macro"))
                  for p in ("mobile", "maxbox")}
    crm = (tr["label_source"] == "crm").values
    crm_f1 = float(f1_score(y[crm], pred[crm], average="macro")) if crm.sum() else None
    majority = float(f1_score(y, np.zeros_like(y), average="macro"))
    print(f"OOF macro-F1 raw={raw_f1:.4f} tuned={tuned_f1:.4f} (always-technique {majority:.4f}) weights={w.tolist()}")
    print(f"per class {per_class}  by product {by_product}  crm-labelled {crm_f1}")

    n_rounds = int(np.mean(rounds) * 1.1) + 1
    final = lgb.train(PARAMS, lgb.Dataset(tr[feats], y), n_rounds)
    (paths.MODELS / "contact_reason").mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": final, "features": feats, "classes": CLASSES, "class_weights": w.tolist()},
                paths.MODELS / "contact_reason" / "contact_reason.joblib")
    p_te = final.predict(te[feats]) * w
    sub = pd.DataFrame({"contact_id": te["contact_id"].values, "type_reclamation": [CLASSES[i] for i in p_te.argmax(1)]})
    imp = pd.Series(final.feature_importance("gain"), index=feats).sort_values(ascending=False)
    card = {
        "task": "T3 contact reason", "classes": CLASSES, "validation": "5 folds grouped by customer",
        "train_rows": int(len(tr)), "oof_macro_f1_raw": raw_f1, "oof_macro_f1_tuned": tuned_f1,
        "always_technique_macro_f1": majority, "class_weights": w.tolist(), "per_class_f1": per_class,
        "macro_f1_by_product": by_product, "macro_f1_on_crm_labels": crm_f1, "crm_labelled_rows": int(crm.sum()),
        "rounds": n_rounds, "features": feats,
        "top_features_by_gain": [{"feature": f, "gain_share": round(float(v / imp.sum()), 4)} for f, v in imp.head(15).items()],
        "predicted_test_distribution": sub["type_reclamation"].value_counts().to_dict(),
        "seconds": round(time.time() - t0, 1),
    }
    if "--no-submit" not in argv:
        card["submission"] = write_submission("contact_reason", sub, "t3_contact_reason")
    write_card("contact_reason", card)
    # predictions for every in-task contact, for the app's complaint families
    lab = tr[["contact_id"]].assign(family=tr["type_reclamation"].values, family_source=tr["label_source"].values)
    prd = sub.rename(columns={"type_reclamation": "family"}).assign(family_source="model")
    pd.concat([lab, prd]).to_parquet(paths.FEATURES / "contact_family.parquet", index=False)


if __name__ == "__main__":
    main(sys.argv[1:])
