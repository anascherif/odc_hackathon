"""M5. Technical-complaint risk and segmentation (task T4).

    python -m models.segmentation.train

The hub scores how well the segments separate customers who make a technical complaint in
December. So the first axis of every segment is that risk, predicted from data up to 30 November:
  rows   : customer x month `as_of`, features of that month and earlier
  label  : probability of at least one technical contact in the following month
  split  : train on labels up to October, test on November, then refit and score `as_of` = November

Why the label is a probability. Only part of the contacts in the lot carry a type: those of the
customers sampled for the contact-reason task. A label built from typed contacts alone would be
positive only for sampled customers, and the model would learn "was this customer sampled" instead
of "will this customer complain". So every contact gets a probability of being technical:
  known type (task label, CRM)  -> 1 or 0
  unknown type                  -> P(not "other") for the product x P(technical) from the contact-reason model
and history features are built the same way for every customer.

The check reported is the hub's own procedure applied to the probability label, on all customers.
(An AUC restricted to the sampled customers is not used: they were sampled because they have a typed
contact somewhere in the year, so one with no history must have it in the test month, which reverses
the relation between history and outcome inside that group.)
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
# One layout for both products, so a segment name means the same thing everywhere. 8 bands cost about 0.003 of
# AUC against 10 (measured with the hub's procedure) and give segments a person can name and act on.
FINAL_LAYOUT = "8 bands"
NAMES = ["S1_silent_line", "S2_stable_no_contact", "S3_stable_first_signs", "S4_occasional_caller",
         "S5_past_complainer", "S6_recent_complainer", "S7_repeat_complainer", "S8_open_case"]
DROP = {"msisdn", "as_of", "mi", "home_site", "label_next", "ligne_pdt", "label_tech", "label_any", "exact_labels"}
PARAMS = dict(objective="cross_entropy", learning_rate=0.03, num_leaves=31, min_data_in_leaf=200, feature_fraction=0.7,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, max_cat_to_onehot=8, cat_smooth=50,
              verbose=-1, num_threads=8, seed=7)
LINES = {"mobile": "Mobile", "maxbox": "FWA 5G"}
SEEDS = (7, 11, 23)


TYPED_COLS_PREFIX = ("c_typed", "c_tech", "c_com", "c_res")
TYPED_COLS = ("months_since_tech", "months_since_res")


def build_panel() -> tuple[pd.DataFrame, dict]:
    """Shared feature table, soft contact-type history for every customer, and the probability label."""
    con = connect()
    S, F = paths.SLIM, paths.FEATURES
    # 1. every contact: probability of each type
    con.execute(f"""
      CREATE TEMP TABLE known AS
      SELECT contact_id, type_reclamation AS fam FROM '{S}/task_contact_reason_train.parquet'
      UNION ALL
      SELECT contact_id, CASE WHEN typologie LIKE 'RET%' THEN 'technique' WHEN typologie LIKE 'RES%' THEN 'resiliation' ELSE 'commerciale' END
      FROM '{S}/task_typology_train.parquet' WHERE contact_id NOT IN (SELECT contact_id FROM '{S}/task_contact_reason_train.parquet')
      UNION ALL
      SELECT contact_id, 'autre' FROM '{S}/complaints_meta.parquet' WHERE type_reclamation = 'autre'""")
    con.execute(f"""
      CREATE TEMP TABLE in_task AS
      SELECT contact_id FROM '{S}/task_contact_reason_test.parquet' UNION SELECT contact_id FROM '{S}/task_typology_test.parquet'""")
    # share of contacts that are not "other", measured on the customers whose contacts were all typed
    con.execute(f"""
      CREATE TEMP TABLE sampled AS
      SELECT DISTINCT msisdn FROM '{S}/task_contact_reason_train.parquet' UNION SELECT DISTINCT msisdn FROM '{S}/task_contact_reason_test.parquet'""")
    rate = dict(con.execute(f"""
      SELECT c.product, avg((c.contact_id IN (SELECT contact_id FROM '{S}/task_contact_reason_train.parquet' UNION ALL SELECT contact_id FROM '{S}/task_contact_reason_test.parquet'))::INT)
      FROM '{S}/complaints_meta.parquet' c WHERE c.msisdn IN (SELECT msisdn FROM sampled) GROUP BY 1""").fetchall())
    con.execute(f"""
      CREATE TEMP TABLE ct AS
      SELECT c.contact_id, c.msisdn, year(c.creation_date) * 12 + month(c.creation_date) AS mi,
             CASE WHEN k.fam IS NOT NULL THEN (k.fam = 'technique')::INT::DOUBLE
                  WHEN t.contact_id IS NOT NULL THEN p.p_technique
                  WHEN c.msisdn IN (SELECT msisdn FROM sampled) THEN 0.0       -- sampled customer, contact left out of the task: type "other"
                  ELSE (CASE c.product WHEN 'mobile' THEN {rate.get('mobile', 0.3)} ELSE {rate.get('maxbox', 0.7)} END) * p.p_technique END AS s_tech,
             CASE WHEN k.fam IS NOT NULL THEN (k.fam = 'resiliation')::INT::DOUBLE
                  WHEN t.contact_id IS NOT NULL THEN p.p_resiliation
                  WHEN c.msisdn IN (SELECT msisdn FROM sampled) THEN 0.0
                  ELSE (CASE c.product WHEN 'mobile' THEN {rate.get('mobile', 0.3)} ELSE {rate.get('maxbox', 0.7)} END) * p.p_resiliation END AS s_res,
             CASE WHEN k.fam IS NOT NULL THEN (k.fam = 'commerciale')::INT::DOUBLE
                  WHEN t.contact_id IS NOT NULL THEN p.p_commerciale
                  WHEN c.msisdn IN (SELECT msisdn FROM sampled) THEN 0.0
                  ELSE (CASE c.product WHEN 'mobile' THEN {rate.get('mobile', 0.3)} ELSE {rate.get('maxbox', 0.7)} END) * p.p_commerciale END AS s_com
      FROM '{S}/complaints_meta.parquet' c
      LEFT JOIN known k USING (contact_id) LEFT JOIN in_task t USING (contact_id)
      LEFT JOIN '{F}/contact_family_proba.parquet' p USING (contact_id)
      WHERE c.creation_date IS NOT NULL""")
    con.execute("""
      CREATE TEMP TABLE cm AS
      SELECT msisdn, mi, sum(s_tech) AS st, sum(s_res) AS sr, sum(s_com) AS sc,
             1 - exp(sum(ln(greatest(1 - s_tech, 1e-9)))) AS p_any_tech
      FROM ct GROUP BY 1, 2""")
    w = "PARTITION BY f.msisdn ORDER BY f.mi"
    soft = []
    for col in ("st", "sr", "sc"):
        soft.append(f"coalesce(cm.{col}, 0) AS {col}_now")
        soft.append(f"sum(coalesce(cm.{col}, 0)) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS {col}_3")
        soft.append(f"sum(coalesce(cm.{col}, 0)) OVER ({w} RANGE BETWEEN 5 PRECEDING AND CURRENT ROW) AS {col}_6")
        soft.append(f"sum(coalesce(cm.{col}, 0)) OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS {col}_ever")
    soft.append(f"f.mi - max(CASE WHEN cm.st >= 0.5 THEN f.mi END) OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS months_since_soft_tech")
    # how much the other customers of the same home site called for technical reasons this month and over 3 months
    soft.append("avg(coalesce(cm.st, 0)) OVER (PARTITION BY f.home_site, f.ligne_pdt, f.mi) AS site_tech_rate_now")
    soft.append("avg(coalesce(cm.p_any_tech, 0)) OVER (PARTITION BY f.home_site, f.ligne_pdt, f.mi) AS site_tech_share_now")
    soft.append("avg(coalesce(cm.p_any_tech, 0)) OVER (PARTITION BY f.localisation, f.ligne_pdt, f.mi) AS gov_tech_share_now")
    soft.append("avg(coalesce(cm.p_any_tech, 0)) OVER (PARTITION BY f.offer_name, f.mi) AS offer_tech_share_now")
    soft.append("coalesce(cm.p_any_tech, 0) AS p_any_tech_now")
    soft.append(f"max(coalesce(cm.p_any_tech, 0)) OVER ({w} RANGE BETWEEN 1 PRECEDING AND 1 PRECEDING) AS p_any_tech_lag1")
    soft.append(f"max(coalesce(cm.p_any_tech, 0)) OVER ({w} RANGE BETWEEN 2 PRECEDING AND 2 PRECEDING) AS p_any_tech_lag2")
    df = con.execute(f"""
      SELECT f.*, {", ".join(soft)},
             coalesce(nx.p_any_tech, 0.0) AS label_tech, (nx.msisdn IS NOT NULL)::INT AS label_any
      FROM '{F}/features_customer_month.parquet' f
      LEFT JOIN cm ON cm.msisdn = f.msisdn AND cm.mi = f.mi
      LEFT JOIN cm nx ON nx.msisdn = f.msisdn AND nx.mi = f.mi + 1""").df()
    for c in CATS + ["contract_status_lag1"]:
        df[c] = df[c].astype("category")
    return df, {k: round(float(v), 4) for k, v in rate.items()}


def bands(score: np.ndarray, edges: list[float]) -> np.ndarray:
    """Band number 1 (lowest risk) upwards, by rank so every band has its planned share."""
    rank = pd.Series(score).rank(method="first").values / len(score)
    return np.searchsorted(edges[1:-1], rank, side="right") + 1


def soft_auc(score: np.ndarray, y: np.ndarray) -> float:
    """AUC when the outcome is a probability: each customer counts as positive with weight y, negative with 1 - y."""
    s2 = np.concatenate([score, score])
    t2 = np.concatenate([np.ones_like(y), np.zeros_like(y)])
    w2 = np.concatenate([y, 1 - y])
    return float(roc_auc_score(t2, s2, sample_weight=w2))


def hub_like_auc(seg: np.ndarray, y: np.ndarray, seed: int = 0) -> float:
    """The hub's check: segment rates learned on one half of the customers rank the other half."""
    rng = np.random.default_rng(seed)
    half = rng.random(len(y)) < 0.5
    rate = pd.Series(y[half]).groupby(seg[half]).mean()
    s = pd.Series(seg[~half]).map(rate).fillna(y[half].mean()).values
    return soft_auc(s, y[~half])


