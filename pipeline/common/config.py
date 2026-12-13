"""Loads config/pipeline_thresholds.yaml (the pipeline's bands; the app reads config/thresholds.yaml)."""

from __future__ import annotations

from functools import lru_cache

import yaml

from pipeline.common import paths


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


@lru_cache(maxsize=None)
def thresholds(calibrated: bool = True) -> dict:
    """pipeline_thresholds.yaml, overlaid with thresholds_calibrated.yaml when it exists (task D17).

    ``calibrated=False`` gives the team values alone: calibration itself must start from them."""
    base = yaml.safe_load((paths.CONFIG / "pipeline_thresholds.yaml").read_text(encoding="utf-8"))
    cal = paths.CONFIG / "thresholds_calibrated.yaml"
    if calibrated and cal.exists():
        base = _merge(base, yaml.safe_load(cal.read_text(encoding="utf-8")) or {})
    return base


def band_sql(expr: str, spec: dict) -> str:
    """SQL giving 1 (good), 0.5 (degraded), 0 (bad) or NULL for one indicator."""
    g, b = spec["good"], spec["bad"]
    if spec.get("higher_is_better", True):
        return f"CASE WHEN ({expr}) IS NULL THEN NULL WHEN ({expr}) >= {g} THEN 1.0 WHEN ({expr}) >= {b} THEN 0.5 ELSE 0.0 END"
    return f"CASE WHEN ({expr}) IS NULL THEN NULL WHEN ({expr}) <= {g} THEN 1.0 WHEN ({expr}) <= {b} THEN 0.5 ELSE 0.0 END"
