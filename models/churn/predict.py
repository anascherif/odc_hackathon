"""Churn risk for the month after the last BSS month (November, from the October row), with reasons per customer.

    python -m models.churn.predict

Uses the clean models (data up to the row's own month only). Lines that cannot churn next month
(mobile not active in the last 30 days, Maxbox not billed) get probability 0 and the reason says so.
Reasons are LightGBM contributions (`pred_contrib`), the three largest pushing the risk up.
"""
from __future__ import annotations

import json
import time

import joblib
import numpy as np
import pandas as pd

from models.churn.train import LINES, load
from models.common.cards import write_card
from pipeline.common import paths

AS_OF = 202610


def main() -> None:
    t0 = time.time()
    df = load()
    df = df[df["as_of"] == AS_OF]
    out = []
    for key, line in LINES.items():
        pack = joblib.load(paths.MODELS / "churn" / f"churn_{key}.joblib")
        feats, models = pack["features"], pack["models"]
        d = df[df["ligne_pdt"] == line]
        p = np.mean([m.predict(d[feats]) for m in models], axis=0)
        contrib = models[0].predict(d[feats], pred_contrib=True)[:, :-1]
        top = np.argsort(-contrib, axis=1)[:, :6]      # the reader drops the 'can churn at all' flags and keeps three
        reasons = [json.dumps([{"feature": feats[j], "value": (None if pd.isna(row[feats[j]]) else str(row[feats[j]])),
                                "push": round(float(contrib[i, j]), 3)} for j in top[i] if contrib[i, j] > 0])
                   for i, (_, row) in enumerate(d.iterrows())]
        at_risk = d["at_risk"].fillna(0).values.astype(int)
        out.append(pd.DataFrame({"msisdn": d["msisdn"].values, "product": key, "at_risk": at_risk,
                                 "churn_p": np.where(at_risk == 1, p, 0.0), "churn_reasons": reasons}))
    res = pd.concat(out)
    res["churn_rank_pct"] = res.groupby("product")["churn_p"].rank(pct=True)
    res.to_parquet(paths.mart("churn_scores"), index=False)
    summary = res.groupby("product").agg(customers=("msisdn", "size"), at_risk=("at_risk", "sum"),
                                         expected_churners=("churn_p", "sum"), mean_p=("churn_p", "mean")).round(4).reset_index().to_dict("records")
    write_card("churn_scoring", {"as_of": AS_OF, "predicts": "November 2026", "summary": summary, "seconds": round(time.time() - t0, 1)})
    print(summary)


if __name__ == "__main__":
    main()
