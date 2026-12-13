"""Churn task T1, variant that also joins SmartCare, as the task README allows.

    python -m models.churn.with_smartcare

WARNING: SmartCare covers 12 November to 10 December, after the October month being predicted.
A box or line seen in SmartCare in November was mostly not lost in October, so these columns
carry the answer backwards in time. The same holds for the segmentation task's list of customers
"active in November 2026", which is also joined here and reported separately. This variant is NOT a forecasting model and is never used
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
      "sc_video_sessions", "sc_calls", "sc_data_days", "sc_first_day", "sc_last_day", "sc_days", "sc_dl_gb",
      "sc_sessions_per_day", "sc_gb_per_day", "sc_call_days", "sc_call_first", "sc_call_last", "sc_days_nov", "sc_days_dec",
      "in_november_list"]


def smartcare() -> pd.DataFrame:
    con = connect(threads=4)
    M, S = paths.MARTS, paths.SLIM
    return con.execute(f"""
      WITH d AS (SELECT msisdn, min(day) AS d0, max(day) AS d1, count(DISTINCT day) AS days, sum(dl_kb) / 1e6 AS gb, sum(sessions) AS sess,
                        count(DISTINCT day) FILTER (day < DATE '2026-12-01') AS days_nov, count(DISTINCT day) FILTER (day >= DATE '2026-12-01') AS days_dec
                 FROM '{M}/qoe_data_daily.parquet' GROUP BY 1),
           v AS (SELECT msisdn, count(DISTINCT day) AS call_days, min(day) AS c0, max(day) AS c1 FROM '{M}/qoe_voice_daily.parquet' GROUP BY 1),
           ids AS (SELECT msisdn FROM '{M}/customer_qoe.parquet' UNION SELECT msisdn FROM '{S}/task_segmentation_customers.parquet')
      SELECT ids.msisdn, (q.msisdn IS NOT NULL)::INT AS sc_seen, q.qoe AS sc_qoe, q.qoe_data AS sc_qoe_data, q.qoe_video AS sc_qoe_video,
             q.qoe_voice AS sc_qoe_voice, q.qoe_access AS sc_qoe_access, q.data_sessions AS sc_data_sessions,
             q.video_sessions AS sc_video_sessions, q.calls AS sc_calls, q.data_days AS sc_data_days,
             date_diff('day', DATE '2026-11-12', d.d0) AS sc_first_day, date_diff('day', DATE '2026-11-12', d.d1) AS sc_last_day,
             d.days AS sc_days, d.gb AS sc_dl_gb, d.sess / nullif(d.days, 0) AS sc_sessions_per_day, d.gb / nullif(d.days, 0) AS sc_gb_per_day,
             v.call_days AS sc_call_days, date_diff('day', DATE '2026-11-12', v.c0) AS sc_call_first, date_diff('day', DATE '2026-11-12', v.c1) AS sc_call_last,
             d.days_nov AS sc_days_nov, d.days_dec AS sc_days_dec,
             -- the segmentation task lists the customers "active in November 2026"
             (ids.msisdn IN (SELECT msisdn FROM '{S}/task_segmentation_customers.parquet'))::INT AS in_november_list
      FROM ids LEFT JOIN '{M}/customer_qoe.parquet' q USING (msisdn) LEFT JOIN d USING (msisdn) LEFT JOIN v USING (msisdn)""").df()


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
    df["sc_seen"] = df["sc_seen"].fillna(0)
    df["in_november_list"] = df["in_november_list"].fillna(0)
    train = pd.read_parquet(paths.SLIM / "task_churn_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_churn_test.parquet")
    base = [c for c in df.columns if c not in DROP and not c.startswith(NETWORK_PREFIXES) and c not in SC]
    tr = train[["msisdn", "churn_oct"]].merge(df, on="msisdn", how="inner")
    te = test[["msisdn"]].merge(df, on="msisdn", how="left")
    y = tr["churn_oct"].values
    res = {}
    params = {**PARAMS, "num_leaves": 31, "min_data_in_leaf": 100, "learning_rate": 0.08, "num_threads": 8}
    rounds = {}
    sc_only = [c for c in SC if c != "in_november_list"]
    for name, feats in (("clean (no later data)", base), ("+ SmartCare", base + sc_only), ("+ SmartCare + November list", base + SC)):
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
    p = np.mean([lgb.train({**params, "seed": s}, lgb.Dataset(tr[feats], y), rounds["+ SmartCare + November list"]).predict(te[feats]) for s in (7, 11, 23, 42, 99)], axis=0)
    sub = pd.DataFrame({"msisdn": te["msisdn"].values, "score": np.nan_to_num(p, nan=0.0)})
    path = write_submission("churn", sub, "t1_churn_with_smartcare")
    write_card("churn_with_smartcare", {
        "warning": "uses SmartCare (12 Nov to 10 Dec) and the list of customers active in November, both dated after the predicted month; not a forecasting model; never used in the app",
        "validation": "5 folds on the train customers' September rows, label October", "average_precision": res,
        "test_customers_seen_in_smartcare": int(te["sc_seen"].sum()), "test_customers_in_november_list": int(te["in_november_list"].sum()), "submission": path, "seconds": round(time.time() - t0, 1)})


if __name__ == "__main__":
    main()
