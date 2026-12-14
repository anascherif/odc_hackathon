"""T2: blend of two model types trained on the same inputs.

    python -m models.typology.blend [--a _max] [--b _max_xt] [--name t2_typology_blend]

Reads the stage-1 probabilities each run saved (out-of-fold for training contacts, model for test contacts),
averages them, re-tunes the class rescaling on the out-of-fold part and writes the submission.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from models.common.cards import write_card
from models.common.submission import write_submission
from models.typology.train import RARE, code_of, tune_scaling, wf1
from pipeline.common import paths


def main(argv: list[str]) -> None:
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
    a_tag, b_tag, name = opt("--a", "_max"), opt("--b", "_max_xt"), opt("--name", "t2_typology_blend")
    first = paths.FEATURES / f"typology_stage1_proba{a_tag}.parquet"
    A = pd.read_parquet(first if first.exists() else paths.FEATURES / f"typology_proba{a_tag}.parquet")
    B = pd.read_parquet(paths.FEATURES / f"typology_stage1_proba{b_tag}.parquet")
    classes = [c for c in A.columns if c not in ("contact_id", "source")]
    assert classes == [c for c in B.columns if c not in ("contact_id", "source")], "the two runs do not have the same classes"
    train = pd.read_parquet(paths.SLIM / "task_typology_train.parquet")
    train["code"] = code_of(train["typologie"])
    idx = {c: i for i, c in enumerate(classes)}
    rare = idx[RARE]
    full_label = train.groupby("code")["typologie"].agg(lambda s: s.mode().iat[0]).to_dict()
    tr = train[["contact_id", "msisdn", "code"]].merge(A[A["source"] == "out_of_fold"], on="contact_id").merge(
        B[B["source"] == "out_of_fold"], on="contact_id", suffixes=("_a", "_b"))
    y = tr["code"].map(idx).fillna(rare).astype(int).values
    pa, pb = tr[[c + "_a" for c in classes]].values, tr[[c + "_b" for c in classes]].values
    folds = list(GroupKFold(5).split(tr, y, tr["msisdn"]))

    def nested(o: np.ndarray) -> float:
        pred = np.zeros(len(tr), dtype=int)
        for a, b in folds:
            wa, _ = tune_scaling(o[a], y[a], rare, passes=1)
            pred[b] = (o[b] * wa).argmax(1)
        return wf1(y, pred)

    res = {}
    for w in (1.0, 0.7, 0.5, 0.3, 0.0):
        o = w * pa + (1 - w) * pb
        res[w] = (wf1(y, o.argmax(1)), nested(o))
        print(f"weight of the first model {w:.1f}: raw={res[w][0]:.4f} rescaling tuned on other folds={res[w][1]:.4f}", flush=True)
    best = max(res, key=lambda k: res[k][1])
    o = best * pa + (1 - best) * pb
    scale, tuned = tune_scaling(o, y, rare, passes=2)
    te = A[A["source"] == "model"].merge(B[B["source"] == "model"], on="contact_id", suffixes=("_a", "_b"))
    pt = best * te[[c + "_a" for c in classes]].values + (1 - best) * te[[c + "_b" for c in classes]].values
    codes = [classes[i] for i in (pt * scale).argmax(1)]
    sub = pd.DataFrame({"contact_id": te["contact_id"].values, "typologie": [full_label[c] for c in codes]})
    card = {"task": "T2 typology, blend", "first": a_tag, "second": b_tag, "weight_of_first": best,
            "by_weight_raw_and_nested": {str(k): v for k, v in res.items()}, "oof_weighted_f1_tuned": tuned,
            "submission": write_submission("typology", sub, name)}
    write_card("typology_blend", card)
    print(f"chosen weight {best}: tuned={tuned:.4f}")


if __name__ == "__main__":
    main(sys.argv[1:])
