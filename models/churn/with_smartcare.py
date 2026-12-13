"""Churn task T1, variant that also joins SmartCare, as the task README allows.

    python -m models.churn.with_smartcare

WARNING: SmartCare covers 12 November to 10 December, after the October month being predicted.
A box or line seen in SmartCare in November was mostly not lost in October, so these columns
carry the answer backwards in time.

Evidence on intent: the organisers removed every test customer from the voice file, and their
complaints after 30 September. The user plane still contains them, at the same rate as train
customers. So later records were meant to be unavailable, and the user plane looks like an oversight.
Only user-plane columns are used here (voice columns would exist for train customers only). This variant is NOT a forecasting model and is never used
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

# User-plane columns only. The voice file contains NO test customer (the organisers removed them), so any
# voice-derived column exists for train customers only and would mislead the model on the test set.
# User-plane coverage is the same in train and test (mobile 23.6 % / 23.3 %, Maxbox 76.1 % / 76.4 %).
SC = ["up_seen", "up_days", "up_days_nov", "up_days_dec", "up_first_day", "up_last_day", "up_sessions", "up_gb",
      "up_sessions_per_day", "up_gb_per_day", "up_video_sessions", "up_qoe_data", "up_qoe_video", "up_qoe_access",
      "up_thr", "up_lat", "up_rel", "up_con"]


def smartcare() -> pd.DataFrame:
    con = connect(threads=4)
    M = paths.MARTS
    return con.execute(f"""
      WITH d AS (SELECT msisdn, min(day) AS d0, max(day) AS d1, count(DISTINCT day) AS days, sum(dl_kb) / 1e6 AS gb, sum(sessions) AS sess,
                        sum(sessions) FILTER (usage = 'video') AS vsess,
                        count(DISTINCT day) FILTER (day < DATE '2026-12-01') AS days_nov, count(DISTINCT day) FILTER (day >= DATE '2026-12-01') AS days_dec
                 FROM '{M}/qoe_data_daily.parquet' GROUP BY 1)
      SELECT d.msisdn, 1 AS up_seen, d.days AS up_days, d.days_nov AS up_days_nov, d.days_dec AS up_days_dec,
             date_diff('day', DATE '2026-11-22', d.d0) AS up_first_day, date_diff('day', DATE '2026-11-22', d.d1) AS up_last_day,
             d.sess AS up_sessions, d.gb AS up_gb, d.sess / nullif(d.days, 0) AS up_sessions_per_day, d.gb / nullif(d.days, 0) AS up_gb_per_day,
             coalesce(d.vsess, 0) AS up_video_sessions,
             q.qoe_data AS up_qoe_data, q.qoe_video AS up_qoe_video, q.qoe_access AS up_qoe_access,
             q.data_throughput AS up_thr, q.data_latency AS up_lat, q.data_reliability AS up_rel, q.data_continuity AS up_con
      FROM d LEFT JOIN '{M}/customer_qoe.parquet' q USING (msisdn)""").df()


def clean_scores(full: pd.DataFrame, feats: list[str]) -> pd.Series:
    """Score of a clean model trained on labels up to September only, for every September row.

    It never saw an October label, so it can be used as a feature without leaking the answer.
    It carries what the 8 earlier monthly panels teach, which the September rows alone cannot.
    """
    out = pd.Series(0.0, index=full.index[full["as_of"] == 202609])
    for line in ("Mobile", "FWA 5G"):
        d = full[(full["ligne_pdt"] == line) & full["label_next"].notna()]
        tr = d[d["as_of"] <= 202608]
        m = lgb.train({**PARAMS, "num_threads": 8}, lgb.Dataset(tr[feats], tr["label_next"]), 500 if line == "Mobile" else 120)
        rows = full[(full["as_of"] == 202609) & (full["ligne_pdt"] == line)]
        out.loc[rows.index] = m.predict(rows[feats])
    return out


def main() -> None:
    t0 = time.time()
    full = load()
    base_all = [c for c in full.columns if c not in DROP and not c.startswith(NETWORK_PREFIXES)]
    p_clean = clean_scores(full, base_all)
    df = full[full["as_of"] == 202609].copy()
    df["p_clean"] = p_clean
    df = df.merge(smartcare(), on="msisdn", how="left")
    df["up_seen"] = df["up_seen"].fillna(0)
    train = pd.read_parquet(paths.SLIM / "task_churn_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_churn_test.parquet")
    base = [c for c in df.columns if c not in DROP and not c.startswith(NETWORK_PREFIXES) and c not in SC]
    tr = train[["msisdn", "churn_oct"]].merge(df, on="msisdn", how="inner")
    te = test[["msisdn"]].merge(df, on="msisdn", how="left")
    y = tr["churn_oct"].values
    res = {}
    params = {**PARAMS, "num_leaves": 31, "min_data_in_leaf": 100, "learning_rate": 0.08, "num_threads": 8}
    rounds = {}
    for name, feats in (("clean (no later data)", base), ("+ user plane (Nov-Dec)", base + SC)):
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
    p = np.mean([lgb.train({**params, "seed": s}, lgb.Dataset(tr[feats], y), rounds["+ user plane (Nov-Dec)"]).predict(te[feats]) for s in (7, 11, 23, 42, 99)], axis=0)
    sub = pd.DataFrame({"msisdn": te["msisdn"].values, "score": np.nan_to_num(p, nan=0.0)})
    path = write_submission("churn", sub, "t1_churn_with_smartcare")
    write_card("churn_with_smartcare", {
        "warning": "uses the SmartCare user plane (22 Nov to 10 Dec), dated after the predicted month; not a forecasting model; never used in the app. The organisers removed the test customers from the voice file and from complaints after 30 September, which shows they meant later records to be unavailable: the user plane looks like an oversight",
        "validation": "5 folds on the train customers' September rows, label October", "average_precision": res,
        "test_customers_seen_in_user_plane": int(te["up_seen"].sum()),
        "train_test_coverage_check": {"train_seen_share": float(tr["up_seen"].mean()), "test_seen_share": float(te["up_seen"].mean())}, "submission": path, "seconds": round(time.time() - t0, 1)})


if __name__ == "__main__":
    main()
