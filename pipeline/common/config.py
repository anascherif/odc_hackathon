"""Loads config/thresholds.yaml (and later fix_catalog.yaml)."""

from __future__ import annotations

from functools import lru_cache

import yaml

from pipeline.common import paths


@lru_cache(maxsize=None)
def thresholds() -> dict:
    return yaml.safe_load((paths.CONFIG / "thresholds.yaml").read_text(encoding="utf-8"))


def band_sql(expr: str, spec: dict) -> str:
    """SQL giving 1 (good), 0.5 (degraded), 0 (bad) or NULL for one indicator."""
    g, b = spec["good"], spec["bad"]
    if spec.get("higher_is_better", True):
        return f"CASE WHEN ({expr}) IS NULL THEN NULL WHEN ({expr}) >= {g} THEN 1.0 WHEN ({expr}) >= {b} THEN 0.5 ELSE 0.0 END"
    return f"CASE WHEN ({expr}) IS NULL THEN NULL WHEN ({expr}) <= {g} THEN 1.0 WHEN ({expr}) <= {b} THEN 0.5 ELSE 0.0 END"
