"""Loads the threshold and weight tables of config/."""
from __future__ import annotations

from functools import lru_cache

import yaml

from .paths import REPO


@lru_cache
def thresholds() -> dict:
    return yaml.safe_load((REPO / "config" / "thresholds.yaml").read_text())
