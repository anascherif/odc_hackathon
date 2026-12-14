"""T3: what an inactive line looks like in session data, learnt from lines whose state is known.

    python -m models.qoe_formula.signature

November churn is not in our data, so no session data weight can be fitted to it. But the state the churn flag describes
is known for October: a mobile line with the activity flag off in October (a box not billed in October) is, for about
95 % of them, still in that state in November. Their session records in the window show what "inactive" looks like;
the lines active in October show what "in use" looks like.

For each product a small boosted model separates the two groups from session parameters only, trained on pairs matched
the way the organisers match their hidden set (same offer, tenure band, data volume band, call band), so it learns the
pattern at equal traffic, not the amount of traffic. Every customer is scored by models that never saw it (5 folds).

Checks printed, none of them uses the hub:
  - how well the score separates the two groups on matched pairs it was not trained on;
  - the same on RECENT cases only (lines that became inactive in October itself), the closest thing to a November churner;
  - among customers able to churn, whether a high score goes with a high churn risk from the T1 model (two independent sources).

Output: features/qoe_signature.parquet with `sig_inactive`, the probability (on matched pairs) of being in the inactive state.
"""
from __future__ import annotations

import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import KFold

from models.common.cards import write_card
from pipeline.common import paths

# not session data, or built from the BSS flag itself, or plain amounts of traffic (the hidden pairs have the same amount)
EXCLUDE_PREFIX = ("bss_", "churn_model", "mob_risk", "mob_silent_until", "box_risk", "c_nov")
AMOUNTS = {"sessions", "dl_kb", "calls", "calls_mo", "calls_connected", "connected_hours", "thr_n", "rtt_n", "rel_n", "page_n", "video_n",
           "cells", "data_hours", "sessions_nov", "sessions_nov_real", "sessions_dec_real", "calls_mo_nov", "calls_mo_ok_nov",
           "answered_nov", "answered_dec", "cdr_nov", "answered_mo_nov", "answered_mt_nov", "life_time"}
# parameters that describe the place or the device rather than the state of the line: left out of the "state" set
PLACE_DEVICE = ("site_", "share_5g", "share_4g", "share_2g3g", "call_2g_share", "call_rat_change_share", "cells_per_day",
                "thr_", "web_thr", "video_thr", "rtt_", "retr_", "loss_mean", "jitter_med", "page_", "stall_share", "buffer_med", "lowdef_mean")
PARAMS = dict(objective="binary", learning_rate=0.04, num_leaves=7, min_data_in_leaf=40, feature_fraction=0.5,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0, verbose=-1, num_threads=3)
ROUNDS, RESAMPLES = 250, 6


def frame() -> pd.DataFrame:
    p = pd.read_parquet(paths.FEATURES / "qoe_params.parquet")
    for c in p.columns:
        if p[c].dtype == object and c not in ("msisdn", "product", "home_site"):
            p[c] = pd.to_numeric(p[c], errors="coerce")
    f = pd.read_parquet(paths.FEATURES / "features_customer_month.parquet", columns=["msisdn", "as_of", "offer_name", "life_time"])
    p = p.merge(f[f["as_of"] == 202610][["msisdn", "offer_name", "life_time"]], on="msisdn", how="left")
    cs = paths.mart("churn_scores")
    if cs.exists():
        p = p.merge(pd.read_parquet(cs)[["msisdn", "churn_p"]], on="msisdn", how="left")
    return p


def strata(d: pd.DataFrame, mobile: bool) -> pd.Series:
    band = lambda v, k: pd.qcut(v.fillna(-1).rank(method="first"), k, labels=False).astype(str)
    s = d["offer_name"].astype(str) + "_" + band(d["life_time"], 5) + "_" + band(d["dl_kb"], 5)
    return s + "_" + band(d["calls"], 4) if mobile else s


def matched(idx_pos: dict, idx_neg: dict, rng) -> np.ndarray:
    pick = []
    for s, pos in idx_pos.items():
        neg = idx_neg.get(s)
        if neg is None:
            continue
        k = min(len(pos), len(neg))
        pick += list(rng.choice(pos, k, replace=False)) + list(rng.choice(neg, k, replace=False))
    return np.array(pick)


def by_stratum(d: pd.DataFrame, rows: np.ndarray, y: np.ndarray, value: int) -> dict:
    sel = rows[y[rows] == value]
    return {s: g.values for s, g in pd.Series(sel).groupby(d["stratum"].values[sel])}


