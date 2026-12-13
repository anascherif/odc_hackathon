"""M8. Degradation forecast: network score of each site for the next 4 weeks, with a range.

    python -m models.forecast.train

One global model over all sites (not one per site), with three quantile outputs (P10, P50, P90).
A forecast for a day in week k ahead uses only what was known at least 7 x k days before that day:
the site's recent scores, its same-weekday level, its family notes, connected users, incident minutes,
the customers it serves by product line, the weekday and the event calendar.

Backtest: the model is fitted on days up to 8 weeks before the end of the data and tested on the 8
following weeks, for every lead time. It is compared with two simple references: the same weekday
of the last known week, and the mean of the last four same weekdays.

Events (Ramadan, Eids, holidays, summer, the football World Cup) appear once each in the data, so
their effect is shown as an observed gap in the app. The model sees their flags but nothing proves
it has learned them.
"""
from __future__ import annotations

import time

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd

from models.common.cards import write_card
from pipeline.common import paths
from pipeline.common.db import connect

LEADS = (7, 14, 21, 28)
QUANTILES = {"p10": 0.10, "p50": 0.50, "p90": 0.90}
PARAMS = dict(learning_rate=0.05, num_leaves=31, min_data_in_leaf=200, feature_fraction=0.8, bagging_fraction=0.7,
              bagging_freq=1, lambda_l2=5.0, verbose=-1, num_threads=8, seed=7)
ROUNDS = 300
LAGGED = ["qos", "qos_mean7", "qos_mean28", "qos_min7", "qos_std28", "qos_wd4", "avail_mean7", "sat_mean7", "cov_mean7",
          "users_mean7", "inc_min7", "bad_share28"]


