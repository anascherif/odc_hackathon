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

# Candidate band layouts (cumulative shares of customers, lowest risk first). Each band holds at least 1.2 %.
# The hub learns each segment's complaint rate on half of the customers, so very thin bands are noisy:
# the layout is chosen per product on the validation month with the hub's own procedure.
LAYOUTS = {
    "10 bands": [0, .40, .60, .75, .85, .91, .95, .97, .982, .988, 1.0],
    "8 bands": [0, .50, .70, .82, .90, .94, .97, .985, 1.0],
    "6 bands": [0, .60, .80, .90, .95, .98, 1.0],
    "5 bands": [0, .70, .88, .95, .98, 1.0],
}
DROP = {"msisdn", "as_of", "mi", "home_site", "label_next", "ligne_pdt", "label_tech", "label_any"}
PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_data_in_leaf=200, feature_fraction=0.7,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, max_cat_to_onehot=8, cat_smooth=50,
              verbose=-1, num_threads=8, seed=7)
LINES = {"mobile": "Mobile", "maxbox": "FWA 5G"}
SEEDS = (7, 11, 23)


def build_panel() -> pd.DataFrame:
    """The shared feature table plus the label: a technical contact in the month after `as_of`."""
    con = connect()
    S, F = paths.SLIM, paths.FEATURES
    con.execute(f"""
      CREATE TEMP TABLE fam AS
      SELECT contact_id, family FROM '{F}/contact_family.parquet'
      UNION ALL
      SELECT contact_id, CASE WHEN typologie LIKE 'RET%' THEN 'technique' WHEN typologie LIKE 'RES%' THEN 'resiliation' ELSE 'commerciale' END
      FROM '{S}/task_typology_train.parquet' WHERE contact_id NOT IN (SELECT contact_id FROM '{F}/contact_family.parquet')""")
    con.execute(f"""
      CREATE TEMP TABLE nx AS
      SELECT c.msisdn, year(c.creation_date) * 12 + month(c.creation_date) AS mi,
             count(*) AS c_all, count(*) FILTER (f.family = 'technique') AS c_tech
      FROM '{S}/complaints_meta.parquet' c LEFT JOIN fam f USING (contact_id)
      WHERE c.creation_date IS NOT NULL GROUP BY 1, 2""")
    df = con.execute(f"""
      SELECT f.*, coalesce(nx.c_tech > 0, false)::INT AS label_tech, coalesce(nx.c_all > 0, false)::INT AS label_any
      FROM '{F}/features_customer_month.parquet' f LEFT JOIN nx ON nx.msisdn = f.msisdn AND nx.mi = f.mi + 1""").df()
    for c in CATS + ["contract_status_lag1"]:
        df[c] = df[c].astype("category")
    return df


def bands(score: np.ndarray, edges: list[float]) -> np.ndarray:
    """Band number 1 (lowest risk) upwards, by rank so every band has its planned share."""
    rank = pd.Series(score).rank(method="first").values / len(score)
    return np.searchsorted(edges[1:-1], rank, side="right") + 1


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
    card: dict = {"task": "T4 segmentation", "version": "v2: BSS, contact history and recency, home-site network history",
                  "label": "a technical contact in the month after as_of (typed contacts only: task labels, CRM, contact-reason model)",
                  "lines": {}}
    out = []
    for key, line in LINES.items():
        d = df[df["ligne_pdt"] == line]
        ids = set(cust.loc[cust["product"] == key, "msisdn"])
        tr, va = d[(d["as_of"] >= 202603) & (d["as_of"] <= 202609)], d[(d["as_of"] == 202610) & d["msisdn"].isin(ids)]
        p, its = np.zeros(len(va)), []
        for s in SEEDS:
            m = lgb.train({**PARAMS, "seed": s, "metric": "auc"}, lgb.Dataset(tr[feats], tr["label_tech"]), 1500,
                          valid_sets=[lgb.Dataset(va[feats], va["label_tech"])], callbacks=[lgb.early_stopping(100, verbose=False)])
            p += m.predict(va[feats]) / len(SEEDS)
            its.append(m.best_iteration)
        y = va["label_tech"].values
        layout_auc = {name: float(np.mean([hub_like_auc(bands(p, e), y, s) for s in range(60)])) for name, e in LAYOUTS.items()}
        best = max(layout_auc, key=layout_auc.get)
        edges = LAYOUTS[best]
        res = {"validation_customers": int(len(va)), "technical_rate_november": float(y.mean()), "positives": int(y.sum()),
               "auc_score": float(roc_auc_score(y, p)), "hub_like_auc_by_layout": layout_auc, "layout": best,
               "auc_past_contact_rule": float(roc_auc_score(y, va["n_contacts_all"].values)),
               "rate_by_band": pd.Series(y).groupby(bands(p, edges)).mean().round(5).to_dict()}
        full = d[(d["as_of"] >= 202603) & (d["as_of"] <= 202610)]
        now = d[(d["as_of"] == 202611) & d["msisdn"].isin(ids)]
        rounds = int(np.mean(its) * 1.1) + 1
        finals = [lgb.train({**PARAMS, "seed": s}, lgb.Dataset(full[feats], full["label_tech"]), rounds) for s in SEEDS]
        risk = np.mean([m.predict(now[feats]) for m in finals], axis=0)
        s_now = bands(risk, edges)
        out.append(pd.DataFrame({"msisdn": now["msisdn"].values, "segment": [f"R{b:02d}" for b in s_now], "risk": risk}))
        missing = ids - set(now["msisdn"])
        if missing:  # no November row: lowest band
            out.append(pd.DataFrame({"msisdn": list(missing), "segment": "R01", "risk": 0.0}))
            res["customers_without_november_row"] = len(missing)
        imp = pd.Series(finals[0].feature_importance("gain"), index=feats).sort_values(ascending=False)
        res["top_features_by_gain"] = [{"feature": f, "gain_share": round(float(v / imp.sum()), 4)} for f, v in imp.head(15).items()]
        card["lines"][key] = res
        print(f"[{key}] Nov positives={res['positives']} AUC score={res['auc_score']:.4f} past-contact rule={res['auc_past_contact_rule']:.4f}")
        print(f"        hub-like AUC by layout: { {k: round(v, 4) for k, v in layout_auc.items()} } -> {best}", flush=True)
    allseg = pd.concat(out)
    allseg.to_parquet(paths.FEATURES / "segment_risk.parquet", index=False)
    card["mean_auc_hub_like"] = float(np.mean([card["lines"][k]["hub_like_auc_by_layout"][card["lines"][k]["layout"]] for k in LINES]))
    card["segments_total"] = int(allseg["segment"].nunique())
    print(f"mean hub-like AUC = {card['mean_auc_hub_like']:.4f}  segments in file = {card['segments_total']}")
    # the same names are used for both products (the hub checks sizes and rates per product), at most 10 in total
    assert 4 <= card["segments_total"] <= 10, card["segments_total"]
    if "--no-submit" not in argv:
        card["submission"] = write_submission("segmentation", allseg[["msisdn", "segment"]], "t4_segmentation")
    card["seconds"] = round(time.time() - t0, 1)
    write_card("segmentation", card)


if __name__ == "__main__":
    main(sys.argv[1:])
