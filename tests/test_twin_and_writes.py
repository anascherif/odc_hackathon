"""Digital twin, and the two-step writes (preview, then confirm) stored in Postgres with an audit line."""
import pytest

from tests.conftest import needs_db


def _site(client):
    return client.get("/api/priorities/sites", params={"limit": 1}).json()["rows"][0]["site_code"]


def test_twin_plan_and_simulate(client):
    site = _site(client)
    plan = client.get(f"/api/twin/{site}").json()
    assert plan
    fix = client.get("/api/fixes").json()[0]["id"]
    r = client.post("/api/twin/simulate", json={"site": site, "fix": fix})
    assert r.status_code == 200


def test_twin_unknown_fix(client):
    r = client.post("/api/twin/simulate", json={"site": _site(client), "fix": "magic"})
    assert r.status_code == 400


def test_confirm_needs_a_fresh_token(client):
    assert client.post("/api/actions/confirm", json={"token": "made-up"}).status_code == 403


@needs_db
def test_action_lifecycle(client):
    from backend import audit
    body = {"kind": "site", "target": _site(client), "title": "Load rebalancing", "owner": "Radio team"}
    prev = client.post("/api/actions/preview", json=body).json()
    assert prev["status"] == "to_validate"
    row = client.post("/api/actions/confirm", json={"token": prev["token"]}).json()
    assert row["status"] == "to_validate" and row["title"] == body["title"]
    # a token is single use
    assert client.post("/api/actions/confirm", json={"token": prev["token"]}).status_code == 403
    # the flow only goes forward: to_validate -> in_progress -> done
    assert client.patch(f"/api/actions/{row['id']}", json={"status": "done"}).status_code == 409
    assert client.patch(f"/api/actions/{row['id']}", json={"status": "in_progress"}).json()["status"] == "in_progress"
    assert client.patch(f"/api/actions/{row['id']}", json={"status": "done"}).json()["status"] == "done"
    assert client.patch("/api/actions/999999", json={"status": "done"}).status_code == 404
    events = [e["event"] for e in audit.tail()]
    assert "action_created" in events and events.count("action_status") >= 2


@needs_db
def test_export_preview_then_csv(client):
    prev = client.post("/api/exports/preview", json={"name": "below65", "filters": {"score_max": 65}}).json()
    assert prev["rows"] > 0 and len(prev["sample"]) <= 5
    r = client.post("/api/exports/confirm", json={"token": prev["token"]})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert len(lines) == prev["rows"] + 1 and "msisdn" not in lines[0]


@needs_db
def test_saved_views(client):
    row = client.post("/api/views", json={"name": "Kasserine", "state": {"g": "TN42"}}).json()
    assert row["name"] == "Kasserine"
    assert any(v["id"] == row["id"] for v in client.get("/api/views").json())
