"""M5. Technical-complaint risk and segmentation (task T4), first version.

    python -m models.segmentation.train

The hub scores how well the segments separate customers who make a technical complaint in
December. So the first axis of every segment is that risk, predicted from data up to 30 November:
  rows   : customer x month `as_of`, features of that month and earlier
  label  : a technical contact in the following month
  split  : train on labels up to October, test on November, then refit and score `as_of` = November

This version uses BSS and contact history. QoE and home-site QoS are added when those tables exist;
segment names and actions are written then.
"""
from __future__ import annotations

import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from models.common.cards import write_card
from models.common.submission import write_submission
from models.features.customer_month import CATS
from pipeline.common import paths
from pipeline.common.db import connect

EDGES = [0, 0.50, 0.70, 0.82, 0.90, 0.94, 0.97, 0.985, 1.0]   # 8 bands, the smallest holds 1.5 %
DROP = {"msisdn", "as_of", "mi", "home_site", "label_next", "ligne_pdt", "label_tech", "label_any"}
PARAMS = dict(objective="binary", learning_rate=0.04, num_leaves=31, min_data_in_leaf=200, feature_fraction=0.8,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, max_cat_to_onehot=8, cat_smooth=50,
              verbose=-1, num_threads=8, seed=7)
LINES = {"mobile": "Mobile", "maxbox": "FWA 5G"}


def build_panel() -> pd.DataFrame:
    con = connect()
    S, F = paths.SLIM, paths.FEATURES
    # family of each typed contact: task labels, CRM typology prefix, or the contact-reason model
    con.execute(f"""
      CREATE TEMP TABLE fam AS
      SELECT contact_id, family FROM '{F}/contact_family.parquet'
      UNION ALL
      SELECT contact_id, CASE WHEN typologie LIKE 'RET%' THEN 'technique' WHEN typologie LIKE 'RES%' THEN 'resiliation' ELSE 'commerciale' END
      FROM '{S}/task_typology_train.parquet' WHERE contact_id NOT IN (SELECT contact_id FROM '{F}/contact_family.parquet')""")
    con.execute(f"""
      CREATE TEMP TABLE cm AS
      SELECT c.msisdn, year(c.creation_date) * 12 + month(c.creation_date) AS mi,
             count(*) AS c_all, count(f.contact_id) AS c_typed,
             count(*) FILTER (f.family = 'technique') AS c_tech,
             count(*) FILTER (f.family = 'commerciale') AS c_com,
             count(*) FILTER (f.family = 'resiliation') AS c_res,
             count(DISTINCT c.creation_date::DATE) AS c_days
      FROM '{S}/complaints_meta.parquet' c LEFT JOIN fam f USING (contact_id)
      WHERE c.creation_date IS NOT NULL GROUP BY 1, 2""")
    w = "PARTITION BY f.msisdn ORDER BY f.mi"
    sums = []
    for col in ("c_all", "c_typed", "c_tech", "c_com", "c_res", "c_days"):
        sums.append(f"coalesce(cm.{col}, 0) AS {col}_now")
        for n, name in ((2, "3"), (5, "6")):
            sums.append(f"sum(coalesce(cm.{col}, 0)) OVER ({w} RANGE BETWEEN {n} PRECEDING AND CURRENT ROW) AS {col}_{name}")
        sums.append(f"sum(coalesce(cm.{col}, 0)) OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS {col}_ever")
    df = con.execute(f"""
      SELECT f.*, {", ".join(sums)},
             f.mi - max(CASE WHEN cm.c_all > 0 THEN f.mi END) OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS months_since_contact,
             f.mi - max(CASE WHEN cm.c_tech > 0 THEN f.mi END) OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS months_since_tech,
             coalesce(nx.c_tech > 0, false)::INT AS label_tech, coalesce(nx.c_all > 0, false)::INT AS label_any
      FROM '{F}/features_customer_month.parquet' f
      LEFT JOIN cm ON cm.msisdn = f.msisdn AND cm.mi = f.mi
      LEFT JOIN cm nx ON nx.msisdn = f.msisdn AND nx.mi = f.mi + 1
    """).df()
    for c in CATS + ["contract_status_lag1"]:
        df[c] = df[c].astype("category")
    return df


def bands(score: np.ndarray) -> np.ndarray:
    """Band number 1 (lowest risk) to 8, by rank so every band has its planned share."""
    rank = pd.Series(score).rank(method="first").values / len(score)
    return np.searchsorted(EDGES[1:-1], rank, side="right") + 1


