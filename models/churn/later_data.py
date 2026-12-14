"""T1 with later-dated data: the SmartCare data sessions of 22 November to 10 December.

    python -m models.churn.later_data

Outside the original fair-play rule (data up to 30 September for test customers); used after the organisers' message
of 14 December that everything is allowed. Never used in the app: it reads the answer backwards in time (a box that is
online in December was mostly not suspended in October).

Only the data sessions are used: the voice file contains no test customer. For every customer of train.csv and test.csv
one pass over the sessions gives how the line or box shows up in the window: whether it is seen at all, on which days,
for how many hours, how many of those hours deliver nothing, the share of near-empty sessions, and so on
(the parameters built for the T3 score, here for both train and test customers).

Model: one LightGBM per product line on the September row, every month of 2026 as its own columns, the score of the clean
panel model (labels up to September only), and the session parameters. Validated by folds of train customers.
"""
from __future__ import annotations

import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold

from models.churn.direct import calendar_columns
from models.churn.train import DROP, EXCLUDED, LINES, load
from models.churn.with_smartcare import clean_scores
from models.common.cards import write_card
from models.common.submission import write_submission
from pipeline.common import paths
from pipeline.common.db import connect

PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_data_in_leaf=100, feature_fraction=0.5,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0, max_cat_to_onehot=8, cat_smooth=50, verbose=-1, num_threads=8)
DAYS = pd.date_range("2026-11-22", "2026-12-10").strftime("%Y-%m-%d").tolist()


def session_parameters() -> pd.DataFrame:
    con = connect()
    S = paths.SLIM
    up = f"read_parquet('{S}/up/*/*.parquet', hive_partitioning = true)"
    con.execute(f"CREATE TEMP TABLE t1c AS SELECT msisdn FROM '{S}/task_churn_train.parquet' UNION SELECT msisdn FROM '{S}/task_churn_test.parquet'")
    per_day = ", ".join(f"count(*) FILTER (start_time::DATE = DATE '{d}') AS up_s_{d[5:7]}{d[8:]}" for d in DAYS)
    a = con.execute(f"""
      SELECT msisdn, count(*) AS up_sessions, sum(dl_traffic_kb) AS up_dl_kb, sum(ul_traffic_kb) AS up_ul_kb,
        count(DISTINCT start_time::DATE) AS up_days,
        count(DISTINCT start_time::DATE) FILTER (start_time < TIMESTAMP '2026-12-01') AS up_days_nov,
        count(DISTINCT start_time::DATE) FILTER (start_time >= TIMESTAMP '2026-12-01') AS up_days_dec,
        date_diff('day', DATE '2026-11-22', min(start_time)::DATE) AS up_first_day,
        date_diff('day', max(start_time)::DATE, DATE '2026-12-10') AS up_days_since_last,
        count(DISTINCT (start_time::DATE, hour(start_time))) AS up_hours,
        avg((dl_traffic_kb < 10)::INT) AS up_tiny_share, avg((dl_traffic_kb < 1)::INT) AS up_empty_share,
        avg((coalesce(dl_traffic_kb, 0) < coalesce(ul_traffic_kb, 0))::INT) AS up_ul_heavier_share,
        median(epoch(end_time) - epoch(start_time)) AS up_session_secs_med,
        avg((start_time < TIMESTAMP '2026-12-01')::INT) AS up_nov_session_share,
        median(dl_thr_kbps) FILTER (dl_traffic_kb >= 500) AS up_thr_med, median(dl_rtt_us) / 1000.0 AS up_rtt_med,
        avg(dl_tcp_retrans_pct) AS up_retr_mean, avg(dl_packet_loss_pct) AS up_loss_mean,
        avg((service_type = 'Video Streaming')::INT) AS up_video_share, avg((rat = 'NR')::INT) AS up_share_5g,
        avg((dl_thr_kbps IS NULL)::INT) AS up_no_speed_share, count(DISTINCT cell) AS up_cells,
        count(*) FILTER (dl_traffic_kb >= 10) AS up_real_sessions,
        avg((dl_traffic_kb < 10)::INT) FILTER (start_time < TIMESTAMP '2026-12-01') AS up_tiny_share_nov,
        avg((dl_traffic_kb < 10)::INT) FILTER (start_time >= TIMESTAMP '2026-12-01') AS up_tiny_share_dec,
        {per_day}
      FROM {up} WHERE msisdn IN (SELECT msisdn FROM t1c) GROUP BY 1""").df()
    h = con.execute(f"""
      SELECT msisdn, avg((dl_h < 100)::INT) AS up_empty_hour_share, median(dl_h) AS up_dl_kb_per_hour_med,
             max(n_h) AS up_sessions_busiest_hour
      FROM (SELECT msisdn, start_time::DATE AS d, hour(start_time) AS hh, sum(coalesce(dl_traffic_kb, 0)) AS dl_h, count(*) AS n_h
            FROM {up} WHERE msisdn IN (SELECT msisdn FROM t1c) GROUP BY 1, 2, 3) GROUP BY 1""").df()
    x = a.merge(h, on="msisdn", how="left")
    x["up_seen"] = 1
    x["up_sessions_per_day"] = x["up_sessions"] / x["up_days"]
    x["up_dl_kb_per_day"] = x["up_dl_kb"] / x["up_days"]
    x["up_hours_per_day"] = x["up_hours"] / x["up_days"]
    x["up_span_days"] = 19 - x["up_first_day"] - x["up_days_since_last"]
    x["up_day_share_of_span"] = x["up_days"] / x["up_span_days"].clip(lower=1)
    x["up_real_share"] = x["up_real_sessions"] / x["up_sessions"]
    return x


