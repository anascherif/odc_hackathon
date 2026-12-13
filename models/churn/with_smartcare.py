"""Churn task T1, variant that also joins SmartCare, as the task README allows.

    python -m models.churn.with_smartcare

WARNING: SmartCare covers 12 November to 10 December, after the October month being predicted.
A box or line seen in SmartCare in November was mostly not lost in October, so these columns
carry the answer backwards in time. This variant is NOT a forecasting model and is never used
in the app. It exists only because the task README lists SmartCare among the joinable data and
the test customers are present in it. Whether to submit it is a team decision.

Trained on the train customers' September rows (label: October), 5 folds by customer.
"""
from __future__ import annotations

import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold

from models.churn.train import DROP, NETWORK_PREFIXES, PARAMS, load
from models.common.cards import write_card
from models.common.submission import write_submission
from pipeline.common import paths
from pipeline.common.db import connect

SC = ["sc_seen", "sc_qoe", "sc_qoe_data", "sc_qoe_video", "sc_qoe_voice", "sc_qoe_access", "sc_data_sessions",
      "sc_video_sessions", "sc_calls", "sc_data_days", "sc_first_day", "sc_last_day", "sc_days", "sc_dl_gb"]


def smartcare() -> pd.DataFrame:
    con = connect(threads=4)
    M = paths.MARTS
    return con.execute(f"""
      WITH d AS (SELECT msisdn, min(day) AS d0, max(day) AS d1, count(DISTINCT day) AS days, sum(dl_kb) / 1e6 AS gb
                 FROM '{M}/qoe_data_daily.parquet' GROUP BY 1)
      SELECT q.msisdn, 1 AS sc_seen, q.qoe AS sc_qoe, q.qoe_data AS sc_qoe_data, q.qoe_video AS sc_qoe_video,
             q.qoe_voice AS sc_qoe_voice, q.qoe_access AS sc_qoe_access, q.data_sessions AS sc_data_sessions,
             q.video_sessions AS sc_video_sessions, q.calls AS sc_calls, q.data_days AS sc_data_days,
             date_diff('day', DATE '2026-11-12', d.d0) AS sc_first_day, date_diff('day', DATE '2026-11-12', d.d1) AS sc_last_day,
             d.days AS sc_days, d.gb AS sc_dl_gb
      FROM '{M}/customer_qoe.parquet' q LEFT JOIN d USING (msisdn)""").df()


def main() -> None:
    t0 = time.time()
    df = load()
    df = df[df["as_of"] == 202609].merge(smartcare(), on="msisdn", how="left")
    df["sc_seen"] = df["sc_seen"].fillna(0)
    train = pd.read_parquet(paths.SLIM / "task_churn_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_churn_test.parquet")
    base = [c for c in df.columns if c not in DROP and not c.startswith(NETWORK_PREFIXES) and c not in SC]
    tr = train[["msisdn", "churn_oct"]].merge(df, on="msisdn", how="inner")
    te = test[["msisdn"]].merge(df, on="msisdn", how="left")
    y = tr["churn_oct"].values
    res = {}
    params = {**PARAMS, "num_leaves": 31, "min_data_in_leaf": 100, "learning_rate": 0.08, "num_threads": 3}
    rounds = {}
    for name, feats in (("clean (no SmartCare)", base), ("with SmartCare", base + SC)):
        oof, its = np.zeros(len(tr)), []
        for a, b in StratifiedKFold(5, shuffle=True, random_state=7).split(tr, y):
            m = lgb.train({**params, "metric": "average_precision"}, lgb.Dataset(tr.iloc[a][feats], y[a]), 3000,
                          valid_sets=[lgb.Dataset(tr.iloc[b][feats], y[b])], callbacks=[lgb.early_stopping(100, verbose=False)])
            oof[b] = m.predict(tr.iloc[b][feats])
            its.append(m.best_iteration)
        rounds[name] = int(np.mean(its) * 1.1) + 1
        res[name] = {"both": float(average_precision_score(y, oof)),
                     **{k: float(average_precision_score(y[(tr["ligne_pdt"] == v).values], oof[(tr["ligne_pdt"] == v).values]))
                        for k, v in (("mobile", "Mobile"), ("maxbox", "FWA 5G"))}}
        print(f"{name:22s} 5-fold AP both={res[name]['both']:.4f} mobile={res[name]['mobile']:.4f} maxbox={res[name]['maxbox']:.4f}", flush=True)
    feats = base + SC
    p = np.mean([lgb.train({**params, "seed": s}, lgb.Dataset(tr[feats], y), rounds["with SmartCare"]).predict(te[feats]) for s in (7, 11, 23)], axis=0)
    sub = pd.DataFrame({"msisdn": te["msisdn"].values, "score": np.nan_to_num(p, nan=0.0)})
    path = write_submission("churn", sub, "t1_churn_with_smartcare")
    write_card("churn_with_smartcare", {
        "warning": "uses SmartCare dated after the predicted month; not a forecasting model; never used in the app",
        "validation": "5 folds on the train customers' September rows, label October", "average_precision": res,
        "test_customers_seen_in_smartcare": int(te["sc_seen"].sum()), "submission": path, "seconds": round(time.time() - t0, 1)})


if __name__ == "__main__":
    main()
