"""M4. Typology (task T2): the CRM typology code of a mobile contact, without text.

    python -m models.typology.train

549 training contacts for 57 codes, so the model is kept small and compared, on customer-grouped
folds, with two simple references: the most frequent code, and the most frequent code of the
predicted family. The best of the three on out-of-fold weighted F1 is used for the submission.
"""
from __future__ import annotations

import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupKFold

from models.common.cards import write_card
from models.common.submission import write_submission
from models.contact_reason.train import load_context
from pipeline.common import paths

DROP = {"contact_id", "msisdn", "ts", "mi", "home_site", "in_task", "product"}
MIN_COUNT = 6  # codes seen fewer times are grouped; the group is answered with its most frequent code


def fit_predict(xtr, ytr, xte, n_class, leaves, rounds, seed=7):
    params = dict(objective="multiclass", num_class=n_class, learning_rate=0.05, num_leaves=leaves,
                  min_data_in_leaf=8, feature_fraction=0.6, bagging_fraction=0.8, bagging_freq=1,
                  lambda_l2=10.0, max_cat_to_onehot=8, cat_smooth=20, verbose=-1, num_threads=8, seed=seed)
    return lgb.train(params, lgb.Dataset(xtr, ytr), rounds).predict(xte)


def prepare():
    """Training and test rows with features, and the grouped target for rare codes."""
    ctx = load_context()
    train = pd.read_parquet(paths.SLIM / "task_typology_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_typology_test.parquet")
    train["code"] = train["typologie"].str.split("-").str[0].str.strip()
    train["family"] = train["code"].str.extract(r"^([A-Z]+)")[0]
    # what kind of contact this looks like, from the contact-reason model (out-of-fold where it was trained on the row)
    proba_file = paths.FEATURES / "contact_family_proba.parquet"
    if proba_file.exists():
        ctx = ctx.merge(pd.read_parquet(proba_file).drop(columns=["source"]), on="contact_id", how="left")
    # typologies the same customer was given BEFORE this contact (the lot keeps them for contacts outside the task)
    meta = pd.read_parquet(paths.SLIM / "complaints_meta.parquet", columns=["contact_id", "msisdn", "creation_date", "typologie"])
    # only contacts outside the task: a test customer's task contacts have no typology, so a train customer's must not be used either
    task_ids = set(train["contact_id"]) | set(test["contact_id"])
    known = meta[meta["typologie"].notna() & ~meta["contact_id"].isin(task_ids)].copy()
    known["prefix"] = known["typologie"].str.extract(r"^([A-Z]+)")[0]
    known["kcode"] = known["typologie"].str.split("-").str[0].str.strip()
    cur = meta[["contact_id", "msisdn", "creation_date"]].merge(
        known[["msisdn", "creation_date", "prefix", "kcode", "contact_id"]].rename(columns={"creation_date": "kd", "contact_id": "kid"}), on="msisdn")
    cur = cur[(cur["kd"] < cur["creation_date"])].sort_values("kd")
    prior = cur.groupby("contact_id").agg(prior_typed=("kid", "count"), last_prefix=("prefix", "last"), last_code=("kcode", "last"),
                                           prior_ret=("prefix", lambda x: (x == "RET").sum()), prior_rec=("prefix", lambda x: (x == "REC").sum()),
                                           prior_inf=("prefix", lambda x: (x == "INF").sum()), prior_ach=("prefix", lambda x: (x == "ACH").sum())).reset_index()
    ctx = ctx.merge(prior, on="contact_id", how="left")
    for c in ("last_prefix", "last_code"):
        ctx[c] = ctx[c].astype("category")
    feats = [c for c in ctx.columns if c not in DROP]
    tr = train[["contact_id", "code", "family"]].merge(ctx, on="contact_id", how="left")
    te = test[["contact_id"]].merge(ctx, on="contact_id", how="left")

    counts = tr["code"].value_counts()
    top_code = counts.index[0]
    tr["target"] = np.where(tr["code"].map(counts) >= MIN_COUNT, tr["code"], "RARE_" + tr["family"])
    targets = sorted(tr["target"].unique())
    t_idx = {t: i for i, t in enumerate(targets)}
    y = tr["target"].map(t_idx).values
    rare_answer = {t: tr.loc[tr["target"] == t, "code"].value_counts().index[0] for t in targets}
    return tr, te, feats, y, targets, rare_answer, tr["code"].values


