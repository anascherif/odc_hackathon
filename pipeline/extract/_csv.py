"""Typed CSV reading that cannot fail on a surprise value.

Every column is read as text, then cast with TRY_CAST, so a malformed value becomes NULL
instead of stopping a pass over hundreds of millions of rows.
"""
from __future__ import annotations

from pathlib import Path

import duckdb


def columns(con: duckdb.DuckDBPyConnection, src: Path) -> list[str]:
    rows = con.execute(
        f"DESCRIBE SELECT * FROM read_csv('{src}', header=true, all_varchar=true, sample_size=1000)"
    ).fetchall()
    return [r[0] for r in rows]


def typed_select(cols: list[str], types: dict[str, str], default: str | None = "DOUBLE", keep: list[str] | None = None) -> str:
    """SELECT list: `types` gives explicit SQL types, other columns get `default` (None drops them)."""
    out = []
    for c in keep or cols:
        if c not in cols:
            out.append(f"NULL AS \"{c}\"")
            continue
        t = types.get(c, default)
        if t is None:
            continue
        out.append(f'"{c}"' if t == "VARCHAR" else f'TRY_CAST("{c}" AS {t}) AS "{c}"')
    return ",\n  ".join(out)


def copy_csv_to_parquet(con, src: Path, out: Path, select: str, extra_cols: str = "") -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    con.execute(
        f"""COPY (
              SELECT {extra_cols}{select}
              FROM read_csv('{src}', header=true, all_varchar=true)
            ) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 500000)"""
    )
    tmp.rename(out)
