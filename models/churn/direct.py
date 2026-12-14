"""M2b. Churn, direct October model, and the blend that makes the T1 submission.

    python -m models.churn.direct [--no-submit] [--panel-weight 0.6]

One row per customer: the September row of the shared feature table, plus every month of 2026 as its own
columns (churn flag, activity, billing, status, main usage measures), so the model can see calendar patterns
that the month-relative panel cannot. Trained on the October answer of the train customers; validated by
folds of customers; applied to the test customers, whose data stops in September like the features.

The submission is  panel_weight x panel score + (1 - panel_weight) x direct score.
On October labels neither model had seen: panel 0.511, direct 0.499, blend 0.519 (docs/findings.md).
"""
from __future__ import annotations

import sys
import time

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold

from models.common.cards import write_card
from models.common.submission import write_submission
from models.churn.train import DROP, EXCLUDED, LINES, load
from pipeline.common import paths

MEASURES = ["total_usage_data", "total_recharge", "usage_voix", "revenu_total", "total_contacts", "total_in", "total_option",
            "total_forfait", "total_sos", "incoming_messages", "outgoing_messages", "total_bonus"]
PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_data_in_leaf=100, feature_fraction=0.5,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0, max_cat_to_onehot=8, cat_smooth=50, verbose=-1, num_threads=8)
SEEDS = (7, 11, 23)


def calendar_columns() -> pd.DataFrame:
    sel = []
    for m in range(202601, 202610):                      # January to September: nothing later
        t = str(m)[-2:]
        sel += [f"max(CASE WHEN month = {m} THEN (CASE WHEN ligne_pdt = 'Mobile' THEN churn_mobile ELSE churn_max END) END) AS ch_{t}",
                f"max(CASE WHEN month = {m} THEN (CASE WHEN ligne_pdt = 'Mobile' THEN churn_max ELSE churn_mobile END) END) AS chx_{t}",
                f"max(CASE WHEN month = {m} THEN TRY_CAST(flag_30 AS DOUBLE) END) AS f30_{t}",
                f"max(CASE WHEN month = {m} THEN TRY_CAST(flag_facturation AS DOUBLE) END) AS ff_{t}",
                f"max(CASE WHEN month = {m} THEN (CASE contract_status WHEN 'a' THEN 0 WHEN 's' THEN 1 WHEN 'd' THEN 2 END) END) AS cs_{t}"]
        sel += [f"max(CASE WHEN month = {m} THEN TRY_CAST({c} AS DOUBLE) END) AS {c}_{t}" for c in MEASURES]
    return duckdb.sql(f"SELECT msisdn, {', '.join(sel)} FROM '{paths.SLIM}/bss_month.parquet' WHERE month <= 202609 GROUP BY 1").df()


def main(argv: list[str]) -> None:
    t0 = time.time()
    w_panel = float(argv[argv.index("--panel-weight") + 1]) if "--panel-weight" in argv else 0.6
    df = load()
    sep = df[df["as_of"] == 202609]
    wide = calendar_columns()
    feats = [c for c in df.columns if c not in DROP and not c.startswith(EXCLUDED)] + [c for c in wide.columns if c != "msisdn"]
    train = pd.read_parquet(paths.SLIM / "task_churn_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_churn_test.parquet")
    X = train[["msisdn", "churn_oct"]].merge(sep, on="msisdn", how="left").merge(wide, on="msisdn", how="left")
    T = test[["msisdn"]].merge(sep, on="msisdn", how="left").merge(wide, on="msisdn", how="left")
    y = X["churn_oct"].values
    folds = list(StratifiedKFold(5, shuffle=True, random_state=7).split(X, y.astype(str) + X["ligne_pdt"].astype(str)))
    oof, test_score = np.zeros(len(X)), np.zeros(len(T))
    card: dict = {"task": "T1 churn, direct October model", "validation": "5 folds of customers, October labels", "lines": {}, "features": len(feats)}
    for key, line in LINES.items():
        xm, tm = (X["ligne_pdt"] == line).values, (T["ligne_pdt"] == line).values
        rounds = []
        for a, b in folds:
            a, b = a[xm[a]], b[xm[b]]
            for sd in SEEDS[:2]:
                m = lgb.train({**PARAMS, "seed": sd, "metric": "average_precision"}, lgb.Dataset(X.iloc[a][feats], y[a]), 2000,
                              valid_sets=[lgb.Dataset(X.iloc[b][feats], y[b])], callbacks=[lgb.early_stopping(100, verbose=False)])
                oof[b] += m.predict(X.iloc[b][feats]) / 2
                rounds.append(m.best_iteration)
        n = int(np.mean(rounds) * 1.1) + 1
        finals = [lgb.train({**PARAMS, "seed": sd}, lgb.Dataset(X[xm][feats], y[xm]), n) for sd in SEEDS]
        test_score[tm] = np.mean([m.predict(T[tm][feats]) for m in finals], axis=0)
        card["lines"][key] = {"average_precision": float(average_precision_score(y[xm], oof[xm])), "rounds": n, "train_rows": int(xm.sum())}
        print(f"[{key}] direct AP={card['lines'][key]['average_precision']:.4f} rounds={n}", flush=True)
    card["average_precision_both_lines"] = float(average_precision_score(y, oof))
    print(f"[both] direct AP={card['average_precision_both_lines']:.4f}")

    # blend, measured where both models were blind: the panel backtest (labels to September) and the direct folds
    bt = paths.MODELS / "churn" / "backtest_oct_panel.parquet"
    if bt.exists():
        j = pd.read_parquet(bt).merge(pd.DataFrame({"msisdn": X["msisdn"].values, "p_direct": oof}), on="msisdn")
        card["blend_check"] = {f"{w:.1f}": float(average_precision_score(j["y"], w * j["p_panel"] + (1 - w) * j["p_direct"])) for w in (0.0, 0.4, 0.5, 0.6, 0.7, 1.0)}
        print("blend (weight of the panel -> AP):", {k: round(v, 4) for k, v in card["blend_check"].items()})
    panel = pd.read_parquet(paths.MODELS / "churn" / "test_scores_panel.parquet").rename(columns={"score": "p_panel"})
    sub = pd.DataFrame({"msisdn": T["msisdn"].values, "p_direct": test_score}).merge(panel, on="msisdn", how="left")
    sub["score"] = w_panel * sub["p_panel"].fillna(sub["p_direct"]) + (1 - w_panel) * sub["p_direct"]
    card["panel_weight"] = w_panel
    card["test_score_correlation_panel_direct"] = float(sub[["p_panel", "p_direct"]].corr(method="spearman").iloc[0, 1])
    sub[["msisdn", "score"]].to_parquet(paths.MODELS / "churn" / "test_scores_blend.parquet", index=False)
    if "--no-submit" not in argv:
        card["submission"] = write_submission("churn", sub[["msisdn", "score"]], "t1_churn")
    card["seconds"] = round(time.time() - t0, 1)
    write_card("churn_direct", card)


if __name__ == "__main__":
    main(sys.argv[1:])
