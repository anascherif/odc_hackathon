"""T3: one model on both sources, trained on a complete labelled rehearsal one month earlier.

    python -m models.qoe_formula.joint

The customers of the T3 list are the T1 training customers, so for them we know: the BSS state at the end of September,
the session records of the window (12 November to 10 December), and whether they churned in October. That is the T3
question shifted by one month, with its answer. A model per product learns churn in the month after the BSS row from the
BSS row, the T1 churn score and the session parameters together, on customers able to churn and seen in session data.

It is checked the way the organisers score: churners matched one to one with non-churners of the same product, offer,
tenure band and traffic bands, linear correlation on out-of-fold predictions. The same check is printed for the T1 churn
score alone and for the weighted mix used so far (churn score + session signature), so the three can be compared.

Then the model is applied one month later: BSS row of October, the same session parameters, churn in November.
What does not carry over exactly: in the rehearsal session data is seen one to two months after the churn month, in the
real task during and just after it. The session data patterns of a line that stopped are the same kind, only fresher.
"""
from __future__ import annotations

import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

from models.churn.train import DROP, EXCLUDED, load
from models.common.cards import write_card
from models.common.submission import write_submission
from models.qoe_formula.signature import AMOUNTS, EXCLUDE_PREFIX
from pipeline.common import paths

PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=15, min_data_in_leaf=60, feature_fraction=0.5,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0, max_cat_to_onehot=8, cat_smooth=50, verbose=-1, num_threads=4)
ALIGN = {"stretch": 1.5, "shift": -10.0}          # Maxbox against mobile, as measured on the rehearsal and kept in H21


def matched_sets(d: pd.DataFrame, y: np.ndarray, n: int = 20, seed0: int = 1000) -> list[np.ndarray]:
    band = lambda v, k: pd.qcut(v.fillna(-1).rank(method="first"), k, labels=False).astype(str)
    s = (d["product"] + "_" + d["offer_name"].astype(str) + "_" + d.groupby("product")["life_time"].transform(lambda v: band(v, 5))
         + "_" + d.groupby("product")["dl_kb"].transform(lambda v: band(v, 5)) + "_" + d.groupby("product")["calls"].transform(lambda v: band(v, 4)))
    groups = [g.values for _, g in pd.Series(np.arange(len(d))).groupby(s.values)]
    out = []
    for i in range(n):
        rng, pick = np.random.default_rng(seed0 + i), []
        for g in groups:
            ch, nc = g[y[g] == 1], g[y[g] == 0]
            k = min(len(ch), len(nc))
            if k:
                pick += list(rng.choice(ch, k, replace=False)) + list(rng.choice(nc, k, replace=False))
        out.append(np.array(pick))
    return out


def link(score: np.ndarray, y: np.ndarray, sets: list[np.ndarray], mask: np.ndarray | None = None) -> float:
    r = []
    for m in sets:
        m = m if mask is None else m[mask[m]]
        r.append(-np.corrcoef(score[m], y[m])[0, 1])
    return float(np.mean(r))


def align(score: np.ndarray, product: np.ndarray, seen: np.ndarray) -> np.ndarray:
    mob, box = product == "mobile", product == "maxbox"
    ref, mb = score[mob & seen].mean(), score[box & seen].mean()
    return np.where(box, ref + ALIGN["stretch"] * (score - mb) + ALIGN["shift"], score)