def main() -> None:
    t0 = time.time()
    full = load()
    base_all = [c for c in full.columns if c not in DROP and not c.startswith(EXCLUDED)]
    p_clean = clean_scores(full, base_all)
    print(f"clean panel score ready {time.time() - t0:,.0f}s", flush=True)
    df = full[full["as_of"] == 202609].copy()
    df["p_clean"] = p_clean
    wide = calendar_columns()
    ups = session_parameters()
    print(f"session parameters: {len(ups):,} customers seen, {ups.shape[1] - 1} columns {time.time() - t0:,.0f}s", flush=True)
    df = df.merge(wide, on="msisdn", how="left").merge(ups, on="msisdn", how="left")
    df["up_seen"] = df["up_seen"].fillna(0)
    up_cols = [c for c in ups.columns if c != "msisdn"]
    clean = base_all + [c for c in wide.columns if c != "msisdn"] + ["p_clean"]
    train = pd.read_parquet(paths.SLIM / "task_churn_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_churn_test.parquet")
    tr = train[["msisdn", "churn_oct"]].merge(df, on="msisdn", how="inner").reset_index(drop=True)
    te = test[["msisdn"]].merge(df, on="msisdn", how="left").reset_index(drop=True)
    y = tr["churn_oct"].values
    folds = list(StratifiedKFold(5, shuffle=True, random_state=7).split(tr, y.astype(str) + tr["ligne_pdt"].astype(str)))
    card: dict = {"warning": "uses SmartCare data sessions dated after the predicted month; not a forecasting model; never used in the app",
                  "validation": "5 folds of train customers, October labels", "seen_share": {"train": float(tr["up_seen"].mean()), "test": float(te["up_seen"].mean())}}
    res, test_score = {}, np.zeros(len(te))
    for name, feats in (("clean", clean), ("with sessions of Nov-Dec", clean + up_cols)):
        oof = np.zeros(len(tr))
        rounds = {}
        for key, line in LINES.items():
            xm = (tr["ligne_pdt"] == line).values
            its = []
            for a, b in folds:
                a, b = a[xm[a]], b[xm[b]]
                for sd in (7, 11):
                    m = lgb.train({**PARAMS, "seed": sd, "metric": "average_precision"}, lgb.Dataset(tr.iloc[a][feats], y[a]), 3000,
                                  valid_sets=[lgb.Dataset(tr.iloc[b][feats], y[b])], callbacks=[lgb.early_stopping(100, verbose=False)])
                    oof[b] += m.predict(tr.iloc[b][feats]) / 2
                    its.append(m.best_iteration)
            rounds[key] = int(np.mean(its) * 1.1) + 1
        mob = (tr["ligne_pdt"] == "Mobile").values
        res[name] = {"both": float(average_precision_score(y, oof)), "mobile": float(average_precision_score(y[mob], oof[mob])),
                     "maxbox": float(average_precision_score(y[~mob], oof[~mob])), "rounds": rounds}
        print(f"{name:26s} 5-fold AP both={res[name]['both']:.4f} mobile={res[name]['mobile']:.4f} maxbox={res[name]['maxbox']:.4f}  {time.time() - t0:,.0f}s", flush=True)
        if name != "clean":
            for key, line in LINES.items():
                xm, tm = (tr["ligne_pdt"] == line).values, (te["ligne_pdt"] == line).values
                finals = [lgb.train({**PARAMS, "seed": sd}, lgb.Dataset(tr[xm][feats], y[xm]), rounds[key]) for sd in (7, 11, 23, 42, 99)]
                test_score[tm] = np.mean([m.predict(te[tm][feats]) for m in finals], axis=0)
                imp = pd.Series(finals[0].feature_importance("gain"), index=feats).sort_values(ascending=False)
                card[f"top_inputs_{key}"] = [(f, round(float(g / imp.sum()), 3)) for f, g in imp.head(12).items()]
                print(f"   {key} top inputs: {card[f'top_inputs_{key}'][:8]}", flush=True)
            pd.DataFrame({"msisdn": tr["msisdn"].values, "y": y, "oof": oof}).to_parquet(paths.MODELS / "churn" / "later_data_oof.parquet", index=False)
    card["average_precision"] = res
    sub = pd.DataFrame({"msisdn": te["msisdn"].values, "score": np.nan_to_num(test_score, nan=0.0)})
    card["submission"] = write_submission("churn", sub, "t1_churn_later_data")
    card["seconds"] = round(time.time() - t0, 1)
    write_card("churn_later_data", card)


if __name__ == "__main__":
    main()
