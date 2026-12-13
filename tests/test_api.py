from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from tests.conftest import GOV


def test_health_reports_tables_and_mode(client):
    body = client.get("/api/health").json()
    assert body["data_mode"] == "real"
    names = {t["name"] for t in body["tables"]}
    assert {"customer_scores", "dim_site", "agg_zone_month"} <= names
    assert "database" in body and "llm" in body


def test_meta_lists_filters(client):
    m = client.get("/api/meta").json()
    assert {p["id"] for p in m["products"]} <= {"mobile", "maxbox"}
    assert m["periods"]["default"] == "2026-11"
    assert m["periods"]["week"] and m["periods"]["day"]
    assert {u["id"] for u in m["usages"]} == {"voice", "data", "video", "access"}
    assert m["action_threshold"] == 65


def test_zones_equal_a_direct_count(client):
    z = client.get("/api/zones", params={"level": "delegation", "parent": GOV}).json()["zones"]
    assert z and all(r["bucket"] for r in z)
    p = client.get(f"/api/zones/governorate/{GOV}").json()
    assert p["customers_evaluated"] == sum(r["measured"] for r in z if r["customers"])
    for key in ("customers_impacted", "mean_score", "trend", "why_critical", "degraded_kpis", "probable_cause", "recurrence", "period", "source"):
        assert key in p
    s = client.get("/api/zones", params={"level": "site", "parent": z[0]["zone_id"]}).json()["zones"]
    assert all("lat" in r for r in s)


def test_bad_level_is_refused(client):
    assert client.get("/api/zones", params={"level": "planet"}).status_code == 422
    assert client.get("/api/zones", params={"product": "fax"}).status_code == 422


def test_customers_list_and_card_never_expose_msisdn(client):
    lst = client.get("/api/customers", params={"below_65": True, "limit": 5}).json()
    assert lst["rows"] and "msisdn" not in lst["rows"][0]
    ref = lst["rows"][0]["customer_ref"]
    card = client.get(f"/api/customers/{ref}")
    assert card.status_code == 200
    assert "msisdn" not in card.text
    c = card.json()
    assert c["score"]["state"] == "measured" and c["score"]["global"] < 65
    assert client.get("/api/customers/C-000000000").status_code == 404


def test_dashboard_and_insights(client):
    d = client.get("/api/dashboard").json()
    assert d["tiles"]["customers"] > 0 and 0 <= d["tiles"]["share_below_65"] <= 1
    for name in ("silent-sufferers", "customer-was-right", "bad-starts", "complaints"):
        assert client.get(f"/api/insights/{name}").status_code == 200, name
    assert client.get("/api/quadrant", params={"min_customers": 5}).status_code == 200
    t = client.get("/api/timeline").json()
    assert t["months"] and t["weeks"]


def test_priorities_have_rule_and_cheapest_fix(client):
    s = client.get("/api/priorities/sites", params={"limit": 5}).json()
    assert s["rule"].startswith("P = N × G")
    for r in s["rows"]:
        assert r["action"]["fix"]
    c = client.get("/api/priorities/customers", params={"limit": 5}).json()
    assert c["rows"] == sorted(c["rows"], key=lambda r: -r["priority_tnd"])


def test_proof_recomputes_the_panel_figure(client):
    p = client.get(f"/api/zones/governorate/{GOV}").json()
    proof = client.get("/api/proof", params={"metric": "share_below_65", "level": "governorate", "zone_id": GOV}).json()
    assert proof["value"] == pytest.approx(p["share_below_65"], abs=1e-4)
    assert "SELECT" in proof["sql"] and proof["tables"]


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")
def test_two_step_action_and_export(client):
    assert client.post("/api/actions/confirm", json={"token": "nope"}).status_code == 409
    pv = client.post("/api/actions/preview", json={"kind": "network_fix", "target_type": "site", "target_id": "Z00_0000", "title": "test"}).json()
    a = client.post("/api/actions/confirm", json={"token": pv["token"]}).json()
    assert a["status"] == "to_validate"
    assert client.post("/api/actions/confirm", json={"token": pv["token"]}).status_code == 409  # single use
    assert client.patch(f"/api/actions/{a['id']}", json={"status": "done"}).status_code == 409  # must go through in_progress
    assert client.patch(f"/api/actions/{a['id']}", json={"status": "in_progress"}).json()["status"] == "in_progress"
    assert client.patch(f"/api/actions/{a['id']}", json={"status": "done"}).json()["status"] == "done"
    ex = client.post("/api/exports/preview", json={"filters": {"below_65": True}}).json()
    assert ex["summary"]["rows"] > 0
    csv = client.post("/api/exports/confirm", json={"token": ex["token"]})
    assert csv.status_code == 200 and "customer_ref" in csv.text.splitlines()[0] and "msisdn" not in csv.text
    events = [r["event"] for r in client.get("/api/audit").json()["rows"][:4]]
    assert "export.confirm" in events and "action.update" in events


def test_data_mode_is_switched_by_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_MODE", "mock")
    monkeypatch.setenv("DATA_ROOT", str(tmp_path))  # no mock/ folder there
    from backend.main import create_app

    with TestClient(create_app()) as c:
        h = c.get("/api/health").json()
        assert h["data_mode"] == "mock"
        assert h["status"] == "degraded"
        assert "customer_scores" in h["missing_tables"]
        assert c.get("/api/meta").status_code == 200


def test_bad_data_mode_is_refused(monkeypatch):
    from backend.deps import load_settings

    monkeypatch.setenv("DATA_MODE", "demo")
    with pytest.raises(ValueError):
        load_settings()