def main(argv: list[str]) -> None:
    t0 = time.time()
    ctx = load_context()
    train = pd.read_parquet(paths.SLIM / "task_typology_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_typology_test.parquet")
    train["code"] = train["typologie"].str.split("-").str[0].str.strip()
    train["family"] = train["code"].str.extract(r"^([A-Z]+)")[0]
    # what kind of contact this looks like, from the contact-reason model (out-of-fold where it was trained on the row)
    proba_file = paths.FEATURES / "contact_family_proba.parquet"
    if proba_file.exists():
        ctx = ctx.merge(pd.read_parquet(proba_file).drop(columns=["source"]), on="contact_id", how="left")
    # typologies the same customer was given BEFORE this contact (the lot keeps them for contacts outside the task)
    meta = pd.read_parquet(paths.SLIM / "complaints_meta.parquet", columns=["contact_id", "msisdn", "creation_date", "typologie"])
    # only contacts outside the task: a test customer's task contacts have no typology, so a train customer's must not be used either
    task_ids = set(train["contact_id"]) | set(test["contact_id"])
    known = meta[meta["typologie"].notna() & ~meta["contact_id"].isin(task_ids)].copy()
    known["prefix"] = known["typologie"].str.extract(r"^([A-Z]+)")[0]
    known["kcode"] = known["typologie"].str.split("-").str[0].str.strip()
    cur = meta[["contact_id", "msisdn", "creation_date"]].merge(
        known[["msisdn", "creation_date", "prefix", "kcode", "contact_id"]].rename(columns={"creation_date": "kd", "contact_id": "kid"}), on="msisdn")
    cur = cur[(cur["kd"] < cur["creation_date"])].sort_values("kd")
    prior = cur.groupby("contact_id").agg(prior_typed=("kid", "count"), last_prefix=("prefix", "last"), last_code=("kcode", "last"),
                                           prior_ret=("prefix", lambda x: (x == "RET").sum()), prior_rec=("prefix", lambda x: (x == "REC").sum()),
                                           prior_inf=("prefix", lambda x: (x == "INF").sum()), prior_ach=("prefix", lambda x: (x == "ACH").sum())).reset_index()
    ctx = ctx.merge(prior, on="contact_id", how="left")
    for c in ("last_prefix", "last_code"):
        ctx[c] = ctx[c].astype("category")
    feats = [c for c in ctx.columns if c not in DROP]
    tr = train[["contact_id", "code", "family"]].merge(ctx, on="contact_id", how="left")
    te = test[["contact_id"]].merge(ctx, on="contact_id", how="left")

    counts = tr["code"].value_counts()
    top_code = counts.index[0]
    tr["target"] = np.where(tr["code"].map(counts) >= MIN_COUNT, tr["code"], "RARE_" + tr["family"])
    targets = sorted(tr["target"].unique())
    t_idx = {t: i for i, t in enumerate(targets)}
    y = tr["target"].map(t_idx).values
    # what to answer for a grouped target: the most frequent rare code of that family
    rare_answer = {t: tr.loc[tr["target"] == t, "code"].value_counts().index[0] for t in targets}
    fam_top = tr.groupby("family")["code"].agg(lambda s: s.value_counts().index[0]).to_dict()
    families = sorted(tr["family"].unique())
    yf = tr["family"].map({f: i for i, f in enumerate(families)}).values

    results, oof_best = {}, None
    folds = list(GroupKFold(n_splits=5).split(tr, y, tr["msisdn"]))
    truth = tr["code"].values
    results["most_frequent_code"] = float(f1_score(truth, [top_code] * len(tr), average="weighted"))
    # reference: family model, then the family's most frequent code
    pf = np.zeros((len(tr), len(families)))
    for a, b in folds:
        pf[b] = fit_predict(tr.iloc[a][feats], yf[a], tr.iloc[b][feats], len(families), 7, 120)
    fam_pred = [fam_top[families[i]] for i in pf.argmax(1)]
    results["family_then_top_code"] = float(f1_score(truth, fam_pred, average="weighted"))
    results["family_accuracy"] = float((pf.argmax(1) == yf).mean())
    # direct model on codes: a few sizes, several seeds each, and their average.
    # With 549 rows a single fit moves by about 0.01 from one seed to the next, so the blend is the safer answer.
    configs = [(4, 80), (7, 120), (7, 250), (15, 150)]
    seeds = (7, 11, 23)
    best = ("family_then_top_code", results["family_then_top_code"], None)
    blend = np.zeros((len(tr), len(targets)))
    for leaves, rounds in configs:
        p = np.zeros((len(tr), len(targets)))
        for a_, b_ in folds:
            present = np.unique(y[a_])
            remap = {c: i for i, c in enumerate(present)}
            ya = np.array([remap[v] for v in y[a_]])
            q = np.mean([fit_predict(tr.iloc[a_][feats], ya, tr.iloc[b_][feats], len(present), leaves, rounds, sd) for sd in seeds], axis=0)
            p[np.ix_(b_, present)] = q
        blend += p / len(configs)
        s_ = float(f1_score(truth, [rare_answer[targets[i]] for i in p.argmax(1)], average="weighted"))
        results[f"direct_leaves{leaves}_rounds{rounds}_3seeds"] = s_
        if s_ > best[1]:
            best = (f"direct_leaves{leaves}_rounds{rounds}_3seeds", s_, [(leaves, rounds)])
    s_ = float(f1_score(truth, [rare_answer[targets[i]] for i in blend.argmax(1)], average="weighted"))
    results["blend_of_all_sizes"] = s_
    # prefer the blend unless a single size is clearly better
    if s_ >= best[1] - 0.005:
        best = ("blend_of_all_sizes", s_, configs)
    print("out-of-fold weighted F1:")
    for k, v in results.items():
        print(f"  {k:36s} {v:.4f}")
    print(f"chosen: {best[0]}")

    if best[2] is None:
        p_te = fit_predict(tr[feats], yf, te[feats], len(families), 7, 120)
        codes = [fam_top[families[i]] for i in p_te.argmax(1)]
    else:
        p_te = np.mean([fit_predict(tr[feats], y, te[feats], len(targets), lv, rd, sd) for lv, rd in best[2] for sd in seeds], axis=0)
        codes = [rare_answer[targets[i]] for i in p_te.argmax(1)]
    sub = pd.DataFrame({"contact_id": te["contact_id"].values, "typologie": codes})
    card = {"task": "T2 typology", "train_rows": int(len(tr)), "codes_in_train": int(tr["code"].nunique()),
            "validation": "5 folds grouped by customer", "oof_weighted_f1": results, "chosen": best[0],
            "min_count_for_own_class": MIN_COUNT, "features": feats,
            "predicted_test_distribution": sub["typologie"].value_counts().head(12).to_dict(),
            "seconds": round(time.time() - t0, 1)}
    if "--no-submit" not in argv:
        card["submission"] = write_submission("typology", sub, "t2_typology")
    write_card("typology", card)


if __name__ == "__main__":
    main(sys.argv[1:])
