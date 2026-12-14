"""M4. Typology of a contact (task T2): the CRM code, without text.

    python -m models.typology.train [--no-submit] [--fast] [--crowd] [--seeds N] [--same-month-bss]

`--same-month-bss` adds the customer's BSS row of the month of the contact. That row covers the whole month, so
for most contacts part of it is dated after the contact: by our reading this is outside the rule "only
information dated before the contact". It is measured (+0.016) and kept as a labelled variant, written to its
own files. The default run does not use it. `--next-month-bss` adds the following month too (clearly later than
the contact), and `--own-typed` the counts of the customer's own typed contacts (blank for test customers).
All three exist to measure, on the hub, what such inputs are worth; none is the default.
`--max` uses every source (BSS of the contact's month and the two after, what the customer does after the contact,
the chain in both directions, the October churn answer of the T1 file): the variant that maximises the score.

47,634 training contacts, mobile and Maxbox, about 110 codes. Metric: weighted F1 over codes.
Validation is grouped by customer, because a customer is in train or in test, never both.

Two stages, both using only what is dated before the contact:
  1. the contact from its own context (timing, the customer's earlier contacts, BSS months before,
     incidents and network days before on the home site);
  2. a forward filter over the same customer's EARLIER contacts. In train, a contact repeats the code of
     the customer's previous contact 52 % of the time (60 % within three days). The filter carries what
     stage 1 said about the earlier contacts forward through a transition table "previous code -> code"
     that depends on the time between the two contacts. A test customer has no labels, so it carries
     predictions, never labels, and it never looks at a later contact.

Codes seen fewer than MIN_COUNT times are grouped: they weigh little in the metric and cannot be learned.
Class scores are rescaled on out-of-fold predictions to maximise weighted F1.
"""
from __future__ import annotations

import sys
import time

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupKFold

from models.common.cards import write_card
from models.common.submission import write_submission
from models.features.contact_context import CONTACT_CATS
from pipeline.common import paths

MIN_COUNT = 40
RARE = "RARE"
DROP = {"contact_id", "msisdn", "ts", "mi", "home_site", "in_task", "es", "site_mentionne"}
import os

THREADS = int(os.environ.get("NV_THREADS", "8"))
# The first setting (31 leaves, 25 rows per leaf, learning rate 0.06) stopped improving after about 65 rounds:
# with one tree per class and per round it overfitted at once. Smaller trees and fewer columns per tree
# lower the out-of-fold log-loss from 1.943 to 1.922 (docs/findings.md).
PARAMS = dict(objective="multiclass", learning_rate=0.05, num_leaves=15, min_data_in_leaf=80,
              feature_fraction=0.3, bagging_fraction=0.8, bagging_freq=1, lambda_l2=20.0, max_bin=127,
              max_cat_to_onehot=8, cat_smooth=30, verbose=-1, num_threads=THREADS, seed=7)
GAP_EDGES = np.array([86400, 3 * 86400, 14 * 86400, 60 * 86400])   # time since the previous contact: <=1 d, 1-3 d, 3-14 d, 14-60 d, more
GAP_TRUST = np.array([1.0, 1.0, 0.8, 0.6, 0.4])                    # the longer ago, the less the previous contact says


def code_of(s: pd.Series) -> pd.Series:
    return s.str.split("-").str[0].str.strip()


