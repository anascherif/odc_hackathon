"""M3. Contact reason (task T3): technical, commercial or termination, without text.

    python -m models.contact_reason.train [--no-submit]

Validation is grouped by customer, because a customer is in train or in test, never both.

Neighbour signal: what other customers of the same home site (and of the same product) called
about shortly before. A burst of technical calls on a site points to an outage. These features
use labels, so they are rebuilt inside every fold from the training part only; a validation
contact never sees a label from its own fold, exactly as a test contact never sees a test label.

The metric is macro-F1, so class scores are rescaled after training; the scaling is chosen on
out-of-fold predictions only.
"""
from __future__ import annotations

import itertools
import sys
import time

import duckdb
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
WINDOWS = {"1d": 86400, "3d": 259200, "14d": 1209600}


def load_context() -> pd.DataFrame:
    df = pd.read_parquet(paths.FEATURES / "contact_context.parquet")
    for c in CONTACT_CATS:
        df[c] = df[c].astype("category")
    return df


def neighbour_features(rows: pd.DataFrame, labelled: pd.DataFrame) -> pd.DataFrame:
    """For each row: labelled contacts of OTHER customers before it, on the same site and in the same product."""
    con = duckdb.connect()
    con.register("r", rows[["contact_id", "msisdn", "home_site", "product", "es"]])
    con.register("l", labelled[["msisdn", "home_site", "product", "es", "y"]])
    site = ", ".join(
        f"count(*) FILTER (l.es >= r.es - {s}) AS nb_site_n_{k}, "
        f"count(*) FILTER (l.es >= r.es - {s} AND l.y = 0) AS nb_site_tech_{k}, "
        f"count(*) FILTER (l.es >= r.es - {s} AND l.y = 2) AS nb_site_res_{k}"
        for k, s in WINDOWS.items())
    a = con.execute(f"""
      SELECT r.contact_id, {site}, min(r.es - l.es) FILTER (l.y = 0) AS nb_site_secs_since_tech
      FROM r JOIN l ON l.home_site = r.home_site AND l.msisdn <> r.msisdn AND l.es < r.es AND l.es >= r.es - 1209600
      GROUP BY 1""").df()
    b = con.execute("""
      SELECT r.contact_id, count(*) AS nb_prod_n_6h, avg((l.y = 0)::INT) AS nb_prod_tech_share_6h,
             avg((l.y = 2)::INT) AS nb_prod_res_share_6h
      FROM r JOIN l ON l.product = r.product AND l.msisdn <> r.msisdn AND l.es < r.es AND l.es >= r.es - 21600
      GROUP BY 1""").df()
    c = con.execute("""
      SELECT r.contact_id, count(*) AS nb_prod_n_3d, avg((l.y = 0)::INT) AS nb_prod_tech_share_3d,
             avg((l.y = 1)::INT) AS nb_prod_com_share_3d
      FROM r JOIN l ON l.product = r.product AND l.msisdn <> r.msisdn AND l.es < r.es AND l.es >= r.es - 259200
      GROUP BY 1""").df()
    out = rows[["contact_id"]].merge(a, on="contact_id", how="left").merge(b, on="contact_id", how="left").merge(c, on="contact_id", how="left")
    count_cols = [x for x in out.columns if "_n_" in x or "_tech_1d" in x or "_tech_3d" in x or "_tech_14d" in x or "_res_" in x and "share" not in x]
    out[count_cols] = out[count_cols].fillna(0)
    for k in WINDOWS:
        out[f"nb_site_tech_share_{k}"] = out[f"nb_site_tech_{k}"] / out[f"nb_site_n_{k}"].replace(0, np.nan)
    return out.drop(columns=["contact_id"])


def best_scaling(proba: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, float]:
    grid = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0]
    best_w, best = np.ones(3), f1_score(y, proba.argmax(1), average="macro")
    for w1, w2 in itertools.product(grid, grid):
        w = np.array([1.0, w1, w2])
        s = f1_score(y, (proba * w).argmax(1), average="macro")
        if s > best:
            best, best_w = s, w
    return best_w, float(best)


def oof_run(tr: pd.DataFrame, y: np.ndarray, base_feats: list[str], use_nb: bool, seeds=(7,)) -> tuple[np.ndarray, int, list[str]]:
    oof = np.zeros((len(tr), 3))
    rounds, feats = [], base_feats
    for a, b in GroupKFold(n_splits=5).split(tr, y, tr["msisdn"]):
        xa, xb = tr.iloc[a].reset_index(drop=True), tr.iloc[b].reset_index(drop=True)
        if use_nb:
            lab = xa.assign(y=y[a])
            xa = pd.concat([xa, neighbour_features(xa, lab)], axis=1)
            xb = pd.concat([xb, neighbour_features(xb, lab)], axis=1)
            feats = base_feats + [c for c in xa.columns if c.startswith("nb_")]
        for s in seeds:
            m = lgb.train({**PARAMS, "seed": s}, lgb.Dataset(xa[feats], y[a]), 2500,
                          valid_sets=[lgb.Dataset(xb[feats], y[b])], callbacks=[lgb.early_stopping(120, verbose=False)])
            oof[b] += m.predict(xb[feats]) / len(seeds)
            rounds.append(m.best_iteration)
    return oof, int(np.mean(rounds)), feats


