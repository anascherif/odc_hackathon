"""M2. Churn: one model per product line, split by time, with the task T1 submission.

    python -m models.churn.train [--no-submit]

Definition (the organisers'): a mobile line is inactive that month (`churn_mobile = 1`);
a Maxbox is suspended that month (`churn_max = 1`). The flag is a monthly event.

Rows: one per customer and month `as_of`, label = churn flag of the next month.
Backtests, both strictly forward in time:
  A. train on labels up to August, test on September (all customers)
  B. train on labels up to September, test on October (customers of train.csv) -- the task's own setting
Final model: labels up to October, plus the November labels of the train customers, scored on the
test customers (whose data stops in September). Adding the panel that follows the target month
improved the September backtest (mobile +0.016, Maxbox +0.005 average precision), so it is kept.

Tested without gain (see churn_experiments.json): home-site network history (Gate A of the plan),
contact families, site-level churn context. Network columns are therefore left out.
"""
from __future__ import annotations

import sys
import time

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from models.common.cards import write_card
from models.common.submission import write_submission
from models.features.customer_month import CATS
from pipeline.common import paths

DROP = {"msisdn", "as_of", "mi", "home_site", "label_next", "ligne_pdt"}
PARAMS = dict(
    objective="binary", learning_rate=0.04, num_leaves=63, min_data_in_leaf=200,
    feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0,
    max_cat_to_onehot=8, cat_smooth=50, verbose=-1, num_threads=8, seed=7,
)
LINES = {"mobile": "Mobile", "maxbox": "FWA 5G"}
SEEDS = (7, 11, 23)
NETWORK_PREFIXES = ("s4_", "s5_", "s3_", "s2_", "h_")
# Counts of TYPED contacts exist only for the customers the organisers sampled for the contact tasks, and the
# train-versus-test audit shows they differ between the two sets. They added nothing in the experiments: left out.
TYPED_PREFIXES = ("c_typed", "c_tech", "c_com", "c_res", "months_since_tech", "months_since_res")
EXCLUDED = NETWORK_PREFIXES + TYPED_PREFIXES


def load() -> pd.DataFrame:
    df = pd.read_parquet(paths.FEATURES / "features_customer_month.parquet")
    for c in CATS + ["contract_status_lag1"]:
        df[c] = df[c].astype("category")
    return df


def lift_at(y: np.ndarray, p: np.ndarray, share: float = 0.10) -> float:
    k = max(1, int(len(y) * share))
    top = np.argsort(-p)[:k]
    return float(y[top].mean() / max(y.mean(), 1e-12))


def metrics(y, p, at_risk) -> dict:
    y, p, at_risk = np.asarray(y), np.asarray(p), np.asarray(at_risk).astype(bool)
    out = {"rows": int(len(y)), "churn_rate": float(y.mean()),
           "average_precision": float(average_precision_score(y, p)),
           "roc_auc": float(roc_auc_score(y, p)), "lift_top10": lift_at(y, p)}
    if at_risk.any() and y[at_risk].sum() > 0:
        out["average_precision_at_risk_only"] = float(average_precision_score(y[at_risk], p[at_risk]))
        out["at_risk_rows"] = int(at_risk.sum())
    return out


def fit(train: pd.DataFrame, feats: list[str], valid: pd.DataFrame | None = None, rounds: int | None = None):
    dtrain = lgb.Dataset(train[feats], train["label_next"])
    if valid is not None:
        dvalid = lgb.Dataset(valid[feats], valid["label_next"], reference=dtrain)
        return lgb.train({**PARAMS, "metric": "average_precision"}, dtrain, num_boost_round=3000,
                         valid_sets=[dvalid], callbacks=[lgb.early_stopping(150, verbose=False)])
    return lgb.train(PARAMS, dtrain, num_boost_round=rounds)


def calibration(y, p, bins: int = 10) -> list[dict]:
    d = pd.DataFrame({"y": y, "p": p})
    d["bin"] = pd.qcut(d["p"].rank(method="first"), bins, labels=False)
    g = d.groupby("bin").agg(predicted=("p", "mean"), observed=("y", "mean"), n=("y", "size"))
    return [{"predicted": round(float(r.predicted), 5), "observed": round(float(r.observed), 5), "n": int(r.n)} for r in g.itertuples()]


