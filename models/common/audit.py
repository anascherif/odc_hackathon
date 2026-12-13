"""Train-versus-test audit: can a model tell a training row from a test row?

    python -m models.common.audit

If it can (AUC well above 0.5), some input does not mean the same thing in both sets, and a model
trained on one would be misled on the other. With a single final submission this is checked for
every task before a file is trusted. The columns that give the difference away are listed.
"""
from __future__ import annotations

import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, StratifiedKFold

from pipeline.common import paths

PARAMS = dict(objective="binary", learning_rate=0.08, num_leaves=15, min_data_in_leaf=50, feature_fraction=0.7,
              lambda_l2=5.0, verbose=-1, num_threads=8, seed=7, max_cat_to_onehot=8)


def adversarial(x: pd.DataFrame, is_test: np.ndarray, groups: np.ndarray | None = None, rounds: int = 150) -> tuple[float, list]:
    oof = np.zeros(len(x))
    split = GroupKFold(5).split(x, is_test, groups) if groups is not None else StratifiedKFold(5, shuffle=True, random_state=7).split(x, is_test)
    imp = np.zeros(x.shape[1])
    for a, b in split:
        m = lgb.train(PARAMS, lgb.Dataset(x.iloc[a], is_test[a]), rounds)
        oof[b] = m.predict(x.iloc[b])
        imp += m.feature_importance("gain")
    top = sorted(zip(x.columns, imp / imp.sum()), key=lambda t: -t[1])[:6]
    return float(roc_auc_score(is_test, oof)), [(c, round(float(v), 3)) for c, v in top]


def main() -> None:
    out = {}
    # T1: September rows of train and test customers, clean features
    from models.churn.train import DROP, NETWORK_PREFIXES, load
    df = load()
    df = df[df["as_of"] == 202609]
    tr = set(pd.read_parquet(paths.SLIM / "task_churn_train.parquet")["msisdn"])
    te = set(pd.read_parquet(paths.SLIM / "task_churn_test.parquet")["msisdn"])
    d = df[df["msisdn"].isin(tr | te)]
    feats = [c for c in d.columns if c not in DROP and not c.startswith(NETWORK_PREFIXES)]
    out["T1 churn (clean)"] = adversarial(d[feats], d["msisdn"].isin(te).values.astype(int))
    # T3 and T2: contact context
    from models.contact_reason.train import DROP as CDROP, load_context
    ctx = load_context()
    cfeats = [c for c in ctx.columns if c not in CDROP]
    for name, task in (("T3 contact reason", "contact_reason"), ("T2 typology", "typology")):
        a = pd.read_parquet(paths.SLIM / f"task_{task}_train.parquet")[["contact_id"]].assign(t=0)
        b = pd.read_parquet(paths.SLIM / f"task_{task}_test.parquet")[["contact_id"]].assign(t=1)
        x = pd.concat([a, b]).merge(ctx, on="contact_id", how="left")
        out[name] = adversarial(x[cfeats], x["t"].values, groups=x["msisdn"].values, rounds=120)
    for k, (auc, top) in out.items():
        print(f"{k:22s} train-vs-test AUC = {auc:.3f}   most telling columns: {top}")
    (paths.MODELS / "cards").mkdir(parents=True, exist_ok=True)
    (paths.MODELS / "cards" / "train_test_audit.json").write_text(json.dumps({k: {"auc": v[0], "top": v[1]} for k, v in out.items()}, indent=2))


if __name__ == "__main__":
    main()
