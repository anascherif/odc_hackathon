"""Typology: which model family is actually best, measured on repeated customer-grouped folds.

    python -m models.typology.experiment

549 rows and 57 codes: one split is too noisy to choose a model (the same model moves by 0.01 to 0.02
between splits). Each candidate is scored on 4 different 5-fold splits and the mean decides.
"""
from __future__ import annotations

import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from models.typology.train import MIN_COUNT, prepare
from pipeline.common import paths

SMALL = ["life_time", "flag_30", "total_usage_data", "usage_voix", "total_recharge", "total_option", "total_sos", "sos_share",
         "revenu_total", "prior_contacts", "prior_in_task", "secs_since_prev", "hour", "dow", "month_index", "p_technique",
         "p_commerciale", "p_resiliation", "prior_typed", "prior_ret", "prior_rec", "prior_inf", "prior_ach", "site_mentioned",
         "data_months_3", "recharge_months_3", "active_months_3", "has_bss_prev_month", "bss_gap_months", "total_in",
         "incoming_contacts", "option_months_3", "total_usage_data_ratio3", "total_recharge_ratio3", "cs_suspended"]
SMALL_CAT = ["type_offre", "offer_name", "last_prefix"]


def folds(groups: np.ndarray, seed: int, k: int = 5):
    rng = np.random.default_rng(seed)
    uniq = rng.permutation(np.unique(groups))
    part = {g: i % k for i, g in enumerate(uniq)}
    f = np.array([part[g] for g in groups])
    return [(np.where(f != i)[0], np.where(f == i)[0]) for i in range(k)]


def gbm(xa, ya, xb, n_class, leaves, rounds, seed=7):
    params = dict(objective="multiclass", num_class=n_class, learning_rate=0.05, num_leaves=leaves, min_data_in_leaf=8,
                  feature_fraction=0.6, bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0, max_cat_to_onehot=8, cat_smooth=20,
                  verbose=-1, num_threads=8, seed=seed)
    return lgb.train(params, lgb.Dataset(xa, ya), rounds).predict(xb)


def main() -> None:
    tr, te, feats, y, targets, rare_answer, truth = prepare()
    small = [c for c in SMALL if c in tr.columns]
    small_cat = [c for c in SMALL_CAT if c in tr.columns]
    xs = pd.concat([tr[small].fillna(tr[small].median()), pd.get_dummies(tr[small_cat].astype(str), dummy_na=False)], axis=1).astype(float)
    xs = np.log1p(xs.clip(lower=0)) if False else xs
    cand = {}

    def run(name, fn):
        scores = []
        for seed in (1, 2, 3, 4):
            p = np.zeros((len(tr), len(targets)))
            for a, b in folds(tr["msisdn"].values, seed):
                present = np.unique(y[a])
                remap = {c: i for i, c in enumerate(present)}
                p[np.ix_(b, present)] = fn(a, b, np.array([remap[v] for v in y[a]]), len(present))
            scores.append(f1_score(truth, [rare_answer[targets[i]] for i in p.argmax(1)], average="weighted"))
        cand[name] = (float(np.mean(scores)), float(np.std(scores)))
        print(f"{name:34s} mean={np.mean(scores):.4f}  sd={np.std(scores):.4f}", flush=True)

    run("gbm all features, leaves 7", lambda a, b, ya, n: gbm(tr.iloc[a][feats], ya, tr.iloc[b][feats], n, 7, 120))
    run("gbm all features, blend of 4", lambda a, b, ya, n: np.mean([gbm(tr.iloc[a][feats], ya, tr.iloc[b][feats], n, lv, rd) for lv, rd in ((4, 80), (7, 120), (7, 250), (15, 150))], axis=0))
    sf = small + small_cat
    run("gbm 38 chosen features, leaves 7", lambda a, b, ya, n: gbm(tr.iloc[a][sf], ya, tr.iloc[b][sf], n, 7, 120))
    run("gbm 38 chosen, leaves 4, 200 rounds", lambda a, b, ya, n: gbm(tr.iloc[a][sf], ya, tr.iloc[b][sf], n, 4, 200))

    def logit(c):
        def f(a, b, ya, n):
            m = make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=2000))
            xa = np.sign(xs.values[a]) * np.log1p(np.abs(xs.values[a])); xb = np.sign(xs.values[b]) * np.log1p(np.abs(xs.values[b]))
            m.fit(xa, ya)
            out = np.zeros((len(b), n)); out[:, m.classes_] = m.predict_proba(xb)
            return out
        return f
    for c in (0.03, 0.1, 0.3):
        run(f"logistic regression, C={c}", logit(c))

    def both(a, b, ya, n):
        return 0.5 * gbm(tr.iloc[a][sf], ya, tr.iloc[b][sf], n, 7, 120) + 0.5 * logit(0.1)(a, b, ya, n)
    run("gbm 38 + logistic, averaged", both)
    (paths.MODELS / "cards" / "typology_experiments.json").write_text(json.dumps(cand, indent=2))


if __name__ == "__main__":
    main()
