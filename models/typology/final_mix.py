"""T2: the final file from several saved models, with the choice checked on several splits of customers.

    python -m models.typology.final_mix --tags _max2_cq_sq,_max2_cq_sq_xt --weights "1,0;0.7,0.3;0.5,0.5" --name t2_typology_mix

Generalises models/typology/blend.py. Reads the stage-1 probabilities each run saved (out-of-fold for training contacts,
model for test contacts). Each candidate is a weighted average of the models, followed by the two-way chain over the
customer's contacts. A candidate is judged by weighted F1 with the class rescaling tuned on other customers, averaged
over several different splits of customers: one tuning alone moves the figure by about 0.0015, more than the gain a
second model brings. The first candidate is the reference; another one is kept only if it beats it by the margin.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from models.common.cards import write_card
from models.common.submission import write_submission
from models.typology.train import RARE, code_of, transition_tables, tune_scaling, two_way_filter, wf1
from pipeline.common import paths

CHAIN = (0.3, 1.0)                        # (trust in the previous contact, weight of the contact's own evidence)
MARGIN = 0.002


def main(argv: list[str]) -> None:
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
    tags = opt("--tags", "_max2_cq_sq,_max2_cq_sq_xt").split(",")
    weights = [tuple(float(v) for v in w.split(",")) for w in opt("--weights", "1,0;0.7,0.3;0.5,0.5").split(";")]
    name, n_splits = opt("--name", "t2_typology_mix"), int(opt("--splits", "4"))
    assert all(len(w) == len(tags) and abs(sum(w) - 1) < 1e-6 for w in weights), "one weight per model, summing to 1"
    P = [pd.read_parquet(paths.FEATURES / f"typology_stage1_proba{t}.parquet") for t in tags]
    classes = [c for c in P[0].columns if c not in ("contact_id", "source")]
    assert all([c for c in p.columns if c not in ("contact_id", "source")] == classes for p in P), "the runs do not have the same classes"
    K, rare = len(classes), classes.index(RARE)
    ctx = pd.read_parquet(paths.FEATURES / "contact_context.parquet", columns=["contact_id", "msisdn", "es"])
    train = pd.read_parquet(paths.SLIM / "task_typology_train.parquet")
    train["code"] = code_of(train["typologie"])
    full_label = train.groupby("code")["typologie"].agg(lambda s: s.mode().iat[0]).to_dict()
    tr = train[["contact_id", "code"]].merge(ctx, on="contact_id", how="left").reset_index(drop=True)
    te = pd.read_parquet(paths.SLIM / "task_typology_test.parquet")[["contact_id"]].merge(ctx, on="contact_id", how="left").reset_index(drop=True)
    take = lambda p, source, ids: p[p["source"] == source].set_index("contact_id").loc[ids, classes].values
    oof = [take(p, "out_of_fold", tr["contact_id"].values) for p in P]
    tst = [take(p, "model", te["contact_id"].values) for p in P]
    y = tr["code"].map({c: i for i, c in enumerate(classes)}).fillna(rare).astype(int).values
    cust = tr["msisdn"].values
    folds = list(GroupKFold(5).split(tr, y, cust))            # the folds the models were trained with

    def chained(p_tr: np.ndarray) -> np.ndarray:
        o = np.zeros_like(p_tr)
        for a, b in folds:                                   # transition tables from the other folds' labels only
            T, pi = transition_tables(tr, y, a, K, CHAIN[0])
            o[b] = two_way_filter(tr.iloc[b].reset_index(drop=True), p_tr[b], T, pi, CHAIN[1])
        return o

    def split(seed: int) -> list:
        if seed == 0:
            return folds
        u = np.unique(cust)
        fid = pd.Series(cust).map(dict(zip(u, np.random.default_rng(seed).integers(0, 5, len(u))))).values
        return [(np.where(fid != k)[0], np.where(fid == k)[0]) for k in range(5)]

    splits = [split(s) for s in range(n_splits)]

    def nested(o: np.ndarray, fl: list) -> float:
        pred = np.zeros(len(tr), dtype=int)
        for a, b in fl:
            wa, _ = tune_scaling(o[a], y[a], rare, passes=1)
            pred[b] = (o[b] * wa).argmax(1)
        return wf1(y, pred)

    scored = []
    for w in weights:
        o = chained(sum(wi * p for wi, p in zip(w, oof)))
        s = [nested(o, fl) for fl in splits]
        scored.append((w, o, float(np.mean(s)), s))
        print(f"weights {w}  raw={wf1(y, o.argmax(1)):.4f}  tuned on other customers: mean={np.mean(s):.4f}  by split {[round(v, 4) for v in s]}", flush=True)
    ref = scored[0]
    best = max(scored, key=lambda t: t[2])
    wins = int(sum(b > r for b, r in zip(best[3], ref[3])))
    if best[2] - ref[2] < MARGIN:
        best = ref
    w, o, s, by = best
    print(f"kept: weights {w}  ({s:.4f}; reference {ref[2]:.4f}; ahead on {wins} of {n_splits} splits)", flush=True)

    single, tuned = tune_scaling(o, y, rare, passes=2)       # class multipliers: one tuning, then steadied over resamples of customers
    rng = np.random.default_rng(7)
    uniq = np.unique(cust)
    rows_of = pd.Series(np.arange(len(tr))).groupby(cust).apply(lambda v: v.values)
    logs = [np.log(np.maximum(single, 1e-6))]
    for _ in range(8):
        idx = np.concatenate(rows_of.loc[rng.choice(uniq, len(uniq), replace=True)].values)
        wb, _ = tune_scaling(o[idx], y[idx], rare, passes=1)
        logs.append(np.log(np.maximum(wb, 1e-6)))
    scale = np.exp(np.mean(logs, axis=0))
    scale[rare] = 0.0
    print(f"all rows: single tuning={tuned:.4f}  steadied multipliers={wf1(y, (o * scale).argmax(1)):.4f}", flush=True)

    T, pi = transition_tables(tr, y, np.arange(len(tr)), K, CHAIN[0])
    pt = two_way_filter(te, sum(wi * p for wi, p in zip(w, tst)), T, pi, CHAIN[1])
    codes = [classes[i] for i in (pt * scale).argmax(1)]
    sub = pd.DataFrame({"contact_id": te["contact_id"].values, "typologie": [full_label[c] for c in codes]})
    card = {"task": "T2 typology, final file from several models", "models": tags, "kept_weights": list(w), "splits": n_splits,
            "weighted_f1_tuned_on_other_customers": s, "by_split": by, "reference": ref[2], "margin": MARGIN,
            "candidates": {str(t[0]): round(t[2], 4) for t in scored},
            "predicted_test_distribution": pd.Series(codes).value_counts().head(12).to_dict(),
            "submission": write_submission("typology", sub, name)}
    write_card("typology_mix", card)


if __name__ == "__main__":
    main(sys.argv[1:])
