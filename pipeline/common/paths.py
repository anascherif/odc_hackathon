"""Where every table lives. The only module that names a data path (folder_structure.md rule 2)."""

from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("DATA_ROOT", REPO / "data")).resolve()
# Raw lot files, downloaded once from S3 (Data/lot_teams/ and Data/competition/) by a throttled job.
RAW = Path(os.environ.get("RAW_ROOT", Path.home() / "anas" / "data")).resolve()
RAW_LOT = RAW / "lot_teams"
RAW_COMP = RAW / "competition"

SLIM = DATA / "slim"
MARTS = DATA / "marts"
TMP = DATA / "tmp"
CONFIG = REPO / "config"
GEO = REPO / "frontend" / "public" / "geo"


def slim(name: str) -> Path:
    return SLIM / f"{name}.parquet"


def mart(name: str) -> Path:
    return MARTS / f"{name}.parquet"


def ensure() -> None:
    for p in (SLIM, MARTS, TMP):
        p.mkdir(parents=True, exist_ok=True)
