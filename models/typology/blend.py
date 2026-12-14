"""T2: the single submission. Two model types on the same inputs, the chain over each customer's contacts, steady class weights.

    python -m models.typology.blend [--a _max2_c2] [--b _max_xt] [--name t2_typology_final]

Reads the stage-1 probabilities each run saved (out-of-fold for training contacts, model for test contacts). For each
candidate (first model alone, or 0.7 / 0.3 with the second; with or without the two-way chain over the customer's
contacts) it reports weighted F1 with the class rescaling tuned on other folds. The candidate kept is the best one, and a
more complex candidate must beat a simpler one by 0.002 to be preferred. The class multipliers of the final file are the
geometric mean of multipliers tuned on resamples of customers, which makes them steadier than one tuning.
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

CHAIN = ((0.3, 1.0), (0.5, 0.7))          # (trust in the previous contact, weight of the contact's own evidence)
MARGIN = 0.002


def main(argv: list[str]) -> None:
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
    a_tag, b_tag, name = opt("--a", "_max2_c2"), opt("--b", "_max_xt"), opt("--name", "t2_typology_final")
    read = lambda tag: pd.read_parquet(paths.FEATURES / f"typology_stage1_proba{tag}.parquet")
    A, B = read(a_tag), read(b_tag)
    classes = [c for c in A.columns if c not in ("contact_id", "source")]
    assert classes == [c for c in B.columns if c not in ("contact_id", "source")], "the two runs do not have the same classes"
    K, rare = len(classes), classes.index(RARE)
    ctx = pd.read_parquet(paths.FEATURES / "contact_context.parquet", columns=["contact_id", "msisdn", "es"])
    train = pd.read_parquet(paths.SLIM / "task_typology_train.parquet")
    train["code"] = code_of(train["typologie"])
    full_label = train.groupby("code")["typologie"].agg(lambda s: s.mode().iat[0]).to_dict()

    def part(source: str, ids: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
        x = ids.merge(ctx, on="contact_id", how="left").merge(A[A["source"] == source], on="contact_id").merge(
            B[B["source"] == source], on="contact_id", suffixes=("_a", "_b")).reset_index(drop=True)
        return x, x[[c + "_a" for c in classes]].values, x[[c + "_b" for c in classes]].values

    tr, pa, pb = part("out_of_fold", train[["contact_id", "code"]])
    te, ta, tb = part("model", pd.read_parquet(paths.SLIM / "task_typology_test.parquet")[["contact_id"]])
    y = tr["code"].map({c: i for i, c in enumerate(classes)}).fillna(rare).astype(int).values
    folds = list(GroupKFold(5).split(tr, y, tr["msisdn"]))

    def chained(p_tr: np.ndarray, lam: float, tau: float) -> np.ndarray:
        o = np.zeros_like(p_tr)
        for a, b in folds:                                   # transition tables from the other folds' labels only
            T, pi = transition_tables(tr, y, a, K, lam)
            o[b] = two_way_filter(tr.iloc[b].reset_index(drop=True), p_tr[b], T, pi, tau)
        return o

    def nested(o: np.ndarray) -> float:
        pred = np.zeros(len(tr), dtype=int)
        for a, b in folds:
            wa, _ = tune_scaling(o[a], y[a], rare, passes=1)
            pred[b] = (o[b] * wa).argmax(1)
        return wf1(y, pred)

    cands = []                                               # (complexity, label, weight of first model, chain or None, OOF, score)
    for w in (1.0, 0.7):
        base = w * pa + (1 - w) * pb
        cands.append((0 if w == 1.0 else 1, f"first model x {w}", w, None, base))
        for lam, tau in CHAIN:
            cands.append((1 if w == 1.0 else 2, f"first model x {w} + chain ({lam}, {tau})", w, (lam, tau), chained(base, lam, tau)))
    scored = []
    for cx, label, w, ch, o in cands:
        s = nested(o)
        scored.append((cx, label, w, ch, o, s))
        print(f"{label:42s} raw={wf1(y, o.argmax(1)):.4f}  rescaling tuned on other folds={s:.4f}", flush=True)
    best = max(scored, key=lambda t: t[5])
    for t in sorted(scored, key=lambda t: t[0]):             # a simpler candidate within the margin is preferred
        if t[5] >= best[5] - MARGIN and t[0] < best[0]:
            best = t
            break
    cx, label, w, ch, o, s = best
    print(f"kept: {label}  ({s:.4f})", flush=True)

    # class multipliers: one tuning on everything, then steadied over resamples of customers
    single, tuned = tune_scaling(o, y, rare, passes=2)
    rng = np.random.default_rng(7)
    cust = tr["msisdn"].values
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

    pt = w * ta + (1 - w) * tb
    if ch:
        T, pi = transition_tables(tr, y, np.arange(len(tr)), K, ch[0])
        pt = two_way_filter(te, pt, T, pi, ch[1])
    codes = [classes[i] for i in (pt * scale).argmax(1)]
    sub = pd.DataFrame({"contact_id": te["contact_id"].values, "typologie": [full_label[c] for c in codes]})
    pred = (o * scale).argmax(1)
    card = {"task": "T2 typology, final file", "first": a_tag, "second": b_tag, "kept": label, "weighted_f1_rescaling_tuned_on_other_folds": s,
            "candidates": {t[1]: round(t[5], 4) for t in scored}, "oof_weighted_f1_steadied_multipliers": wf1(y, pred),
            "predicted_test_distribution": pd.Series(codes).value_counts().head(12).to_dict(),
            "submission": write_submission("typology", sub, name)}
    write_card("typology_final", card)


if __name__ == "__main__":
    main(sys.argv[1:])
