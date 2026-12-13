from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from backend.deps import REPO_ROOT, load_dotenv
from tests.fixtures.sample_marts import build

load_dotenv(REPO_ROOT / ".env")  # before collection, so skipif sees TEST_DATABASE_URL
MARTS = REPO_ROOT / "data" / "marts"
GOV = "TN61"  # Gafsa


@pytest.fixture(scope="session")
def data_root(tmp_path_factory):
    """A data root whose marts/ folder holds one governorate of the real marts."""
    if not (MARTS / "customer_scores.parquet").exists():
        pytest.skip("real marts not built (run python -m pipeline.run_all on the instance)")
    root = tmp_path_factory.mktemp("data")
    build(MARTS, root / "marts", GOV)
    return root


@pytest.fixture()
def client(data_root, monkeypatch):
    load_dotenv(REPO_ROOT / ".env")
    monkeypatch.setenv("DATA_MODE", "real")
    monkeypatch.setenv("DATA_ROOT", str(data_root))
    # Tests never touch the dev database.
    if os.environ.get("TEST_DATABASE_URL"):
        monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    from backend.main import create_app

    with TestClient(create_app()) as c:
        yield c
