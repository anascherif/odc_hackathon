from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from backend.deps import REPO_ROOT, load_dotenv
from tests.fixtures.dev_mock import build


@pytest.fixture(scope="session")
def mock_root(tmp_path_factory):
    """A data root holding fresh dev mock tables under mock/."""
    root = tmp_path_factory.mktemp("data")
    build(root / "mock", n_customers=1500)
    return root


@pytest.fixture()
def client(mock_root, monkeypatch):
    load_dotenv(REPO_ROOT / ".env")
    monkeypatch.setenv("DATA_MODE", "mock")
    monkeypatch.setenv("DATA_ROOT", str(mock_root))
    # Tests never touch the dev database.
    if os.environ.get("TEST_DATABASE_URL"):
        monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    from backend.main import create_app

    with TestClient(create_app()) as c:
        yield c