def build() -> tuple[pd.DataFrame, pd.DataFrame]:
    con = connect(threads=6)
    M = paths.MARTS
    con.execute(f"""
      CREATE TEMP TABLE r AS
      SELECT site_code, date, qos, users,
        avg(qos) OVER w7 AS qos_mean7, avg(qos) OVER w28 AS qos_mean28, min(qos) OVER w7 AS qos_min7, stddev_samp(qos) OVER w28 AS qos_std28,
        avg(qos) OVER (PARTITION BY site_code, dayofweek(date) ORDER BY date ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) AS qos_wd4,
        avg(availability) OVER w7 AS avail_mean7, avg(saturation) OVER w7 AS sat_mean7, avg(coverage) OVER w7 AS cov_mean7,
        avg(users) OVER w7 AS users_mean7, sum(incident_min) OVER w7 AS inc_min7, avg((qos < 65)::INT) OVER w28 AS bad_share28
      FROM '{M}/qos_site_day.parquet'
      WINDOW w7 AS (PARTITION BY site_code ORDER BY date RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW),
             w28 AS (PARTITION BY site_code ORDER BY date RANGE BETWEEN INTERVAL 27 DAY PRECEDING AND CURRENT ROW)""")
    # who the site serves, by product line (from BSS home sites)
    con.execute(f"""
      CREATE TEMP TABLE pop AS
      SELECT home_site AS site_code, count(*) FILTER (product = 'mobile') AS mobile_customers, count(*) FILTER (product = 'maxbox') AS maxbox_customers
      FROM '{M}/dim_customer.parquet' WHERE home_site IS NOT NULL GROUP BY 1""")
    # one row per calendar day with its event flags (built in pandas, then joined: no per-row subquery)
    ev = pd.read_csv(paths.REPO / "config" / "events_calendar.csv", parse_dates=["date_from", "date_to"])
    days = pd.DataFrame({"date": pd.date_range("2026-01-01", "2027-01-31", freq="D")})
    def flag(mask):
        out = np.zeros(len(days), int)
        for r_ in ev[mask].itertuples():
            out |= ((days["date"] >= r_.date_from) & (days["date"] <= r_.date_to)).values.astype(int)
        return out
    days["ev_ramadan"] = flag(ev["event"] == "Ramadan")
    days["ev_summer"] = flag(ev["event"] == "Summer season")
    days["ev_worldcup"] = flag(ev["event"] == "Football World Cup")
    days["ev_holiday"] = flag(ev["type"].isin(["public holiday", "religious"]) & (ev["event"] != "Ramadan"))
    days["date"] = days["date"].dt.date
    con.register("cal_df", days)
    con.execute("CREATE TEMP TABLE cal AS SELECT CAST(date AS DATE) AS date, ev_ramadan, ev_summer, ev_worldcup, ev_holiday FROM cal_df")
    flag_sql = "cal.ev_ramadan, cal.ev_summer, cal.ev_worldcup"
    holiday = "cal.ev_holiday"
    lag_cols = ", ".join(f"r.{c} AS lag_{c}" for c in LAGGED)
    parts = [f"""SELECT d.site_code, d.date, {L} AS lead, d.qos AS y, {lag_cols},
                        dayofweek(d.date) AS dow, {flag_sql}, {holiday},
                        coalesce(p.mobile_customers, 0) AS mobile_customers, coalesce(p.maxbox_customers, 0) AS maxbox_customers
                 FROM r d JOIN r ON r.site_code = d.site_code AND r.date = d.date - INTERVAL {L} DAY
                 LEFT JOIN cal ON cal.date = d.date
                 LEFT JOIN pop p ON p.site_code = d.site_code""" for L in LEADS]
    print("building history rows ...", flush=True)
    hist = con.execute(" UNION ALL ".join(parts)).df()
    # future rows: 28 days after the last observed day, each with the lead of its week
    last = con.execute("SELECT max(date) FROM r").fetchone()[0]
    fut_parts = []
    for h in range(1, 29):
        L = 7 * ((h + 6) // 7)
        fut_parts.append(f"""SELECT r.site_code, (DATE '{last}' + INTERVAL {h} DAY)::DATE AS date, {L} AS lead, NULL::DOUBLE AS y, {lag_cols},
                                    dayofweek(DATE '{last}' + INTERVAL {h} DAY) AS dow, {flag_sql}, {holiday},
                                    coalesce(p.mobile_customers, 0) AS mobile_customers, coalesce(p.maxbox_customers, 0) AS maxbox_customers
                             FROM r LEFT JOIN pop p ON p.site_code = r.site_code
                             LEFT JOIN cal ON cal.date = (DATE '{last}' + INTERVAL {h} DAY)::DATE
                             WHERE r.date = (DATE '{last}' + INTERVAL {h} DAY) - INTERVAL {L} DAY""")
    print(f"history rows={len(hist):,}; building future rows ...", flush=True)
    fut = con.execute(" UNION ALL ".join(fut_parts)).df()
    return hist, fut


def main() -> None:
    t0 = time.time()
    hist, fut = build()
    hist["date"] = pd.to_datetime(hist["date"]); fut["date"] = pd.to_datetime(fut["date"])
    feats = [c for c in hist.columns if c not in ("site_code", "date", "y")]
    hist = hist.dropna(subset=["y", "lag_qos"])
    cut = hist["date"].max() - pd.Timedelta(days=56)
    tr, te = hist[hist["date"] <= cut], hist[hist["date"] > cut].copy()
    models = {q: lgb.train({**PARAMS, "objective": "quantile", "alpha": a}, lgb.Dataset(tr[feats], tr["y"]), ROUNDS) for q, a in QUANTILES.items()}
    for q, m in models.items():
        te[q] = m.predict(te[feats])
    te["p10"], te["p90"] = np.minimum(te["p10"], te["p50"]), np.maximum(te["p90"], te["p50"])
    by_lead = {}
    for L, g in te.groupby("lead"):
        by_lead[int(L)] = {"rows": int(len(g)), "mae_model": float(np.abs(g["y"] - g["p50"]).mean()),
                           "mae_same_weekday_last_known_week": float(np.abs(g["y"] - g["lag_qos"]).mean()),
                           "mae_mean_of_4_same_weekdays": float(np.abs(g["y"] - g["lag_qos_wd4"]).mean()),
                           "share_inside_p10_p90": float(((g["y"] >= g["p10"]) & (g["y"] <= g["p90"])).mean())}
        print(f"lead {L:2d} days: MAE model={by_lead[int(L)]['mae_model']:.2f}  same weekday={by_lead[int(L)]['mae_same_weekday_last_known_week']:.2f}  "
              f"4-week weekday mean={by_lead[int(L)]['mae_mean_of_4_same_weekdays']:.2f}  inside range={100 * by_lead[int(L)]['share_inside_p10_p90']:.1f} %", flush=True)
    bad = (te["y"] < 65).astype(int)
    from sklearn.metrics import roc_auc_score
    degraded_auc = float(roc_auc_score(bad, -te["p10"])) if bad.sum() else None
    print(f"degraded days (score under 65) in the test weeks: {int(bad.sum())} of {len(te)}; ranking them with the low end of the range: AUC={degraded_auc}")
    # backtest table for the predicted-against-observed panel (national, by day and lead)
    paths.MARTS.mkdir(parents=True, exist_ok=True)
    te.groupby(["date", "lead"]).agg(observed=("y", "mean"), p10=("p10", "mean"), p50=("p50", "mean"), p90=("p90", "mean"),
                                     sites=("y", "size")).reset_index().to_parquet(paths.mart("forecast_backtest"), index=False)
    te[["site_code", "date", "lead", "y", "p10", "p50", "p90"]].rename(columns={"y": "observed"}).to_parquet(paths.mart("forecast_backtest_site"), index=False)
    # final models on all history, then the 28 future days
    final = {q: lgb.train({**PARAMS, "objective": "quantile", "alpha": a}, lgb.Dataset(hist[feats], hist["y"]), ROUNDS) for q, a in QUANTILES.items()}
    for q, m in final.items():
        fut[q] = m.predict(fut[feats])
    fut["p10"], fut["p90"] = np.minimum(fut["p10"], fut["p50"]), np.maximum(fut["p90"], fut["p50"])
    fut["at_risk"] = (fut["p10"] < 65).astype(int)
    fut[["site_code", "date", "lead", "p10", "p50", "p90", "at_risk", "ev_holiday"]].to_parquet(paths.mart("forecast_site_day"), index=False)
    (paths.MODELS / "forecast").mkdir(parents=True, exist_ok=True)
    joblib.dump({"models": final, "features": feats}, paths.MODELS / "forecast" / "forecast.joblib")
    imp = pd.Series(final["p50"].feature_importance("gain"), index=feats).sort_values(ascending=False)
    write_card("forecast", {
        "target": "site network score (QoS) per day", "horizon_days": 28, "train_until": str(cut.date()), "test_weeks": 8,
        "by_lead_days": by_lead, "degraded_day_auc_with_p10": degraded_auc, "degraded_days_in_test": int(bad.sum()),
        "forecast_from": str(fut["date"].min().date()), "forecast_to": str(fut["date"].max().date()),
        "sites_with_a_day_at_risk": int(fut.groupby("site_code")["at_risk"].max().sum()), "sites": int(fut["site_code"].nunique()),
        "top_inputs": [(f, round(float(v / imp.sum()), 3)) for f, v in imp.head(8).items()],
        "events_note": "each event appears once in the data; its effect is shown as an observed gap, not claimed as learned",
        "seconds": round(time.time() - t0, 1)})
    print(f"forecast {fut['date'].min().date()} .. {fut['date'].max().date()}: {int(fut.groupby('site_code')['at_risk'].max().sum())} of {fut['site_code'].nunique()} sites have a day whose low range is under 65")


if __name__ == "__main__":
    main()
