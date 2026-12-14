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
# The organisers' prefix for the voice and session folders under LOT, set in .env (NV_SOURCE_PREFIX).
SRC = os.environ.get("NV_SOURCE_PREFIX", "")
VOICE_DIR = LOT + f"{SRC}/"
SESSIONS_DIR = LOT + f"{SRC}_userplane/"
VOICE_CDR = VOICE_DIR + f"{SRC}_voix_cdr.csv"
VOICE_DICT = VOICE_DIR + f"{SRC}_voix_dictionnaire.csv"

# Task folders as they are in the bucket since 13 December 18:00: three scored tasks.
# T3 is a QoE score from an explainable formula (the folder keeps the name "segmentation").
TASKS = {
    "churn": COMP + "t1_churn/",
    "typology": COMP + "t2_typology/",
    "qoe": COMP + "t3_segmentation/",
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
