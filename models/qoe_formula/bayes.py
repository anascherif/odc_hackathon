"""T3: score from two independent sources combined by Bayes' rule. Nothing here is tuned on the hub.

    python -m models.qoe_formula.bayes [--gamma 1.0] [--name t3_bayes]

For a customer able to churn in November (mobile line active in October, box billed in October):

    odds  = p / (1 - p)            p = probability of churning in November from the BSS history (T1 model on the October row)
    LR    = (s / (1 - s)) ^ gamma  s = SmartCare signature of the inactive state (models/qoe_formula/signature.py),
                                       learnt on pairs matched at equal traffic, so s / (1 - s) is a likelihood ratio
    stay  = 1 / (1 + odds x LR / kappa)
    score = 100 x stay

A customer not able to churn scores 100 (churn is an event: an inactive line cannot become inactive).
A customer without SmartCare records has LR = 1.

kappa turns odds in the population into a probability on matched pairs. It is set per product on the labelled
rehearsal (September state against October churn, pairs matched like the organisers'): 0.08 mobile, 0.03 Maxbox.
gamma = 1 is Bayes' rule taken literally; a value under 1 trusts the SmartCare signature less.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from models.common.cards import write_card
from models.common.submission import write_submission
from pipeline.common import paths

KAPPA = {"mobile": 0.08, "maxbox": 0.03}
SIGNATURE = {"mobile": "sig_mobile_state", "maxbox": "sig_maxbox_all"}
CLIP = (0.03, 0.97)


def score(gamma: float = 1.0) -> pd.DataFrame:
    p = pd.read_parquet(paths.FEATURES / "qoe_params.parquet", columns=["msisdn", "product", "bss_flag_30", "bss_flag_facturation", "sessions", "calls"])
    p = p.merge(pd.read_parquet(paths.mart("churn_scores"))[["msisdn", "churn_p"]], on="msisdn", how="left")
    p = p.merge(pd.read_parquet(paths.FEATURES / "qoe_signature.parquet"), on="msisdn", how="left")
    mobile = (p["product"] == "mobile").values
    able = np.where(mobile, p["bss_flag_30"].fillna(0).values == 1, p["bss_flag_facturation"].fillna(0).values == 1)
    risk = p["churn_p"].fillna(0).clip(0, 1 - 1e-6).values
    odds = np.where(able, risk / (1 - risk), 0.0)
    s = np.where(mobile, p[SIGNATURE["mobile"]].values, p[SIGNATURE["maxbox"]].values)
    s = np.clip(s, *CLIP)
    lr = np.where(np.isnan(s), 1.0, (s / (1 - s)) ** gamma)
    kappa = np.where(mobile, KAPPA["mobile"], KAPPA["maxbox"])
    out = p[["msisdn", "product"]].copy()
    out["able_to_churn"] = able.astype(int)
    out["churn_risk_bss"] = risk
    out["signature_inactive"] = s
    out["likelihood_ratio"] = lr
    out["score"] = (100.0 / (1.0 + odds * lr / kappa)).round(2)
    return out


def main(argv: list[str]) -> None:
    gamma = float(argv[argv.index("--gamma") + 1]) if "--gamma" in argv else 1.0
    name = argv[argv.index("--name") + 1] if "--name" in argv else "t3_bayes"
    res = score(gamma)
    res.to_parquet(paths.mart("qoe_bayes_score"), index=False)
    seen = res["signature_inactive"].notna()
    card = {"task": "T3, Bayes form", "gamma": gamma, "kappa": KAPPA, "signature": SIGNATURE,
            "customers": int(len(res)), "able_to_churn_share": float(res["able_to_churn"].mean()), "with_signature_share": float(seen.mean()),
            "by_product": {k: {"mean": float(g["score"].mean()), "p10": float(g["score"].quantile(0.1)), "median": float(g["score"].median()),
                               "below_50_share": float((g["score"] < 50).mean())} for k, g in res.groupby("product")},
            "submission": write_submission("qoe", res[["msisdn", "score"]], name)}
    for k, v in card["by_product"].items():
        print(f"{k:7s} mean={v['mean']:.1f} p10={v['p10']:.1f} median={v['median']:.1f} below 50={v['below_50_share']:.3f}")
    write_card("qoe_bayes", card)


if __name__ == "__main__":
    main(sys.argv[1:])
