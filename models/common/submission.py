"""Write a task file for the hub and check it against the organisers' sample."""
from __future__ import annotations

import pandas as pd

from pipeline.common import paths


def write_submission(task: str, df: pd.DataFrame, name: str | None = None) -> str:
    """`df` must have exactly the sample's columns. Rows are put in the sample's order."""
    sample = pd.read_parquet(paths.SLIM / f"task_{task}_sample_submission.parquet")
    key = sample.columns[0]
    assert list(df.columns) == list(sample.columns), f"columns {list(df.columns)} != {list(sample.columns)}"
    assert df[key].is_unique, "duplicate ids"
    assert set(df[key]) == set(sample[key]), "ids differ from the sample"
    assert not df.isna().any().any(), "missing values"
    out_df = sample[[key]].merge(df, on=key, how="left")
    paths.SUBMISSIONS.mkdir(parents=True, exist_ok=True)
    out = paths.SUBMISSIONS / f"{name or task}.csv"
    out_df.to_csv(out, index=False)
    print(f"submission: {out}  rows={len(out_df):,}")
    return str(out)
