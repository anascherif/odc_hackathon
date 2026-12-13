from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_reports_tables_and_mode(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["data_mode"] == "mock"
    names = {t["name"] for t in body["tables"]}
    assert {"customer_scores", "agg_zone_period", "dim_site"} <= names
    assert body["missing_tables"] == []
    assert all(t["rows"] > 0 for t in body["tables"])
    assert "database" in body and "llm" in body


def test_meta_lists_filters(client):
    m = client.get("/api/meta").json()
    assert m["data_mode"] == "mock"
    assert {p["id"] for p in m["products"]} == {"mobile", "maxbox"}
    assert m["periods"]["default_type"] == "month"
    assert m["periods"]["default"] == m["periods"]["month"][-1]
    assert len(m["governorates"]) == 24
    assert {o["product"] for o in m["offers"]} == {"mobile", "maxbox"}
    assert m["segments"] and m["value_segments"]
    assert {u["id"] for u in m["usages"]} == {"voice", "data", "video", "access"}
    assert m["action_threshold"] == 65


def test_data_mode_is_switched_by_env(mock_root, monkeypatch):
    monkeypatch.setenv("DATA_MODE", "real")
    monkeypatch.setenv("DATA_ROOT", str(mock_root))  # no marts/ folder there
    from backend.main import create_app

    with TestClient(create_app()) as c:
        h = c.get("/api/health").json()
        assert h["data_mode"] == "real"
        assert h["status"] == "degraded"
        assert "customer_scores" in h["missing_tables"]
        # meta still answers with empty lists rather than failing
        assert c.get("/api/meta").status_code == 200


def test_bad_data_mode_is_refused(monkeypatch):
    import pytest

    from backend.deps import load_settings

    monkeypatch.setenv("DATA_MODE", "demo")
    with pytest.raises(ValueError):
        load_settings()
