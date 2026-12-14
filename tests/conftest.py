"""Test setup: mock data in data/mock, a throwaway Postgres schema, a throwaway audit file.

Postgres tests run when TEST_DATABASE_URL is set (in the environment or .env) and reachable; they use their own
schema (nv_test) so they never touch the dev tables. Read tests need only the Parquet mock tables.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
ENV = {**dotenv_values(ROOT / ".env"), **os.environ}
TEST_DB = ENV.get("TEST_DATABASE_URL")

# set before backend.deps is imported: it reads the environment once
os.environ["DATA_MODE"] = "mock"
os.environ.setdefault("NV_ALLOWED_HOSTS", "testserver")  # the Host that TestClient sends
if TEST_DB:
    sep = "&" if "?" in TEST_DB else "?"
    os.environ["DATABASE_URL"] = f"{TEST_DB}{sep}options=-csearch_path%3Dnv_test"

if not (ROOT / "data" / "mock" / "customer_scores.parquet").exists():
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_mock.py")], check=True)


def _db_ready():
    if not TEST_DB:
        return False
    try:
        import psycopg
        with psycopg.connect(TEST_DB, connect_timeout=2, autocommit=True) as c:
            c.execute("CREATE SCHEMA IF NOT EXISTS nv_test")
            c.execute("DROP TABLE IF EXISTS nv_test.actions, nv_test.exports, nv_test.saved_views")
        return True
    except Exception:
        return False


DB_READY = _db_ready()
needs_db = pytest.mark.skipif(not DB_READY, reason="TEST_DATABASE_URL not set or not reachable")


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    from fastapi.testclient import TestClient
    from backend import audit
    from backend.main import app

    audit.AUDIT_FILE = tmp_path_factory.mktemp("audit") / "audit.jsonl"
    with TestClient(app) as c:
        yield c
