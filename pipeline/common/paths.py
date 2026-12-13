"""Single place that names every location. No other module builds a path by hand."""
from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("NV_DATA_DIR", REPO / "data"))

RAW = DATA / "raw"          # local copies of the S3 files, same relative keys
SLIM = DATA / "slim"        # one-pass extracts, only the columns the engine needs
MARTS = DATA / "marts"      # tables the backend reads
MOCK = DATA / "mock"        # same schema as marts, generated
MODELS = DATA / "models"    # model files and cards
TMP = DATA / "tmp"          # DuckDB spill folder
LOGS = DATA / "logs"        # one JSON per job run
FEATURES = DATA / "features"  # model input tables
SUBMISSIONS = DATA / "submissions"  # task files for the hub

BUCKET = "odc-hackathon-tn-2026-assets"
BUCKET_OWNER = "630013976956"
REGION = "eu-north-1"
LOT = "Data/lot_teams/"
COMP = "Data/competition/"

# Task folders as they are in the bucket since 13 December 16:13 (the organisers renumbered them
# and replaced the text classification task with a typology task without text).
TASKS = {
    "churn": COMP + "t1_churn/",
    "typology": COMP + "t2_typology/",
    "contact_reason": COMP + "t3_contact_reason/",
    "segmentation": COMP + "t4_segmentation/",
}


def raw_path(key: str) -> Path:
    """Local path of an S3 key under RAW."""
    return RAW / key


def slim(name: str) -> Path:
    return SLIM / name


def mart(name: str) -> Path:
    return MARTS / f"{name}.parquet"


def ensure_dirs() -> None:
    for d in (RAW, SLIM, MARTS, MOCK, MODELS, TMP, LOGS, FEATURES, SUBMISSIONS):
        d.mkdir(parents=True, exist_ok=True)