def main(argv: list[str]) -> None:
    t0 = time.time()
    df, not_other = build_panel()
    cust = pd.read_parquet(paths.SLIM / "task_segmentation_customers.parquet")
    # typed-only history columns exist only for sampled customers: they are left out
    feats = [c for c in df.columns if c not in DROP and not c.startswith(TYPED_COLS_PREFIX) and c not in TYPED_COLS]
    card: dict = {"task": "T4 segmentation", "version": "v3: probability label defined for every customer",
                  "label": "probability of at least one technical contact in the month after as_of",
                  "share_of_contacts_not_other_by_product": not_other,
                  "lines": {}}
    out = []
    for key, line in LINES.items():
        d = df[df["ligne_pdt"] == line]
        ids = set(cust.loc[cust["product"] == key, "msisdn"])
        tr, va = d[(d["as_of"] >= 202603) & (d["as_of"] <= 202609)], d[(d["as_of"] == 202610) & d["msisdn"].isin(ids)]
        # two views of the same risk: a technical contact (probability label) and any contact at all (exact label).
        # Their rank blend is chosen on the validation month.
        def fit_predict(label: str, objective: str, tr_, te_, rounds=None):
            ps, its_ = np.zeros(len(te_)), []
            for s_ in SEEDS:
                prm = {**PARAMS, "objective": objective, "seed": s_}
                if rounds is None:
                    m_ = lgb.train({**prm, "metric": "cross_entropy" if objective == "cross_entropy" else "binary_logloss"}, lgb.Dataset(tr_[feats], tr_[label]), 1500,
                                   valid_sets=[lgb.Dataset(te_[feats], te_[label])], callbacks=[lgb.early_stopping(100, verbose=False)])
                    its_.append(m_.best_iteration)
                else:
                    m_ = lgb.train(prm, lgb.Dataset(tr_[feats], tr_[label]), rounds)
                ps += m_.predict(te_[feats]) / len(SEEDS)
            return ps, (int(np.mean(its_) * 1.1) + 1 if its_ else rounds)

        rank = lambda v: pd.Series(v).rank(pct=True).values
        p_tech, r_tech = fit_predict("label_tech", "cross_entropy", tr, va)
        p_any, r_any = fit_predict("label_any", "binary", tr, va)
        yv = va["label_tech"].values
        blends = {a: soft_auc(a * rank(p_tech) + (1 - a) * rank(p_any), yv) for a in (1.0, 0.7, 0.5, 0.3, 0.0)}
        alpha = max(blends, key=blends.get)
        if blends[alpha] < blends[1.0] + 0.003:      # keep the single model unless the blend clearly helps
            alpha = 1.0
        p = alpha * rank(p_tech) + (1 - alpha) * rank(p_any)
        y = va["label_tech"].values
        layout_auc = {name: float(np.mean([hub_like_auc(bands(p, e), y, s) for s in range(60)])) for name, e in LAYOUTS.items()}
        best = FINAL_LAYOUT
        edges = LAYOUTS[best]
        res = {"validation_customers": int(len(va)), "technical_rate_november": float(y.mean()), "expected_positives": float(y.sum()),
               "auc_score": soft_auc(p, y), "hub_like_auc_by_layout": layout_auc, "layout": best,
               "auc_past_contact_rule": soft_auc(va["n_contacts_all"].values.astype(float), y),
               "rate_by_band": pd.Series(y).groupby(bands(p, edges)).mean().round(5).to_dict()}
        full = d[(d["as_of"] >= 202603) & (d["as_of"] <= 202610)]
        now = d[(d["as_of"] == 202611) & d["msisdn"].isin(ids)]
        n_tech, _ = fit_predict("label_tech", "cross_entropy", full, now, rounds=r_tech)
        risk = rank(n_tech)
        if alpha < 1.0:
            n_any, _ = fit_predict("label_any", "binary", full, now, rounds=r_any)
            risk = alpha * rank(n_tech) + (1 - alpha) * rank(n_any)
        finals = []
        s_now = bands(risk, edges)
        out.append(pd.DataFrame({"msisdn": now["msisdn"].values, "segment": [NAMES[b - 1] for b in s_now], "risk": risk}))
        missing = ids - set(now["msisdn"])
        if missing:  # no November row: lowest band
            out.append(pd.DataFrame({"msisdn": list(missing), "segment": NAMES[0], "risk": 0.0}))
            res["customers_without_november_row"] = len(missing)
        res["blend_auc_by_weight_of_technical_model"] = {str(k): round(v, 4) for k, v in blends.items()}
        res["blend_weight_used"] = alpha
        card["lines"][key] = res
        print(f"[{key}] Nov expected positives={res['expected_positives']:.0f} AUC score={res['auc_score']:.4f} past-contact rule={res['auc_past_contact_rule']:.4f}")
        print(f"        hub-like AUC by layout: { {k: round(v, 4) for k, v in layout_auc.items()} } -> {best}", flush=True)
    allseg = pd.concat(out)
    allseg.to_parquet(paths.FEATURES / "segment_risk.parquet", index=False)
    card["mean_auc_hub_like"] = float(np.mean([card["lines"][k]["hub_like_auc_by_layout"][card["lines"][k]["layout"]] for k in LINES]))
    import yaml
    card["segments"] = yaml.safe_load((paths.REPO / "models" / "segmentation" / "segments.yaml").read_text())["segments"]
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
