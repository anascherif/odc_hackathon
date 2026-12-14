"""M10. Trajectory profiles (brief objective 3) and bad starts (objective 1).

    python -m models.profiles.build

Trajectories: each customer's 11 months of usage and top-ups are reduced to a few shape features
(trend, volatility, months at zero, largest drop, end against start), then clustered. Clusters are
named from their centres, so a name always describes what the numbers show. The month a customer
breaks from their own pattern is taken from the behaviour table.

Bad starts: customers who joined during the year are compared, on their first three months, with
the other newcomers of the same product line. An isolation forest scores how unusual a start is;
the reasons given are the measures that sit in the worst tenth of the cohort.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from models.common.cards import write_card
from pipeline.common import paths
from pipeline.common.db import connect

K = 5


def trajectories(con) -> dict:
    df = con.execute(f"""
      WITH b AS (
        SELECT msisdn, CASE WHEN ligne_pdt = 'Mobile' THEN 'mobile' ELSE 'maxbox' END AS product, (month // 100) * 12 + month % 100 AS mi,
               TRY_CAST(total_usage_data AS DOUBLE) AS du, TRY_CAST(total_recharge AS DOUBLE) AS rc, TRY_CAST(flag_30 AS DOUBLE) AS f30,
               TRY_CAST(usage_voix AS DOUBLE) AS uv,
               coalesce(TRY_CAST(montant_achat_sos_data AS DOUBLE), 0) + coalesce(TRY_CAST(montant_achat_sos_voix AS DOUBLE), 0) + coalesce(TRY_CAST(montant_achat_sos_2en1 AS DOUBLE), 0) AS sos
        FROM '{paths.SLIM}/bss_month.parquet'
      ), a AS (
        SELECT *, CASE WHEN product = 'mobile' THEN du + 1e6 * uv ELSE du END AS act,      -- one activity measure per line
               row_number() OVER (PARTITION BY msisdn ORDER BY mi) AS k, count(*) OVER (PARTITION BY msisdn) AS n
        FROM b
      )
      SELECT msisdn, any_value(product) AS product, count(*) AS months,
             avg(act) AS level, stddev_samp(act) / nullif(avg(act), 0) AS volatility,
             avg((act = 0)::INT) AS zero_share, avg(f30) AS active_share,
             regr_slope(act, k) / nullif(avg(act), 0) AS trend,
             avg(act) FILTER (k > n - 3) / nullif(avg(act) FILTER (k <= 3), 0) AS end_vs_start,
             min(act / nullif(lag_act, 0)) AS worst_month_ratio,
             sum(sos) / nullif(sum(rc), 0) AS sos_share, avg((rc > 0)::INT) AS recharge_month_share
      FROM (SELECT *, lag(act) OVER (PARTITION BY msisdn ORDER BY mi) AS lag_act FROM a)
      GROUP BY 1 HAVING count(*) >= 6""").df()
    out, card = [], {}
    for product, d in df.groupby("product"):
        feats = ["volatility", "zero_share", "active_share", "trend", "end_vs_start", "worst_month_ratio"] + (["sos_share", "recharge_month_share"] if product == "mobile" else [])
        x = d[feats].copy()
        x["end_vs_start"] = x["end_vs_start"].clip(0, 3); x["worst_month_ratio"] = x["worst_month_ratio"].clip(0, 2)
        x["trend"] = x["trend"].clip(-0.3, 0.3); x["volatility"] = x["volatility"].clip(0, 3)
        if "sos_share" in x:
            x["sos_share"] = x["sos_share"].clip(0, 2)
        x = x.fillna(x.median())
        z = StandardScaler().fit_transform(x)
        km = KMeans(n_clusters=K, n_init=10, random_state=7).fit(z)
        sample = np.random.default_rng(7).choice(len(z), min(len(z), 15000), replace=False)
        sil = float(silhouette_score(z[sample], km.labels_[sample]))
        centres = x.groupby(km.labels_).mean()
        names = {}
        for c, r in centres.iterrows():      # a name is read off the centre, in this order of precedence
            if r["zero_share"] > 0.9 or r["active_share"] < 0.15:
                n = "dormant all year"
            elif r["end_vs_start"] < 0.2 and r["zero_share"] > 0.4:
                n = "went silent during the year"
            elif product == "mobile" and r.get("sos_share", 0) > 0.25:
                n = "SOS-credit dependent"
            elif r["end_vs_start"] < 0.6 and r["worst_month_ratio"] < 0.35:
                n = "sudden drop"
            elif r["end_vs_start"] < 0.8 or r["trend"] < -0.04:
                n = "slowly fading"
            elif r["end_vs_start"] > 1.3 or r["trend"] > 0.04:
                n = "growing"
            elif r["volatility"] > 1.0:
                n = "irregular user"
            else:
                n = "steady user"
            names[c] = n
        seen: dict[str, int] = {}
        for c in sorted(names):               # two clusters can share a description: keep them apart
            seen[names[c]] = seen.get(names[c], 0) + 1
            if seen[names[c]] > 1:
                names[c] = f"{names[c]} ({seen[names[c]]})"
        d = d.assign(profile=[names[c] for c in km.labels_])
        out.append(d[["msisdn", "product", "profile", "trend", "end_vs_start", "zero_share", "volatility", "sos_share"]])
        sizes = d["profile"].value_counts()
        card[product] = {"customers": int(len(d)), "silhouette": round(sil, 3),
                         "profiles": {n: {"customers": int(sizes[n]), "share_pct": round(100 * sizes[n] / len(d), 1),
                                          **{f: round(float(centres.loc[c, f]), 2) for f in feats}} for c, n in names.items()}}
        print(f"[{product}] {len(d):,} customers, silhouette {sil:.3f}: " + ", ".join(f"{n} {100 * sizes[n] / len(d):.0f}%" for n in sizes.index))
    res = pd.concat(out)
    brk = con.execute(f"""SELECT msisdn, min(month) FILTER (break_data = 1) AS break_month FROM '{paths.mart('behaviour_month')}' GROUP BY 1""").df()
    res = res.merge(brk, on="msisdn", how="left")
    res.to_parquet(paths.mart("trajectories"), index=False)
    card["customers_with_a_break"] = int(res["break_month"].notna().sum())
    return card


def bad_starts(con) -> dict:
    df = con.execute(f"""
      WITH b AS (
        SELECT msisdn, CASE WHEN ligne_pdt = 'Mobile' THEN 'mobile' ELSE 'maxbox' END AS product, month, (month // 100) * 12 + month % 100 AS mi,
               TRY_CAST(life_time AS DOUBLE) AS lt, TRY_CAST(total_usage_data AS DOUBLE) AS du, TRY_CAST(total_recharge AS DOUBLE) AS rc,
               TRY_CAST(flag_30 AS DOUBLE) AS f30, TRY_CAST(flag_facturation AS DOUBLE) AS ff,
               CASE WHEN ligne_pdt = 'Mobile' THEN churn_mobile ELSE churn_max END AS churn, offer_name,
               min((month // 100) * 12 + month % 100) OVER (PARTITION BY msisdn) AS first_mi
        FROM '{paths.SLIM}/bss_month.parquet'
      ), newc AS (     -- joined during the year: first seen after January, and young when first seen
        SELECT * FROM b WHERE first_mi > 2026 * 12 + 1 AND mi - first_mi <= 2
               AND msisdn IN (SELECT msisdn FROM b WHERE mi = first_mi AND coalesce(lt, 0) <= 2)
      ), cm AS (
        SELECT msisdn, year(creation_date) * 12 + month(creation_date) AS mi, count(*) AS n FROM '{paths.SLIM}/complaints_meta.parquet' GROUP BY 1, 2
      )
      SELECT n.msisdn, any_value(n.product) AS product, min(n.month) AS first_month, any_value(n.offer_name) AS offer_name, count(*) AS months_seen,
             avg(n.f30) AS active_share, sum(n.du) AS data_3m, avg((n.du > 0)::INT) AS data_month_share,
             max(n.du) FILTER (n.mi = n.first_mi + 2) / nullif(max(n.du) FILTER (n.mi = n.first_mi), 0) AS data_m3_vs_m1,
             sum(n.rc) AS recharge_3m, avg((n.rc > 0)::INT) AS recharge_month_share, max(n.churn) AS churned_in_3m,
             coalesce(sum(cm.n), 0) AS contacts_3m
      FROM newc n LEFT JOIN cm ON cm.msisdn = n.msisdn AND cm.mi = n.mi
      GROUP BY 1 HAVING count(*) >= 2""").df()
    out, card = [], {}
    for product, d in df.groupby("product"):
        feats = ["active_share", "data_3m", "data_month_share", "data_m3_vs_m1", "contacts_3m", "churned_in_3m"] + (["recharge_3m", "recharge_month_share"] if product == "mobile" else [])
        x = d[feats].copy()
        x["data_3m"] = np.log1p(x["data_3m"].clip(lower=0)); x["data_m3_vs_m1"] = x["data_m3_vs_m1"].clip(0, 3)
        if "recharge_3m" in x:
            x["recharge_3m"] = np.log1p(x["recharge_3m"].clip(lower=0))
        x = x.fillna(x.median())
        iso = IsolationForest(n_estimators=200, contamination=0.10, random_state=7).fit(x)
        score = -iso.score_samples(x)
        # "bad" means unusual on the unhealthy side: a start that is unusually good is not flagged
        p10 = x.quantile(0.10); p90 = x.quantile(0.90)
        reasons = []
        for i in range(len(x)):
            r = x.iloc[i]
            why = []
            if r["active_share"] <= min(p10["active_share"], 0.5): why.append("line rarely active")
            if r["data_month_share"] == 0: why.append("no data use at all")
            elif r["data_m3_vs_m1"] < 0.5 and d.iloc[i]["months_seen"] >= 3: why.append("data use halved by the third month")
            if r["contacts_3m"] >= max(p90["contacts_3m"], 2): why.append(f"{int(r['contacts_3m'])} contacts with customer care")
            if r["churned_in_3m"] == 1: why.append("line inactive or box suspended within three months")
            if "recharge_month_share" in r and r["recharge_month_share"] == 0: why.append("no top-up")
            reasons.append("; ".join(why))
        d = d.assign(unusual_score=score, reasons=reasons)
        d["bad_start"] = ((d["unusual_score"] >= np.quantile(score, 0.90)) & (d["reasons"] != "")).astype(int)
        out.append(d)
        top = d.loc[d["bad_start"] == 1, "reasons"].str.split("; ").explode().value_counts().head(5).to_dict()
        card[product] = {"new_customers": int(len(d)), "bad_starts": int(d["bad_start"].sum()),
                         "share_pct": round(100 * d["bad_start"].mean(), 1), "most_frequent_reasons": top}
        print(f"[{product}] {len(d):,} new customers, {int(d['bad_start'].sum()):,} bad starts ({100 * d['bad_start'].mean():.1f} %): {top}")
    res = pd.concat(out)
    res.to_parquet(paths.mart("bad_starts"), index=False)
    return card


def main() -> None:
    t0 = time.time()
    con = connect(threads=4)
    card = {"trajectories": trajectories(con), "bad_starts": bad_starts(con)}
    card["seconds"] = round(time.time() - t0, 1)
    write_card("profiles", card)


if __name__ == "__main__":
    main()
