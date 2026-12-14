"""Loads the threshold and weight tables of config/ai/ (config/ itself holds the app's own tables)."""
from __future__ import annotations

from functools import lru_cache

import yaml

from .paths import REPO


@lru_cache
def thresholds() -> dict:
    return yaml.safe_load((REPO / "config" / "ai" / "thresholds.yaml").read_text(encoding="utf-8"))