def hub_like_auc(seg: np.ndarray, y: np.ndarray, seed: int = 0) -> float:
    """The hub's check: segment rates learned on one half of the customers rank the other half."""
    rng = np.random.default_rng(seed)
    half = rng.random(len(y)) < 0.5
    rate = pd.Series(y[half]).groupby(seg[half]).mean()
    s = pd.Series(seg[~half]).map(rate).fillna(y[half].mean()).values
    return float(roc_auc_score(y[~half], s)) if y[~half].sum() > 0 else float("nan")


def main(argv: list[str]) -> None:
    t0 = time.time()
    df = build_panel()
    cust = pd.read_parquet(paths.SLIM / "task_segmentation_customers.parquet")
    feats = [c for c in df.columns if c not in DROP]
    card: dict = {"task": "T4 segmentation", "version": "v1: BSS and contact history",
                  "label": "a technical contact in the month after as_of", "band_edges": EDGES, "lines": {}}
    out = []
    for key, line in LINES.items():
        d = df[df["ligne_pdt"] == line]
        ids = set(cust.loc[cust["product"] == key, "msisdn"])
        tr, va = d[(d["as_of"] >= 202603) & (d["as_of"] <= 202609)], d[(d["as_of"] == 202610) & d["msisdn"].isin(ids)]
        m = lgb.train({**PARAMS, "metric": "auc"}, lgb.Dataset(tr[feats], tr["label_tech"]), 1500,
                      valid_sets=[lgb.Dataset(va[feats], va["label_tech"])], callbacks=[lgb.early_stopping(100, verbose=False)])
        p = m.predict(va[feats])
        y = va["label_tech"].values
        seg = bands(p)
        res = {"validation_customers": int(len(va)), "technical_rate_november": float(y.mean()),
               "auc_score": float(roc_auc_score(y, p)),
               "auc_8_bands_hub_like": float(np.mean([hub_like_auc(seg, y, s) for s in range(20)])),
               "auc_past_contact_rule": float(roc_auc_score(y, va["c_all_ever"].values)),
               "rate_by_band": pd.Series(y).groupby(seg).mean().round(5).to_dict(),
               "best_iteration": int(m.best_iteration)}
        final = lgb.train(PARAMS, lgb.Dataset(d[(d["as_of"] >= 202603) & (d["as_of"] <= 202610)][feats],
                                              d[(d["as_of"] >= 202603) & (d["as_of"] <= 202610)]["label_tech"]),
                          int(m.best_iteration * 1.1) + 1)
        now = d[(d["as_of"] == 202611) & d["msisdn"].isin(ids)]
        s_now = bands(final.predict(now[feats]))
        out.append(pd.DataFrame({"msisdn": now["msisdn"].values, "segment": [f"S{b}" for b in s_now], "risk": final.predict(now[feats])}))
        missing = ids - set(now["msisdn"])
        if missing:  # no November row: lowest band
            out.append(pd.DataFrame({"msisdn": list(missing), "segment": "S1", "risk": 0.0}))
            res["customers_without_november_row"] = len(missing)
        imp = pd.Series(final.feature_importance("gain"), index=feats).sort_values(ascending=False)
        res["top_features_by_gain"] = [{"feature": f, "gain_share": round(float(v / imp.sum()), 4)} for f, v in imp.head(12).items()]
        res["segment_shares"] = pd.Series(s_now).value_counts(normalize=True).sort_index().round(4).to_dict()
        card["lines"][key] = res
        print(f"[{key}] Nov technical rate={res['technical_rate_november']:.4f} AUC score={res['auc_score']:.4f} "
              f"8 bands (hub-like)={res['auc_8_bands_hub_like']:.4f} past-contact rule={res['auc_past_contact_rule']:.4f}", flush=True)
    allseg = pd.concat(out)
    allseg.to_parquet(paths.FEATURES / "segment_risk_v1.parquet", index=False)
    card["mean_auc_hub_like"] = float(np.mean([card["lines"][k]["auc_8_bands_hub_like"] for k in LINES]))
    print(f"mean hub-like AUC = {card['mean_auc_hub_like']:.4f}")
    if "--no-submit" not in argv:
        card["submission"] = write_submission("segmentation", allseg[["msisdn", "segment"]], "t4_segmentation")
    card["seconds"] = round(time.time() - t0, 1)
    write_card("segmentation", card)


if __name__ == "__main__":
    main(sys.argv[1:])
