"""T2: what the customers of a site usually call about, computed without the own-answer leak.

    python -m models.typology.site_te

For each contact: the share of each main code among the labelled contacts of the same home site, over the whole year.
A training contact only sees the codes of customers in the OTHER validation folds (its whole fold is left out, so its own
customer's contacts are never in the count and there is no deficit to read). A test contact sees every training label.
Shares are pulled towards the overall mix when the site has few contacts. The count of labelled contacts is scaled so
that training and test contacts are on the same footing (a training contact sees four fifths of the labels).

The folds are the ones models/typology/train.py uses (GroupKFold by customer, same row order), so a validation contact's
shares come only from the customers its model was trained on.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from models.typology.train import code_of
from pipeline.common import paths
from pipeline.common.db import write_log

CODES = ["RET632", "RET634", "RET633", "RET635", "RET663", "RES761", "RES773", "REC543", "REC5101", "REC541", "REC545"]
PSEUDO = 10.0


def table(frame: pd.DataFrame, key: str, tag: str) -> pd.DataFrame:
    """frame: contact_id, <key>, code (NaN for test), fold (-1 for test)."""
    lab = frame[frame["code"].notna()]
    ind = {c: (lab["code"] == c).astype(float) for c in CODES}
    ind.update({"fam_ret": lab["code"].str.startswith("RET").astype(float), "fam_rec": lab["code"].str.startswith("REC").astype(float),
                "fam_res": lab["code"].str.startswith("RES").astype(float)})
    L = pd.DataFrame(ind).assign(n=1.0, key=lab[key].values, fold=lab["fold"].values)
    prior = L[list(ind)].mean()
    tot = L.groupby("key")[list(ind) + ["n"]].sum()
    by_fold = L.groupby(["key", "fold"])[list(ind) + ["n"]].sum()
    k = frame[key].values
    all_ = tot.reindex(k).fillna(0).values
    idx = pd.MultiIndex.from_arrays([k, frame["fold"].values])
    own = by_fold.reindex(idx).fillna(0).values                      # the contact's own fold; zero for test contacts
    seen = all_ - own
    n = seen[:, -1]
    out = pd.DataFrame({"contact_id": frame["contact_id"].values})
    out[f"te_{tag}_n"] = np.where(frame["fold"].values < 0, n * 0.8, n)
    for j, c in enumerate(ind):
        out[f"te_{tag}_{c}"] = (seen[:, j] + PSEUDO * prior[c]) / (n + PSEUDO)
    return out


def main() -> None:
    t0 = time.time()
    ctx = pd.read_parquet(paths.FEATURES / "contact_context.parquet", columns=["contact_id", "msisdn", "home_site", "localisation", "in_task"])
    train = pd.read_parquet(paths.SLIM / "task_typology_train.parquet")
    train["code"] = code_of(train["typologie"])
    test = pd.read_parquet(paths.SLIM / "task_typology_test.parquet")
    tr = train[["contact_id", "code"]].merge(ctx, on="contact_id", how="left").reset_index(drop=True)      # same order as the trainer
    tr["fold"] = -1
    for f, (_, b) in enumerate(GroupKFold(n_splits=5).split(tr, np.zeros(len(tr)), tr["msisdn"])):
        tr.loc[b, "fold"] = f
    te = test[["contact_id"]].merge(ctx, on="contact_id", how="left").assign(code=np.nan, fold=-1)
    frame = pd.concat([tr, te], ignore_index=True)
    frame["home_site"] = frame["home_site"].fillna("unknown")
    frame["localisation"] = frame["localisation"].astype(str)
    out = table(frame, "home_site", "site").merge(table(frame, "localisation", "loc"), on="contact_id")
    out.to_parquet(paths.FEATURES / "typology_site_te.parquet", index=False)
    write_log("typology_site_te", {"rows": int(len(out)), "columns": int(out.shape[1] - 1), "seconds": round(time.time() - t0, 1)})
    m = out.merge(frame[["contact_id", "fold"]], on="contact_id")
    print(f"typology_site_te rows={len(out):,} columns={out.shape[1] - 1} | labelled contacts seen per site: train {m.loc[m.fold >= 0, 'te_site_n'].mean():.1f}, "
          f"test {m.loc[m.fold < 0, 'te_site_n'].mean():.1f} | {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