def main(argv: list[str]) -> None:
    t0 = time.time()
    ctx = load_context()
    train = pd.read_parquet(paths.SLIM / "task_contact_reason_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_contact_reason_test.parquet")
    base_feats = [c for c in ctx.columns if c not in DROP]
    tr = train[["contact_id", "type_reclamation", "label_source"]].merge(ctx, on="contact_id", how="left")
    te = test[["contact_id"]].merge(ctx, on="contact_id", how="left")
    y = tr["type_reclamation"].map({c: i for i, c in enumerate(CLASSES)}).values

    variants = {}
    for name, use_nb in (("context only", False), ("context + neighbours", True)):
        oof, rounds, feats = oof_run(tr, y, base_feats, use_nb)
        w, tuned = best_scaling(oof, y)
        variants[name] = dict(oof=oof, rounds=rounds, feats=feats, w=w, tuned=tuned,
                              raw=float(f1_score(y, oof.argmax(1), average="macro")), use_nb=use_nb)
        print(f"{name:22s} OOF macro-F1 raw={variants[name]['raw']:.4f} tuned={tuned:.4f} rounds={rounds} weights={w.tolist()}", flush=True)
    name = max(variants, key=lambda k: variants[k]["tuned"])
    v = variants[name]
    oof3, rounds3, _ = oof_run(tr, y, base_feats, v["use_nb"], seeds=(7, 11, 23))
    w3, tuned3 = best_scaling(oof3, y)
    print(f"chosen: {name}; with 3 seeds tuned={tuned3:.4f}")
    pred = (oof3 * w3).argmax(1)
    per_class = dict(zip(CLASSES, f1_score(y, pred, average=None).round(4).tolist()))
    by_product = {p: float(f1_score(y[(tr["product"] == p).values], pred[(tr["product"] == p).values], average="macro")) for p in ("mobile", "maxbox")}
    crm = (tr["label_source"] == "crm").values
    majority = float(f1_score(y, np.zeros_like(y), average="macro"))
    print(f"per class {per_class}  by product {by_product}")

    # final fit on every training contact; test contacts see the labels of all training customers
    xtr, xte = tr.reset_index(drop=True), te.reset_index(drop=True)
    feats = base_feats
    if v["use_nb"]:
        lab = xtr.assign(y=y)
        xtr = pd.concat([xtr, neighbour_features(xtr, lab)], axis=1)
        xte = pd.concat([xte, neighbour_features(xte, lab)], axis=1)
        feats = base_feats + [c for c in xtr.columns if c.startswith("nb_")]
    n_rounds = int(rounds3 * 1.1) + 1
    p_te = np.zeros((len(xte), 3))
    models = []
    for s in (7, 11, 23):
        m = lgb.train({**PARAMS, "seed": s}, lgb.Dataset(xtr[feats], y), n_rounds)
        p_te += m.predict(xte[feats]) / 3
        models.append(m)
    (paths.MODELS / "contact_reason").mkdir(parents=True, exist_ok=True)
    joblib.dump({"models": models, "features": feats, "classes": CLASSES, "class_weights": w3.tolist()},
                paths.MODELS / "contact_reason" / "contact_reason.joblib")
    sub = pd.DataFrame({"contact_id": xte["contact_id"].values, "type_reclamation": [CLASSES[i] for i in (p_te * w3).argmax(1)]})
    imp = pd.Series(models[0].feature_importance("gain"), index=feats).sort_values(ascending=False)
    card = {
        "task": "T3 contact reason", "classes": CLASSES, "validation": "5 folds grouped by customer; neighbour-label features rebuilt inside each fold",
        "train_rows": int(len(tr)), "variants_oof_macro_f1": {k: {"raw": d["raw"], "tuned": d["tuned"]} for k, d in variants.items()},
        "chosen": name, "oof_macro_f1_tuned_3_seeds": tuned3, "always_technique_macro_f1": majority,
        "class_weights": w3.tolist(), "per_class_f1": per_class, "macro_f1_by_product": by_product,
        "macro_f1_on_crm_labels": float(f1_score(y[crm], pred[crm], average="macro")) if crm.sum() else None,
        "crm_labelled_rows": int(crm.sum()), "rounds": n_rounds, "n_features": len(feats),
        "top_features_by_gain": [{"feature": f, "gain_share": round(float(g / imp.sum()), 4)} for f, g in imp.head(20).items()],
        "predicted_test_distribution": sub["type_reclamation"].value_counts().to_dict(),
        "seconds": round(time.time() - t0, 1),
    }
    if "--no-submit" not in argv:
        card["submission"] = write_submission("contact_reason", sub, "t3_contact_reason")
    write_card("contact_reason", card)
    lab = tr[["contact_id"]].assign(family=tr["type_reclamation"].values, family_source=tr["label_source"].values)
    prd = sub.rename(columns={"type_reclamation": "family"}).assign(family_source="model")
    pd.concat([lab, prd]).to_parquet(paths.FEATURES / "contact_family.parquet", index=False)


if __name__ == "__main__":
    main(sys.argv[1:])