def main(argv: list[str]) -> None:
    t0 = time.time()
    df = load()
    train_ids = set(pd.read_parquet(paths.SLIM / "task_churn_train.parquet")["msisdn"])
    test = pd.read_parquet(paths.SLIM / "task_churn_test.parquet")
    feats = [c for c in df.columns if c not in DROP and not c.startswith(EXCLUDED)]
    labelled = df[df["label_next"].notna()]
    card: dict = {"definition": "mobile: line inactive that month; Maxbox: box suspended that month; monthly event",
                  "gate_A": "failed: home-site network history does not improve churn prediction on either backtest, so the digital twin must not show churn avoided",
                  "features": feats, "params": PARAMS, "lines": {}}
    preds_b, test_scores = [], []

    for key, line in LINES.items():
        d = labelled[labelled["ligne_pdt"] == line]
        # A: label month September
        a_tr, a_te = d[d["as_of"] <= 202607], d[d["as_of"] == 202608]
        m_a = fit(a_tr, feats, a_te)
        res_a = metrics(a_te["label_next"], m_a.predict(a_te[feats]), a_te["at_risk"])
        # B: label month October, customers of train.csv (the task's own setting)
        b_tr = d[d["as_of"] <= 202608]
        b_te = d[(d["as_of"] == 202609) & d["msisdn"].isin(train_ids)]
        m_b = fit(b_tr, feats, b_te)
        p_b = m_b.predict(b_te[feats])
        res_b = metrics(b_te["label_next"], p_b, b_te["at_risk"])
        preds_b.append(pd.DataFrame({"y": b_te["label_next"].values, "p": p_b, "at_risk": b_te["at_risk"].values}))
        # baseline for context: previous-state rule only
        base = np.where(b_te["at_risk"].fillna(0) > 0, 0.5 + 0.4 * b_te["cs_suspended"].fillna(0), 0.0)
        res_b["baseline_rule_average_precision"] = float(average_precision_score(b_te["label_next"], base))
        # final: every label up to October, and the November labels of the train customers; several seeds averaged
        rounds = int(m_b.best_iteration * 1.1) + 1
        final_rows = d[d["as_of"] <= 202610]
        finals = [lgb.train({**PARAMS, "seed": sd}, lgb.Dataset(final_rows[feats], final_rows["label_next"]), rounds) for sd in SEEDS]
        final = finals[0]
        (paths.MODELS / "churn").mkdir(parents=True, exist_ok=True)
        joblib.dump({"models": finals, "features": feats, "categories": {c: list(df[c].cat.categories) for c in CATS + ["contract_status_lag1"]}},
                    paths.MODELS / "churn" / f"churn_{key}.joblib")
        t = df[(df["as_of"] == 202609) & (df["ligne_pdt"] == line) & df["msisdn"].isin(set(test["msisdn"]))]
        test_scores.append(pd.DataFrame({"msisdn": t["msisdn"].values, "score": np.mean([m.predict(t[feats]) for m in finals], axis=0)}))
        imp = pd.Series(final.feature_importance("gain"), index=feats).sort_values(ascending=False)
        card["lines"][key] = {
            "backtest_A_label_sep": {"train_label_months": "202602..202608", **res_a, "best_iteration": int(m_a.best_iteration)},
            "backtest_B_label_oct": {"train_label_months": "202602..202609", **res_b, "best_iteration": int(m_b.best_iteration),
                                     "calibration_deciles": calibration(b_te["label_next"].values, p_b)},
            "final": {"train_label_months": "202602..202611 (November: train customers only)", "rounds": rounds, "seeds": len(SEEDS), "train_rows": int(len(final_rows))},
            "top_features_by_gain": [{"feature": f, "gain_share": round(float(v / imp.sum()), 4)} for f, v in imp.head(15).items()],
        }
        print(f"[{key}] A(Sep) AP={res_a['average_precision']:.4f}  B(Oct) AP={res_b['average_precision']:.4f} "
              f"(rule baseline {res_b['baseline_rule_average_precision']:.4f}) lift10={res_b['lift_top10']:.1f} "
              f"at-risk AP={res_b.get('average_precision_at_risk_only', float('nan')):.4f}", flush=True)

    allb = pd.concat(preds_b)
    card["backtest_B_both_lines"] = metrics(allb["y"], allb["p"], allb["at_risk"])
    print(f"[both] B(Oct) AP={card['backtest_B_both_lines']['average_precision']:.4f} "
          f"churn rate={card['backtest_B_both_lines']['churn_rate']:.4f}")

    sub = pd.concat(test_scores)
    missing = test[~test["msisdn"].isin(sub["msisdn"])]
    if len(missing):  # a test customer with no September row: give the lowest score
        sub = pd.concat([sub, pd.DataFrame({"msisdn": missing["msisdn"].values, "score": 0.0})])
        card["test_customers_without_september_row"] = int(len(missing))
    if "--no-submit" not in argv:
        card["submission"] = write_submission("churn", sub[["msisdn", "score"]], "t1_churn")
    card["seconds"] = round(time.time() - t0, 1)
    write_card("churn", card)


if __name__ == "__main__":
    main(sys.argv[1:])