def one_product(p: pd.DataFrame, product: str, feats: list[str], label_col: str, recent_col: str, name: str,
                train_on: str = "all", lag2_col: str | None = None) -> tuple[pd.DataFrame, dict]:
    mobile = product == "mobile"
    seen = p["calls"].notna() | p["sessions"].notna() if mobile else p["sessions"].notna()
    d = p[(p["product"] == product) & seen & p[label_col].notna()].reset_index(drop=True)
    d["stratum"] = strata(d, mobile)
    y = (d[label_col] != 1).astype(int).values                 # 1 = inactive line / box not billed, in October
    recent = (d[recent_col] == 1).values                       # became so in October itself
    # which inactive lines the model learns from: all of them, or only those inactive for at most two months
    # (still in use two months before), which are the closest to a line that has just become inactive
    use = np.ones(len(d), dtype=bool)
    if train_on == "recent2" and lag2_col:
        use = (y == 0) | (d[lag2_col] == 1).values
    X = d[feats]
    oof = np.zeros(len(d))
    gain = np.zeros(len(feats))
    for k, (a, b) in enumerate(KFold(5, shuffle=True, random_state=7).split(d)):
        pos, neg = by_stratum(d, a[use[a]], y, 1), by_stratum(d, a, y, 0)
        rng = np.random.default_rng(100 + k)
        for _ in range(RESAMPLES):
            m_rows = matched(pos, neg, rng)
            m = lgb.train(PARAMS, lgb.Dataset(X.iloc[m_rows], y[m_rows]), ROUNDS)
            oof[b] += m.predict(X.iloc[b]) / RESAMPLES
            gain += m.feature_importance("gain")
    # checks on matched pairs the models did not train on (each row is scored out of fold)
    all_rows = np.arange(len(d))
    pos, neg = by_stratum(d, all_rows, y, 1), by_stratum(d, all_rows, y, 0)
    pos_recent = by_stratum(d, all_rows[recent | (y == 0)], y, 1)
    r_all, r_recent, n_pairs, n_recent = [], [], 0, 0
    for s in range(20):
        rng = np.random.default_rng(900 + s)
        m_rows = matched(pos, neg, rng)
        r_all.append(np.corrcoef(oof[m_rows], y[m_rows])[0, 1])
        n_pairs = len(m_rows) // 2
        m2 = matched(pos_recent, neg, rng)
        if len(m2) >= 40:
            r_recent.append(np.corrcoef(oof[m2], y[m2])[0, 1])
            n_recent = len(m2) // 2
    risk = y == 0
    link = spearmanr(oof[risk], d.loc[risk, "churn_p"]).correlation if "churn_p" in d else float("nan")
    top = d.loc[risk].assign(s=oof[risk])
    dec = top.groupby(pd.qcut(top["s"].rank(method="first"), 10, labels=False))["churn_p"].mean().round(4).tolist() if "churn_p" in d else []
    imp = pd.Series(gain, index=feats).sort_values(ascending=False)
    info = {"customers": int(len(d)), "inactive_in_october": int(y.sum()), "of_which_recent": int((recent & (y == 1)).sum()),
            "matched_pairs": n_pairs, "linear_link_on_matched_pairs": float(np.mean(r_all)),
            "recent_pairs": n_recent, "linear_link_recent_only": float(np.mean(r_recent)) if r_recent else None,
            "auc_all_rows": float(roc_auc_score(y, oof)),
            "among_able_to_churn_rank_link_with_T1_risk": float(link), "T1_risk_by_signature_decile": dec,
            "top_parameters": [(f, round(float(g / imp.sum()), 3)) for f, g in imp.head(14).items()]}
    print(f"[{name}] customers={info['customers']:,} inactive={info['inactive_in_october']:,} (recent {info['of_which_recent']:,}) "
          f"| matched pairs {n_pairs:,}: link {info['linear_link_on_matched_pairs']:.3f} | recent only ({n_recent} pairs): "
          f"{info['linear_link_recent_only'] if info['linear_link_recent_only'] is None else round(info['linear_link_recent_only'], 3)} "
          f"| among able to churn, rank link with T1 risk {link:.3f}", flush=True)
    print(f"   T1 risk by signature decile (low -> high): {dec}")
    print(f"   top parameters: {info['top_parameters'][:10]}", flush=True)
    return pd.DataFrame({"msisdn": d["msisdn"].values, name: oof}), info


def main() -> None:
    t0 = time.time()
    p = frame()
    num = [c for c in p.columns if c not in ("msisdn", "product", "home_site", "offer_name", "churn_p") and p[c].dtype.kind in "fiub"
           and not c.startswith(EXCLUDE_PREFIX) and c not in AMOUNTS]
    state = [c for c in num if not c.startswith(PLACE_DEVICE)]
    print(f"session parameters: {len(num)} in all, {len(state)} describing the state of the line", flush=True)
    card, out = {}, p[["msisdn"]].copy()
    runs = (("mobile", "bss_flag_30", "bss_churn_now", "bss_flag_30_lag2", (("state", state, "all"), ("state_recent2", state, "recent2"), ("all", num, "all"))),
            ("maxbox", "bss_flag_facturation", "bss_churn_now", "bss_flag_fact_lag2", (("state", state, "all"), ("all", num, "all"), ("all_recent2", num, "recent2"))))
    for product, label_col, recent_col, lag2_col, variants in runs:
        for tag, feats, train_on in variants:
            res, info = one_product(p, product, feats, label_col, recent_col, f"sig_{product}_{tag}", train_on, lag2_col)
            card[f"{product}_{tag}"] = info
            out = out.merge(res, on="msisdn", how="left")
    out.to_parquet(paths.FEATURES / "qoe_signature.parquet", index=False)
    card["seconds"] = round(time.time() - t0, 1)
    write_card("qoe_signature", card)


if __name__ == "__main__":
    main()