def load_context(crowd: bool = False, same_month: bool = False, next_month: bool = False, own_typed: bool = False, max_mode: int = 0, crowd2: bool = False, net: bool = False, site_te: bool = False, cqoe: bool = False, seq: bool = False) -> pd.DataFrame:
    df = pd.read_parquet(paths.FEATURES / "contact_context.parquet")
    df["second_zero"] = (pd.to_datetime(df["ts"]).dt.second == 0).astype(int)
    if crowd:
        df = df.merge(pd.read_parquet(paths.FEATURES / "typology_crowd.parquet"), on="contact_id", how="left")
    if crowd2:
        c2 = pd.read_parquet(paths.FEATURES / "typology_crowd2.parquet")
        # The whole-year site window is left out. It excludes the customer's own contacts, so over a year at one site
        # the count of the customer's own code is visibly lower: a training contact can read its own answer from that
        # deficit, a test contact cannot (its customer has no labelled contact). Train-versus-test audit: 0.774 for
        # that window, 0.52 for the tight product windows and 0.51 for the 1 to 7 day site windows, which are kept.
        # Seen on the hub: validation 0.4222, public 0.4171.
        c2 = c2[[c for c in c2.columns if not c.startswith("c2_site_year")]]
        df = df.merge(c2, on="contact_id", how="left")
    if cqoe:
        q = pd.read_parquet(paths.FEATURES / "typology_customer_qoe.parquet")
        for c in q.columns:
            if q[c].dtype == object and c != "msisdn":
                q[c] = q[c].astype("category")
        df = df.merge(q, on="msisdn", how="left")
    if seq:
        q = pd.read_parquet(paths.FEATURES / "typology_sequence.parquet")
        clash = [c for c in q.columns if c in df.columns and c != "contact_id"]
        assert not clash, clash
        df = df.merge(q, on="contact_id", how="left")
    if site_te:
        df = df.merge(pd.read_parquet(paths.FEATURES / "typology_site_te.parquet"), on="contact_id", how="left")
    if net:
        nw = pd.read_parquet(paths.FEATURES / "typology_network.parquet")
        for c in nw.columns:
            if nw[c].dtype == object:
                nw[c] = nw[c].astype("category")
        df = df.merge(nw, on="contact_id", how="left")
    if same_month or next_month:
        import duckdb
        cols = ["cs_suspended", "cs_active", "flag_30", "flag_facturation", "churn_now", "total_recharge", "total_usage_data",
                "offer_changed", "contrat_change", "revenu_total", "total_bonus", "total_others", "total_option", "usage_voix", "at_risk"]
        c = df[["contact_id", "msisdn", "mi"]]
        F = f"'{paths.FEATURES}/features_customer_month.parquet'"
        sel = [f"a.{x} AS same_{x}" for x in cols] + ([f"b.{x} AS next_{x}" for x in cols] if next_month else [])
        extra = duckdb.sql("SELECT c.contact_id, " + ", ".join(sel) + f" FROM c LEFT JOIN {F} a ON a.msisdn = c.msisdn AND a.mi = c.mi"
                           + (f" LEFT JOIN {F} b ON b.msisdn = c.msisdn AND b.mi = c.mi + 1" if next_month else "")).df()
        df = df.merge(extra, on="contact_id", how="left")
    if own_typed:
        # counts of the customer's own typed contacts in the months before the contact. Dated before the contact,
        # so within the rule, but blank for every test customer: kept only to show on the hub that it does not transfer.
        import duckdb
        from models.features.contact_context import BSS_EXCLUDE_PREFIX
        F = f"'{paths.FEATURES}/features_customer_month.parquet'"
        tcols = [r[0] for r in duckdb.sql(f"DESCRIBE SELECT * FROM {F}").fetchall() if r[0].startswith(BSS_EXCLUDE_PREFIX)]
        c = df[["contact_id", "msisdn", "mi", "bss_gap_months"]]
        typed = duckdb.sql("SELECT c.contact_id, " + ", ".join(f"a.{x}" for x in tcols)
                           + f" FROM c LEFT JOIN {F} a ON a.msisdn = c.msisdn AND a.mi = c.mi - c.bss_gap_months").df()
        df = df.merge(typed, on="contact_id", how="left")
    if max_mode:
        # Every remaining source, used after the organisers' message of 14 December ("everything is allowed").
        import duckdb
        cols = ["cs_suspended", "cs_active", "flag_30", "flag_facturation", "churn_now", "total_recharge", "total_usage_data", "offer_changed",
                "contrat_change", "revenu_total", "total_bonus", "total_others", "total_option", "usage_voix", "at_risk", "total_in",
                "outgoing_contacts", "incoming_messages", "total_rev_vas", "total_sos", "total_forfait", "n_contacts", "life_time"]
        c = df[["contact_id", "msisdn", "mi", "es"]]
        F = f"'{paths.FEATURES}/features_customer_month.parquet'"
        sel, joins = [], []
        for k, tag in ((0, "m0"), (1, "m1"), (2, "m2")):
            sel += [f"b{k}.{x} AS {tag}_{x}" for x in cols] + [f"(b{k}.msisdn IS NOT NULL)::INT AS {tag}_in_bss"]
            joins.append(f"LEFT JOIN {F} b{k} ON b{k}.msisdn = c.msisdn AND b{k}.mi = c.mi + {k}")
        fut = duckdb.sql("SELECT c.contact_id, " + ", ".join(sel) + ", l.last_mi - c.mi AS months_to_last_bss_row, c.mi - l.first_mi AS months_from_first_bss_row"
                         + " FROM c " + " ".join(joins) + f" LEFT JOIN (SELECT msisdn, max(mi) AS last_mi, min(mi) AS first_mi FROM {F} GROUP BY 1) l ON l.msisdn = c.msisdn").df()
        for tag in ("m0", "m1", "m2"):
            fut[f"{tag}_deactivated"] = ((fut[f"{tag}_cs_active"] == 0) & (fut[f"{tag}_cs_suspended"] == 0)).astype(float).where(fut[f"{tag}_in_bss"] == 1)
        df = df.merge(fut, on="contact_id", how="left")
        # what the same customer does after the contact (every contact of the complaint files, typed or not)
        w = "PARTITION BY msisdn ORDER BY es"
        a = df[["contact_id", "msisdn", "es", "in_task"]]
        after = duckdb.sql(f"""
          SELECT contact_id,
            min(es) OVER ({w} ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) - es AS secs_to_next,
            count(*) OVER ({w} RANGE BETWEEN 1 FOLLOWING AND 86400 FOLLOWING) AS after_1d,
            count(*) OVER ({w} RANGE BETWEEN 1 FOLLOWING AND 604800 FOLLOWING) AS after_7d,
            count(*) OVER ({w} RANGE BETWEEN 1 FOLLOWING AND 2592000 FOLLOWING) AS after_30d,
            count(*) OVER ({w} ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS after_all,
            sum(in_task) OVER ({w} ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS after_in_task,
            sum(in_task) OVER ({w} RANGE BETWEEN 1 FOLLOWING AND 604800 FOLLOWING) AS after_in_task_7d,
            count(*) OVER (PARTITION BY msisdn) AS contacts_total, sum(in_task) OVER (PARTITION BY msisdn) AS contacts_in_task_total,
            count(*) OVER (PARTITION BY msisdn, (es // 86400)) AS contacts_same_day
          FROM a""").df()
        df = df.merge(after, on="contact_id", how="left")
        if max_mode == 2:
            # second round: the contract's path around the contact as one value, and month-to-month changes
            fl = lambda c: df[c].astype("float64").fillna(-1).values
            st = lambda tag: np.where(fl(f"{tag}_in_bss") != 1, 9, np.where(fl(f"{tag}_cs_active") == 1, 0, np.where(fl(f"{tag}_cs_suspended") == 1, 1, 2)))
            prev = np.where(fl("cs_active") < 0, 9, np.where(fl("cs_active") == 1, 0, np.where(fl("cs_suspended") == 1, 1, 2)))
            df["status_path"] = pd.Categorical((prev * 1000 + st("m0") * 100 + st("m1") * 10 + st("m2")).astype(str))
            df["status_changes_after"] = (st("m0") != prev).astype(int) + (st("m1") != st("m0")).astype(int) + (st("m2") != st("m1")).astype(int)
            for c in ("total_recharge", "total_usage_data", "usage_voix", "revenu_total", "total_bonus", "total_option", "total_in"):
                a, b0, b1 = df[c].astype("float64"), df[f"m0_{c}"].astype("float64"), df[f"m1_{c}"].astype("float64")
                df[f"d0_{c}"] = b0 - a
                df[f"d1_{c}"] = b1 - b0
                df[f"r1_{c}"] = b1 / b0.replace(0, np.nan)
            df["offer_changes_after"] = df[["m0_offer_changed", "m1_offer_changed", "m2_offer_changed"]].astype("float64").sum(axis=1)
            df["churn_after"] = df[["m0_churn_now", "m1_churn_now", "m2_churn_now"]].astype("float64").sum(axis=1)
        t1 = pd.read_parquet(paths.SLIM / "task_churn_train.parquet")[["msisdn", "churn_oct"]].rename(columns={"churn_oct": "t1_churn_oct"})
        df = df.merge(t1, on="msisdn", how="left")
        t3 = set(pd.read_parquet(paths.SLIM / "task_qoe_customers.parquet")["msisdn"])
        df["active_in_november_list"] = df["msisdn"].isin(t3).astype(int)
    for c in CONTACT_CATS:
        df[c] = df[c].astype("category")
    return df