def main(argv: list[str]) -> None:
    t0 = time.time()
    full = load()
    bss = [c for c in full.columns if c not in DROP and not c.startswith(EXCLUDED)]
    q = pd.read_parquet(paths.FEATURES / "qoe_params.parquet")
    for c in q.columns:
        if q[c].dtype == object and c not in ("msisdn", "product", "home_site"):
            q[c] = pd.to_numeric(q[c], errors="coerce")
    sc = [c for c in q.columns if c not in ("msisdn", "product", "home_site") and q[c].dtype.kind in "fiub"
          and not c.startswith(EXCLUDE_PREFIX) and c not in AMOUNTS]
    sig = pd.read_parquet(paths.FEATURES / "qoe_signature.parquet")
    qq = q[["msisdn", "product", "dl_kb", "calls", "sessions"]].join(q[sc].add_prefix("sc_")).merge(sig, on="msisdn", how="left")
    sc = ["sc_" + c for c in sc]                    # prefixed: two site columns have the same name in the BSS table
    qq["seen"] = (qq["calls"].notna() | qq["sessions"].notna()).values

    comp = pd.read_parquet(paths.SLIM / "complaints_meta.parquet", columns=["msisdn", "creation_date"]).dropna()
    comp["ym"] = comp["creation_date"].dt.year * 100 + comp["creation_date"].dt.month
    comp["dom"] = comp["creation_date"].dt.day
    comp["day"] = comp["creation_date"].dt.date

    def contacts(ym: int) -> pd.DataFrame:
        """Customer-service contacts during the month in question (the month after the BSS row). Counts only: the typology of
        November contacts is not in the files, so the October ones are not read either, to keep the two months alike."""
        c = comp[comp["ym"] == ym]
        return c.groupby("msisdn").agg(cm_n=("dom", "size"), cm_days=("day", "nunique"), cm_early=("dom", lambda v: int((v <= 10).sum())),
                                       cm_late=("dom", lambda v: int((v > 20).sum())), cm_last_day=("dom", "max")).reset_index()

    def frame(as_of: int, risk: pd.DataFrame) -> pd.DataFrame:
        d = full[full["as_of"] == as_of].merge(qq, on="msisdn", how="inner").merge(risk, on="msisdn", how="left").reset_index(drop=True)
        d = d.merge(contacts(as_of + 1), on="msisdn", how="left")
        for c in ("cm_n", "cm_days", "cm_early", "cm_late"):
            d[c] = d[c].fillna(0)
        d["able"] = (d["at_risk"] == 1).values
        return d

    # rehearsal: September row, T1 score for October from the model that never saw October, October answer
    bt = pd.read_parquet(paths.MODELS / "churn" / "backtest_oct_panel.parquet")[["msisdn", "p_panel"]].rename(columns={"p_panel": "t1_risk"})
    R = frame(202609, bt)
    R = R[R["label_next"].notna()].reset_index(drop=True)
    y = R["label_next"].values.astype(int)
    # real task: October row, T1 score for November from the model trained up to October
    cs = pd.read_parquet(paths.mart("churn_scores"))[["msisdn", "churn_p"]].rename(columns={"churn_p": "t1_risk"})
    A = frame(202610, cs)
    feats = bss + ["t1_risk"] + sc + (["cm_n", "cm_days", "cm_early", "cm_late", "cm_last_day"] if "--no-contacts" not in argv else [])
    prod = R["product"].values
    use = (R["able"] & R["seen"]).values
    print(f"rehearsal: {len(R):,} customers, able to churn and seen in session data {use.sum():,}, of which churned in October {int(y[use].sum()):,} | "
          f"inputs: {len(bss)} BSS + T1 score + {len(sc)} session data  {time.time() - t0:,.0f}s", flush=True)

    # Each customer is scored, in the rehearsal AND one month later, only by models that never saw that customer. The same
    # customers are in both: a November churner is a "did not churn in October" example in the rehearsal, with the very
    # session records it is scored on, and a model that has seen it has learnt to call that line safe.
    pa = A["product"].values
    use_a = (A["able"] & A["seen"]).values
    pos_a = pd.Series(np.arange(len(A)), index=A["msisdn"].values)
    oof, pred, n_pred = np.zeros(len(R)), np.zeros(len(A)), np.zeros(len(A))
    rounds, top = {}, {}
    for p in ("mobile", "maxbox"):
        rows = np.where(use & (prod == p))[0]
        ar_all = np.where(use_a & (pa == p))[0]
        in_rehearsal = set(R["msisdn"].values[rows])
        ar_new = np.array([i for i in ar_all if A["msisdn"].values[i] not in in_rehearsal], dtype=int)     # not in the rehearsal set: any model will do
        its, gain = [], np.zeros(len(feats))
        for a_, b_ in KFold(5, shuffle=True, random_state=7).split(rows):
            held = pos_a.reindex(R["msisdn"].values[rows[b_]]).dropna().astype(int).values
            held = held[use_a[held]]
            for sd in (7, 11, 23):
                m = lgb.train({**PARAMS, "seed": sd, "metric": "binary_logloss"}, lgb.Dataset(R.iloc[rows[a_]][feats], y[rows[a_]]), 3000,
                              valid_sets=[lgb.Dataset(R.iloc[rows[b_]][feats], y[rows[b_]])], callbacks=[lgb.early_stopping(100, verbose=False)])
                oof[rows[b_]] += m.predict(R.iloc[rows[b_]][feats]) / 3
                for tgt in (held, ar_new):
                    if len(tgt):
                        pred[tgt] += m.predict(A.iloc[tgt][feats])
                        n_pred[tgt] += 1
                its.append(m.best_iteration)
                gain += m.feature_importance("gain")
        rounds[p] = int(np.mean(its))
        imp = pd.Series(gain, index=feats).sort_values(ascending=False)
        top[p] = [(f, round(float(g / imp.sum()), 3)) for f, g in imp.head(12).items()]
    pred = pred / np.maximum(n_pred, 1)
    # customers able to churn but not seen in session data keep the T1 score; customers not able to churn cannot churn
    t1 = R["t1_risk"].fillna(0).clip(0, 1).values
    joint = np.where(R["able"].values, np.where(use, oof, t1), 0.0)
    base = np.where(R["able"].values, t1, 0.0)
    sig_col = np.where(prod == "mobile", R[["sig_mobile_state", "sig_mobile_state_recent2"]].mean(axis=1), R["sig_maxbox_all"])
    seen = R["seen"].values
    sets = matched_sets(R[seen].reset_index(drop=True), y[seen])
    S = lambda v: v[seen]
    pr = prod[seen]
    res = {}
    for name, p_ in (("T1 churn score alone", base), ("one model on both sources", joint)):
        for expo in (1.0, 0.5, 1 / 3, 0.25):
            note = align(100 * (1 - S(p_) ** expo), pr, np.ones(seen.sum(), bool))
            res[f"{name}, 100 x (1 - p^{expo:.2f})"] = (link(note, S(y), sets), link(note, S(y), sets, pr == "mobile"), link(note, S(y), sets, pr == "maxbox"))
    for w in (0.5, 1.0, 2.0):
        mix_raw = (100 * (1 - S(base) ** 0.25) + w * np.where(S(R["able"].values), 100 * (1 - np.nan_to_num(S(sig_col), nan=0.5)), 100.0)) / (1 + w)
        note = align(mix_raw, pr, np.ones(seen.sum(), bool))
        res[f"weighted mix: churn score + signature x {w}"] = (link(note, S(y), sets), link(note, S(y), sets, pr == "mobile"), link(note, S(y), sets, pr == "maxbox"))
    # the two built independently, averaged: how much of each
    mix1 = (100 * (1 - S(base) ** 0.25) + np.where(S(R["able"].values), 100 * (1 - np.nan_to_num(S(sig_col), nan=0.5)), 100.0)) / 2
    for w in (0.25, 0.5, 0.75):
        note = align(w * 100 * (1 - S(joint) ** 0.25) + (1 - w) * mix1, pr, np.ones(seen.sum(), bool))
        res[f"average: {w:.2f} joint model + {1 - w:.2f} weighted mix"] = (link(note, S(y), sets), link(note, S(y), sets, pr == "mobile"), link(note, S(y), sets, pr == "maxbox"))
    for k, v in res.items():
        print(f"{k:52s} all {v[0]:.4f}  mobile {v[1]:.4f}  maxbox {v[2]:.4f}", flush=True)

    # one month later: `pred` was filled above, customer by customer, by the models that did not see that customer
    for p in ("mobile", "maxbox"):
        print(f"   {p} top inputs: {top[p][:10]}", flush=True)
    t1a = A["t1_risk"].fillna(0).clip(0, 1).values
    risk = np.where(A["able"].values, np.where(use_a, pred, t1a), 0.0)
    best = max((k for k in res if k.startswith("one model")), key=lambda k: res[k][0])
    expo = float(best.split("p^")[1].rstrip(")"))
    note = 100 * (1 - risk ** expo)
    note = align(note, pa, A["seen"].values)
    out = pd.DataFrame({"msisdn": A["msisdn"].values, "product": pa, "joint_risk": risk, "score": np.clip(note, 0, 100).round(2)})
    sample = pd.read_parquet(paths.SLIM / "task_qoe_sample_submission.parquet")[["msisdn"]]
    out = sample.merge(out, on="msisdn", how="left")
    out["score"] = out["score"].fillna(50.0)
    tag = "2nc" if "--no-contacts" in argv else "2"
    out.to_parquet(paths.FEATURES / f"qoe_joint{tag}.parquet", index=False)
    card = {"task": "T3, one model on both sources", "rehearsal": {k: {"all": v[0], "mobile": v[1], "maxbox": v[2]} for k, v in res.items()},
            "shape": best, "rounds": rounds, "top_inputs": top, "rehearsal_customers": int(use.sum()), "rehearsal_churners": int(y[use].sum()),
            "applied_to": int(use_a.sum()), "submission": write_submission("qoe", out[["msisdn", "score"]], f"t3_joint{tag}"), "seconds": round(time.time() - t0, 1)}
    write_card(f"qoe_joint{tag}", card)


if __name__ == "__main__":
    main(sys.argv[1:])
