"""T3, step 2. QoE score per customer from the formula in config/qoe_formula.yaml.

    python -m models.qoe_formula.score [--no-submit] [--config other.yaml] [--name file_name] [--like-for-like]

    note(parameter) = 100 at the good value or better, 0 at the bad value or worse, straight line between
    QoE             = sum(weight x note) / sum(weight) over the parameters measured for the customer

Nothing is fitted here: thresholds and weights are read from the configuration file and applied.
The output keeps every note next to the score, so the app can show what drives one customer's score.
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd
import yaml

from models.common.cards import write_card
from models.common.submission import write_submission
from pipeline.common import paths


def note(x: pd.Series, good: float, bad: float) -> pd.Series:
    """100 at `good`, 0 at `bad`, linear between. Works for both directions (good < bad or good > bad)."""
    return (100.0 * (x - bad) / (good - bad)).clip(0, 100)


def shrunk_share(share: pd.Series, attempts: pd.Series, product: pd.Series, m: float) -> pd.Series:
    """(failures + m x product average) / (attempts + m): a share seen on few attempts is pulled to the average."""
    n = attempts.fillna(0)
    p0 = (share * n).groupby(product).transform("sum") / n.where(share.notna(), 0).groupby(product).transform("sum")
    return ((share * n + m * p0) / (n + m)).where(share.notna())


def score(params: pd.DataFrame, cfg: dict, like_for_like: bool = False) -> pd.DataFrame:
    out = params[["msisdn", "product"]].copy()
    num = pd.Series(0.0, index=params.index)
    den = pd.Series(0.0, index=params.index)
    for name, p in cfg["parameters"].items():
        x = pd.to_numeric(params[p["column"]], errors="coerce").astype("float64")
        ev = (params[p["evidence"]].fillna(0) >= cfg["min_evidence"][p["evidence"]]) if p.get("evidence") else x.notna()
        if p.get("products"):                       # a parameter may apply to one product only
            ev = ev & params["product"].isin(p["products"])
        if "attempts" in p:
            x = shrunk_share(x, params[p["attempts"]], params["product"], cfg["shrink_attempts"])
        if p.get("position"):
            # note = the customer's position among the measured customers of the same product, 0 to 100
            r = 100.0 * x.where(ev).groupby(params["product"]).rank(pct=True)
            n = r if p.get("higher_is_better", False) else 100.0 - r
        elif "good_q" in p:
            # thresholds read on the product's own customers: good = the value at quantile good_q, bad = at bad_q
            g = x.where(ev).groupby(params["product"]).transform(lambda v: v.quantile(p["good_q"]))
            b = x.where(ev).groupby(params["product"]).transform(lambda v: v.quantile(p["bad_q"]))
            n = (100.0 * (x - b) / (g - b).where(g != b)).clip(0, 100).where(ev)
        else:
            # good / bad may be one value, or one value per product
            g = params["product"].map(p["good"]) if isinstance(p["good"], dict) else p["good"]
            b = params["product"].map(p["bad"]) if isinstance(p["bad"], dict) else p["bad"]
            n = note(x, g, b).where(ev)
        out[f"note_{name}"] = n
        measured = n.notna()
        num += (n.fillna(0) * p["weight"]).where(measured, 0)
        den += measured * p["weight"]
    out["weight_measured"] = den
    out["score_absolute"] = (num / den.replace(0, np.nan)).clip(0, 100)
    out["score"] = out["score_absolute"]
    if cfg.get("centre_within_evidence_group"):
        # read each customer against the customers measured the same way (same product, calls only / data only / both):
        # the group's average is moved to the overall average, the spread inside the group is kept
        has = lambda ev: sum(out[f"note_{k}"].notna() for k, p in cfg["parameters"].items() if p.get("evidence") == ev) > 0
        grp = out["product"] + "_" + has("calls").astype(int).astype(str) + has("sessions").astype(int).astype(str)
        measured = out["score_absolute"].notna()
        out["evidence_group"] = grp
        out["score"] = out["score_absolute"] - out["score_absolute"].groupby(grp).transform("mean") + out.loc[measured, "score_absolute"].mean()
    if like_for_like:
        L = cfg["like_for_like"]
        band_d = params.groupby("product")["dl_kb"].transform(lambda v: pd.qcut(v.rank(method="first"), L["data_volume_bands"], labels=False)).fillna(-1)
        band_c = params.groupby("product")["calls"].transform(lambda v: pd.qcut(v.rank(method="first"), L["call_bands"], labels=False) if v.notna().sum() > L["call_bands"] else np.nan).fillna(-1)
        out["usage_band"] = band_d.astype(int).astype(str) + "_" + band_c.astype(int).astype(str)
        out["score"] = 100 * out.groupby(["product", "usage_band"])["score_absolute"].rank(pct=True)
    if cfg.get("product_stretch"):
        # the spread around 50 may differ by product: wider where the parameters separate customers better
        k = out["product"].map(cfg["product_stretch"]).fillna(1.0)
        out["score"] = 50 + k * (out["score"] - 50)
    if cfg.get("gate"):
        # A customer who could not churn (line not active / box not billed in October) is not read on the other terms:
        # it takes a fixed high place, the given quantile of the scores of the customers of its product who could.
        for prod, g in cfg["gate"].items():
            col = params[g["column"]]
            m = out["product"] == prod
            inside = m & (col == 1) & out["score"].notna()
            if inside.any():
                out.loc[m & (col == 0), "score"] = float(out.loc[inside, "score"].quantile(g.get("quantile", 1.0)))
    for g in cfg.get("gates", []):
        # further certainties of the same kind: customers for whom `column` equals `equals` take the given quantile
        # of the scores of the other measured customers of the product (default: the top)
        m = (out["product"] == g["product"]) & (params[g["column"]] == g["equals"])
        rest = (out["product"] == g["product"]) & ~m & out["score"].notna() & (out["weight_measured"] > 0)
        if m.any() and rest.any():
            out.loc[m, "score"] = float(out.loc[rest, "score"].quantile(g.get("quantile", 1.0)))
    if cfg.get("product_align"):
        # put the products on a common scale: a product's scores are centred on the mobile average, then spread
        # and shifted by the given amounts (rehearsal: Maxbox scores were too compressed and too high)
        seen = (out["weight_measured"] > 0) & out["score"].notna() & (params["sessions"].notna() | params["calls"].notna())
        ref = float(out.loc[seen & (out["product"] == "mobile"), "score"].mean())
        for prod, a in cfg["product_align"].items():
            m = out["product"] == prod
            mean_p = float(out.loc[seen & m, "score"].mean())
            out.loc[m, "score"] = ref + a.get("stretch", 1.0) * (out.loc[m, "score"] - mean_p) + a.get("shift", 0.0)
    out["score"] = out["score"].fillna(cfg["neutral_score"]).clip(0, 100).round(2)
    return out


def main(argv: list[str]) -> None:
    t0 = time.time()
    cfg_path = paths.REPO / "config" / (argv[argv.index("--config") + 1] if "--config" in argv else "qoe_formula.yaml")
    name = argv[argv.index("--name") + 1] if "--name" in argv else "t3_qoe_score"
    cfg = yaml.safe_load(cfg_path.read_text())
    params = pd.read_parquet(paths.FEATURES / "qoe_params.parquet")
    sig = paths.FEATURES / "qoe_signature.parquet"
    if sig.exists():
        # the learnt SmartCare signature of the inactive state, as a note: 100 = looks in use, 0 = looks inactive.
        # Only for customers able to churn; the others are not read on it.
        params = params.merge(pd.read_parquet(sig), on="msisdn", how="left")
        # mobile: average of the model learnt on every inactive line and of the one learnt on recently inactive lines only
        # (0.48 / 0.41 and 0.41 / 0.43 on all pairs / recent pairs); Maxbox: the model on every SmartCare parameter
        mob = params[[c for c in ("sig_mobile_state", "sig_mobile_state_recent2") if c in params.columns]].mean(axis=1)
        s = np.where(params["product"] == "mobile", mob, params["sig_maxbox_all"])
        able = np.where(params["product"] == "mobile", params["bss_flag_30"] == 1, params["bss_flag_facturation"] == 1)
        params["sig_stay_note"] = np.where(able, 100.0 * (1.0 - s), np.nan)
    jt = paths.FEATURES / f"{cfg.get('joint_table', 'qoe_joint')}.parquet"
    if jt.exists():
        # the model trained on both sources on the labelled rehearsal, as a note: 100 x (1 - risk^(1/4))
        j = pd.read_parquet(jt)[["msisdn", "joint_risk"]]
        params = params.merge(j, on="msisdn", how="left")
        params["joint_stay_note"] = 100.0 * (1.0 - params["joint_risk"].fillna(0).clip(0, 1) ** 0.25)
    res = score(params, cfg, like_for_like="--like-for-like" in argv)
    avg = cfg.get("average_with")
    if avg:
        # final step: the formula's score averaged with the score of the model trained on both sources (models/qoe_formula/joint.py)
        j = pd.read_parquet(paths.FEATURES / f"{avg['table']}.parquet")[["msisdn", "score"]].rename(columns={"score": "joint_score"})
        res = res.merge(j, on="msisdn", how="left")
        res["formula_score"] = res["score"]
        res["joint_score"] = res["joint_score"].fillna(res["formula_score"])
        res["score"] = ((1 - avg["share"]) * res["formula_score"] + avg["share"] * res["joint_score"]).clip(0, 100).round(2)
    res.to_parquet(paths.mart("qoe_formula_score"), index=False)
    total_w = sum(p["weight"] for p in cfg["parameters"].values())
    card = {
        "task": "T3 QoE score", "formula": "sum(weight x note) / sum(weight) over measured parameters; note linear between good (100) and bad (0)",
        "config": cfg_path.name, "customers": int(len(res)), "total_weight": total_w,
        "scored_from_measurements": float((res["weight_measured"] > 0).mean()),
        "parameters": {
            k: {"label": p["label"], "weight": p["weight"], "good": p.get("good", p.get("good_q", "position")),
                "bad": p.get("bad", p.get("bad_q", "position")), "source": p["source"], "why": p["why"],
                "measured_share": float(res[f"note_{k}"].notna().mean()), "mean_note": float(res[f"note_{k}"].mean())}
            for k, p in cfg["parameters"].items()},
        "score_by_product": {prod: {"mean": float(g["score"].mean()), "p10": float(g["score"].quantile(0.1)), "median": float(g["score"].median()),
                                    "below_65_share_of_measured": float((g.loc[g["weight_measured"] > 0, "score"] < 65).mean())}
                             for prod, g in res.groupby("product")},
    }
    for prod, v in card["score_by_product"].items():
        print(f"{prod:7s} mean={v['mean']:.1f} p10={v['p10']:.1f} median={v['median']:.1f} below 65 (measured)={v['below_65_share_of_measured']:.3f}")
    for k, v in card["parameters"].items():
        print(f"  {k:24s} weight={v['weight']:>3} measured={v['measured_share']:.3f} mean note={v['mean_note']:.1f}")
    if "--no-submit" not in argv:
        card["submission"] = write_submission("qoe", res[["msisdn", "score"]], name)
    card["seconds"] = round(time.time() - t0, 1)
    write_card("qoe_formula", card)


if __name__ == "__main__":
    main(sys.argv[1:])