def wf1(y: np.ndarray, pred: np.ndarray) -> float:
    return float(f1_score(y, pred, average="weighted", zero_division=0))


def tune_scaling(proba: np.ndarray, y: np.ndarray, never: int | None, passes: int = 2) -> tuple[np.ndarray, float]:
    """One multiplier per class, by coordinate search on out-of-fold weighted F1."""
    w = np.ones(proba.shape[1])
    if never is not None:
        w[never] = 0.0          # the grouped rare class is never an answer
    best = wf1(y, (proba * w).argmax(1))
    grid = [0.5, 0.7, 0.85, 1.0, 1.2, 1.5, 2.0, 3.0]
    order = np.argsort(-np.bincount(y, minlength=proba.shape[1]))
    for _ in range(passes):
        for k in order:
            if k == never:
                continue
            keep = w[k]
            for g in grid:
                w[k] = g
                s = wf1(y, (proba * w).argmax(1))
                if s > best + 1e-5:
                    best, keep = s, g
            w[k] = keep
    return w, best


def chain_order(frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Rows in customer-then-time order, whether each is the customer's first contact, and its gap bucket."""
    order = np.lexsort((frame["es"].values, frame["msisdn"].values))
    ms, es = frame["msisdn"].values[order], frame["es"].values[order]
    first = np.r_[True, ms[1:] != ms[:-1]]
    bucket = np.searchsorted(GAP_EDGES, np.r_[0, es[1:] - es[:-1]], side="left")
    return order, first, bucket


def transition_tables(frame: pd.DataFrame, y: np.ndarray, rows: np.ndarray, K: int, lam: float) -> tuple[np.ndarray, np.ndarray]:
    """P(code | previous code, gap bucket) from the labelled contacts in `rows`, pulled towards the overall mix."""
    order, first, bucket = chain_order(frame)
    use = np.zeros(len(frame), dtype=bool)
    use[rows] = True
    pi = np.bincount(y[rows], minlength=K) + 1.0
    pi /= pi.sum()
    C = np.zeros((len(GAP_TRUST), K, K))
    cur, prev = order[1:], order[:-1]
    ok = ~first[1:] & use[cur] & use[prev]
    np.add.at(C, (bucket[1:][ok], y[prev[ok]], y[cur[ok]]), 1)
    T = np.zeros_like(C)
    for g in range(len(GAP_TRUST)):
        that = (C[g] + 5 * pi[None, :]) / (C[g].sum(1, keepdims=True) + 5)
        w = lam * GAP_TRUST[g]
        T[g] = w * that + (1 - w) * pi[None, :]
    return T, pi


def forward_filter(frame: pd.DataFrame, proba: np.ndarray, T: np.ndarray, pi: np.ndarray, tau: float) -> np.ndarray:
    """a_1 = p_1 ; a_t(k) ~ (p_t(k) / pi(k))^tau x sum_j a_{t-1}(j) T_gap(j -> k). Uses earlier contacts only."""
    order, first, bucket = chain_order(frame)
    out = np.zeros_like(proba)
    prev = None
    for i, r in enumerate(order):
        if first[i]:
            a = proba[r].copy()
        else:
            a = (proba[r] / pi) ** tau * (prev @ T[bucket[i]])
        a /= a.sum()
        out[r] = prev = a
    return out


def two_way_filter(frame: pd.DataFrame, proba: np.ndarray, T: np.ndarray, pi: np.ndarray, tau: float) -> np.ndarray:
    """Forward and backward over the customer's contacts: each contact is read with the ones before AND after it.

    Uses later contacts, so it is only for the `--max` variant. Still predictions only, never a label of the customer.
    """
    order, first, bucket = chain_order(frame)
    n, K = proba.shape
    e = (proba[order] / pi) ** tau
    alpha = np.zeros((n, K))
    for i in range(n):
        a = proba[order[i]].copy() if first[i] else e[i] * (alpha[i - 1] @ T[bucket[i]])
        alpha[i] = a / a.sum()
    beta = np.ones((n, K))
    for i in range(n - 2, -1, -1):
        if not first[i + 1]:                      # contact i + 1 belongs to the same customer
            b = T[bucket[i + 1]] @ (e[i + 1] * beta[i + 1])
            beta[i] = b / b.sum()
    post = alpha * beta
    post /= post.sum(1, keepdims=True)
    out = np.zeros_like(proba)
    out[order] = post
    return out


def main(argv: list[str]) -> None:
    t0 = time.time()
    fast = "--fast" in argv
    seeds = (7, 11, 23, 31, 47)[: int(argv[argv.index("--seeds") + 1]) if "--seeds" in argv else 1]
    variant = ("_max2" if "--max2" in argv else "_max" if "--max" in argv else "_same_next_month" if "--next-month-bss" in argv else "_same_month" if "--same-month-bss" in argv
               else "_own_typed" if "--own-typed" in argv else "")
    if "--crowd2" in argv:
        variant += "_c2b"
    if "--net" in argv:
        variant += "_net"
    if "--site-te" in argv:
        variant += "_ste"
    if "--cqoe" in argv:
        variant += "_cq"
    if "--seq" in argv:
        variant += "_sq"
    if "--extra-trees" in argv:
        # second model type for a blend: same inputs, extremely randomised splits (same log-loss, different errors)
        variant += "_xt"
        PARAMS.update(extra_trees=True, path_smooth=20.0)
    ctx = load_context(crowd="--crowd" in argv, same_month="--same-month-bss" in argv, next_month="--next-month-bss" in argv,
                       own_typed="--own-typed" in argv, max_mode=2 if "--max2" in argv else int("--max" in argv), crowd2="--crowd2" in argv, net="--net" in argv, site_te="--site-te" in argv, cqoe="--cqoe" in argv, seq="--seq" in argv)
    train = pd.read_parquet(paths.SLIM / "task_typology_train.parquet")
    test = pd.read_parquet(paths.SLIM / "task_typology_test.parquet")
    train["code"] = code_of(train["typologie"])
    counts = train["code"].value_counts()
    classes = [c for c in counts.index if counts[c] >= MIN_COUNT] + [RARE]
    idx = {c: i for i, c in enumerate(classes)}
    rare = idx[RARE]
    full_label = train.groupby("code")["typologie"].agg(lambda s: s.mode().iat[0]).to_dict()
    base_feats = [c for c in ctx.columns if c not in DROP]
    tr = train[["contact_id", "code"]].merge(ctx, on="contact_id", how="left").reset_index(drop=True)
    te = test[["contact_id"]].merge(ctx, on="contact_id", how="left").reset_index(drop=True)
    y = tr["code"].map(idx).fillna(rare).astype(int).values
    K = len(classes)
    print(f"train={len(tr):,} test={len(te):,} classes={K} (rare share {np.mean(y == rare):.3f}) features={len(base_feats)}", flush=True)
    folds = list(GroupKFold(n_splits=5).split(tr, y, tr["msisdn"]))
    p1 = {**PARAMS, "num_class": K}

    oof1 = np.zeros((len(tr), K))
    rounds1 = []
    for i, (a, b) in enumerate(folds):
        for sd in seeds:
            m = lgb.train({**p1, "seed": sd}, lgb.Dataset(tr.iloc[a][base_feats], y[a]), 1500,
                          valid_sets=[lgb.Dataset(tr.iloc[b][base_feats], y[b])], callbacks=[lgb.early_stopping(40, verbose=False)])
            oof1[b] += m.predict(tr.iloc[b][base_feats]) / len(seeds)
            rounds1.append(m.best_iteration)
        print(f"  stage 1 fold {i}: rounds={m.best_iteration} wF1={wf1(y[b], oof1[b].argmax(1)):.4f}  {time.time() - t0:,.0f}s", flush=True)
    w1, f1_1 = tune_scaling(oof1, y, rare, passes=1 if fast else 2)
    print(f"stage 1 (context)         OOF weighted F1 raw={wf1(y, oof1.argmax(1)):.4f} tuned={f1_1:.4f}", flush=True)
    n1 = int(np.mean(rounds1) * 1.1) + 1
    models1 = [lgb.train({**p1, "seed": sd}, lgb.Dataset(tr[base_feats], y), n1) for sd in seeds]
    model1 = models1[0]
    p1_te = np.mean([m.predict(te[base_feats]) for m in models1], axis=0)

    # stage 2: forward filter over the customer's earlier contacts. Transition tables come from the training
    # folds only, so an out-of-fold customer is treated exactly like a test customer.
    best = None
    for lam, tau in ((0.3, 1.0), (0.5, 0.7), (0.5, 1.0), (0.7, 1.0)):
        o = np.zeros((len(tr), K))
        for a, b in folds:
            T, pi = transition_tables(tr, y, a, K, lam)
            fb = tr.iloc[b].reset_index(drop=True)
            o[b] = (two_way_filter if variant.startswith("_max") else forward_filter)(fb, oof1[b], T, pi, tau)
        _, s2 = tune_scaling(o, y, rare, passes=1)
        print(f"  filter lam={lam} tau={tau}: raw={wf1(y, o.argmax(1)):.4f} tuned={s2:.4f}", flush=True)
        if best is None or s2 > best[0]:
            best = (s2, lam, tau, o)
    _, lam, tau, oof2 = best
    w2, f1_2 = tune_scaling(oof2, y, rare, passes=1 if fast else 2)
    print(f"stage 2 (+ earlier calls) OOF weighted F1 raw={wf1(y, oof2.argmax(1)):.4f} tuned={f1_2:.4f}  {time.time() - t0:,.0f}s", flush=True)

    def nested_f1(o: np.ndarray) -> float:
        """Rescaling tuned on four folds, applied to the fifth: what survives on customers it was not tuned on."""
        pred = np.zeros(len(tr), dtype=int)
        for a, b in folds:
            wa, _ = tune_scaling(o[a], y[a], rare, passes=1)
            pred[b] = (o[b] * wa).argmax(1)
        return wf1(y, pred)

    n1_f1, n2_f1 = nested_f1(oof1), nested_f1(oof2)
    print(f"rescaling tuned on other folds: stage 1 = {n1_f1:.4f}, stage 2 = {n2_f1:.4f}", flush=True)
    use2 = n2_f1 > n1_f1 + 0.001
    if use2:
        T, pi = transition_tables(tr, y, np.arange(len(tr)), K, lam)
        p_te, oof, w, f1_nested = (two_way_filter if variant.startswith("_max") else forward_filter)(te, p1_te, T, pi, tau), oof2, w2, n2_f1
    else:
        p_te, oof, w, f1_nested = p1_te, oof1, w1, n1_f1
    pred = (oof * w).argmax(1)
    prod = tr["product"].astype(str).values
    by_product = {p: wf1(y[prod == p], pred[prod == p]) for p in ("mobile", "maxbox")}
    per_class = f1_score(y, pred, average=None, labels=list(range(K)), zero_division=0)
    top_code = int(np.bincount(y).argmax())
    print(f"chosen: {'stage 2' if use2 else 'stage 1'}  by product {by_product}  always {classes[top_code]}: {wf1(y, np.full_like(y, top_code)):.4f}")

    (paths.MODELS / "typology").mkdir(parents=True, exist_ok=True)
    joblib.dump({"stage1": models1, "filter": {"lam": lam, "tau": tau, "used": bool(use2)}, "features": base_feats,
                 "classes": classes, "class_weights": w.tolist()}, paths.MODELS / "typology" / f"typology{variant}.joblib")
    te_code = [classes[i] for i in (p_te * w).argmax(1)]
    sub = pd.DataFrame({"contact_id": te["contact_id"].values, "typologie": [full_label[c] for c in te_code]})
    imp = pd.Series(model1.feature_importance("gain"), index=base_feats).sort_values(ascending=False)
    card = {
        "task": "T2 typology", "classes": K - 1, "grouped_rare_codes_share": float(np.mean(y == rare)),
        "validation": "5 folds grouped by customer", "train_rows": int(len(tr)),
        "oof_weighted_f1_stage1": f1_1, "oof_weighted_f1_stage2": f1_2, "chosen": "stage 2" if use2 else "stage 1",
        "oof_weighted_f1_rescaling_tuned_on_other_folds": f1_nested, "seeds": len(seeds),
        "always_most_frequent_code": wf1(y, np.full_like(y, top_code)), "weighted_f1_by_product": by_product,
        "per_class_f1": {classes[k]: round(float(per_class[k]), 4) for k in np.argsort(-np.bincount(y, minlength=K))[:25]},
        "n_features_stage1": len(base_feats),
        "filter": {"lam": lam, "tau": tau, "gap_edges_seconds": GAP_EDGES.tolist(), "gap_trust": GAP_TRUST.tolist()},
        "note": "stage 2 carries stage-1 predictions of the same customer's earlier contacts forward; no label and no later contact is used",
        "top_features_stage1_by_gain": [{"feature": f, "gain_share": round(float(g / imp.sum()), 4)} for f, g in imp.head(25).items()],
        "predicted_test_distribution": pd.Series(te_code).value_counts().head(20).to_dict(),
        "seconds": round(time.time() - t0, 1),
    }
    if "--no-submit" not in argv:
        card["submission"] = write_submission("typology", sub, f"t2_typology{variant}")
    card["variant"] = variant or "default (only information dated before the contact)"
    write_card(f"typology{variant}", card)
    pd.concat([
        pd.DataFrame(oof1, columns=classes).assign(contact_id=tr["contact_id"].values, source="out_of_fold"),
        pd.DataFrame(p1_te, columns=classes).assign(contact_id=te["contact_id"].values, source="model"),
    ]).to_parquet(paths.FEATURES / f"typology_stage1_proba{variant}.parquet", index=False)
    # probabilities per contact, out-of-fold for training contacts: the app shows "likely reason for the next contact"
    pd.concat([
        pd.DataFrame(oof, columns=classes).assign(contact_id=tr["contact_id"].values, source="out_of_fold"),
        pd.DataFrame(p_te, columns=classes).assign(contact_id=te["contact_id"].values, source="model"),
    ]).to_parquet(paths.FEATURES / f"typology_proba{variant}.parquet", index=False)


if __name__ == "__main__":
    main(sys.argv[1:])
