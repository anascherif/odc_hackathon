"""Regression tests for the defects found in the security review (Cloudflare security-audit attack classes).

Each test names the input that used to break the API and what it did before the fix.
"""
import pytest

from backend.routers import write
from tests.conftest import needs_db


@pytest.mark.parametrize("params", [{"offset": -1}, {"limit": -1}, {"limit": 0}, {"limit": 501}])
def test_customer_paging_is_bounded(client, params):
    # was: 500 from DuckDB on a negative LIMIT/OFFSET
    assert client.get("/api/customers", params=params).status_code == 422


@pytest.mark.parametrize("path", ["/api/audit?limit=-1", "/api/audit?limit=100000", "/api/priorities/sites?limit=-1"])
def test_list_limits_are_bounded(client, path):
    # was: limit=-1 sliced [-(-1):], returning the whole log but its first line
    assert client.get(path).status_code == 422


def test_search_text_is_bounded(client):
    assert client.get("/api/customers", params={"q": "x" * 200}).status_code == 422


def test_card_opens_from_the_lot_token(client):
    # The organisers' T4 brief: "a customer view for one customer token" and "show tokens (MSI_…)".
    # In this lot the msisdn is already a pseudonymous token, not a phone number, so it is not an oracle.
    from backend.deps import query_one
    row = query_one("SELECT customer_ref, msisdn FROM customer_scores WHERE customer_ref IS NOT NULL LIMIT 1")
    by_ref = client.get(f"/api/customers/{row['customer_ref']}")
    by_token = client.get(f"/api/customers/{row['msisdn']}")
    assert by_ref.status_code == 200 and by_token.status_code == 200
    assert by_token.json()["customer_ref"] == row["customer_ref"] and by_token.json()["token"] == row["msisdn"]
    assert client.get("/api/customers/MSI_DOES_NOT_EXIST").status_code == 404


@pytest.mark.parametrize("filters", [{"score_min": "abc"}, {"product": ["mobile"]}, {"gov": {"x": 1}},
                                     {"score_max": 1000}])
def test_export_filters_are_typed(client, filters):
    # was: 500 (float("abc"), or a list bound as a DuckDB parameter)
    assert client.post("/api/exports/preview", json={"filters": filters}).status_code == 422


@pytest.mark.parametrize("name", ['a"b', "a\r\nX-Evil: 1", "../etc", ""])
def test_export_name_cannot_break_the_header(client, name):
    # was: the name went raw into Content-Disposition; CRLF dropped the connection after the audit line was written
    assert client.post("/api/exports/preview", json={"name": name}).status_code == 422


def test_export_ignores_unknown_filter_keys(client):
    r = client.post("/api/exports/preview", json={"filters": {"product": "mobile", "level": "governorate"}})
    assert r.status_code == 200
    assert r.json()["filters"] == {"product": "mobile"}


@needs_db
def test_export_is_capped(client, monkeypatch):
    monkeypatch.setattr(write, "EXPORT_MAX_ROWS", 7)
    p = client.post("/api/exports/preview", json={"name": "capped"}).json()
    assert p["capped"] and p["rows"] == 7 and p["matching"] > 7
    csv = client.post("/api/exports/confirm", json={"token": p["token"]}).text
    assert len(csv.strip().splitlines()) == 1 + 7


@pytest.mark.parametrize("body", [
    {"kind": "bogus", "target": "x", "title": "y"},
    {"kind": "site", "target": "", "title": "y"},
    {"kind": "site", "target": "x", "title": "y" * 201},
    {"kind": "site", "target": "x", "title": "y", "detail": {"blob": "z" * 5000}},
])
def test_action_preview_is_validated(client, body):
    assert client.post("/api/actions/preview", json=body).status_code == 422


def test_unknown_status_is_422(client):
    assert client.patch("/api/actions/1", json={"status": "anything"}).status_code == 422


def test_pending_previews_are_capped(client, monkeypatch):
    monkeypatch.setattr(write, "MAX_PENDING", 5)
    monkeypatch.setattr(write, "_pending", {})
    for _ in range(12):
        client.post("/api/actions/preview", json={"kind": "site", "target": "x", "title": "y"})
    assert len(write._pending) <= 5


@pytest.mark.parametrize("ctype", [None, "text/plain", "application/x-www-form-urlencoded"])
def test_writes_need_json_content_type(client, ctype):
    # was: a cross-site fetch with a Blob body (no Content-Type, no preflight) was parsed as JSON
    headers = {"content-type": ctype} if ctype else {}
    r = client.post("/api/views", content=b'{"name":"x","state":{}}', headers=headers)
    assert r.status_code == 415


def test_twin_cost_must_be_finite_and_positive(client):
    for cost in [-5, 1e12]:
        r = client.post("/api/twin/simulate", json={"site": "S", "fix": "load_rebalancing", "cost_tnd": cost})
        assert r.status_code == 422


def test_responses_are_not_cached_or_sniffed(client):
    r = client.get("/api/meta")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["cache-control"] == "no-store"


def test_agent_question_is_bounded(client):
    for q in ("", "x" * 501):
        assert client.post("/api/agent/chat", json={"question": q}).status_code == 422


# --- second audit (Cloudflare security-audit skill, unit review + cross-unit pass) ---

def test_api_refuses_an_unknown_host(client):
    # was: any Host was answered, so a DNS-rebound page (evil.example -> 127.0.0.1) could read every route
    assert client.get("/api/health", headers={"host": "evil.example:8000"}).status_code == 400
    assert client.get("/api/health", headers={"host": "localhost:8000"}).status_code == 200


@pytest.mark.parametrize("code", ["x" * 65, "Z55_0055;drop", "Z55 0055"])
def test_twin_site_code_is_checked(client, code):
    # was: any string of any length reached the twin and, in real mode, its cache
    assert client.get(f"/api/twin/{code}").status_code in (404, 422)


def test_twin_caches_only_known_sites_and_stays_bounded(monkeypatch):
    # was: every made-up site code added a cache entry for the life of the process
    from simulation import twin
    monkeypatch.setattr(twin, "DATA_MODE", "real")
    monkeypatch.setattr(twin, "_PLANS", {})
    monkeypatch.setattr(twin, "PLANS_MAX", 3)
    monkeypatch.setattr(twin, "available_tables", lambda: {"kpi_site"})
    known = {"fixes": [{"blocked": False}]}
    monkeypatch.setattr(twin, "_plan", lambda s: {"site": s, **(known if s.startswith("Z") else {"fixes": [{"blocked": True}]})})
    for s in ["NOPE1", "NOPE2"]:
        twin.plan(s)
    assert twin._PLANS == {}
    for s in ["Z1", "Z2", "Z3", "Z4"]:
        twin.plan(s)
    assert list(twin._PLANS) == ["Z2", "Z3", "Z4"]


def test_agent_model_card_opens_only_known_cards(tmp_path, monkeypatch):
    # was: the name the LLM chose went into a file path, so '../secret' or an absolute path read any .json
    from backend.agent import data, tools
    cards = tmp_path / "models" / "cards"
    cards.mkdir(parents=True)
    (cards / "churn.json").write_text('{"gate": "pass"}')
    (tmp_path / "secret.json").write_text('{"key": "value"}')
    monkeypatch.setattr(data, "DATA", tmp_path)
    assert data.model_card("churn") == {"gate": "pass"}
    for name in ("../../secret", str(tmp_path / "secret"), "unknown"):
        assert data.model_card(name) is None
        assert "error" in tools.get_model_card(name)


SECRET = "arn:aws:iam::123456789012:user/demo cannot read /home/ubuntu/private.parquet"


def test_agent_tool_failure_does_not_show_the_exception_text(monkeypatch, caplog):
    # was: the trace shown in the chat panel carried str(exc), with server paths in it
    from backend.agent import tools

    def boom():
        raise FileNotFoundError(SECRET)

    monkeypatch.setitem(tools.TOOLS, "data_quality", (boom, "", {}))
    error = tools.call("data_quality", {})["error"]
    assert "data_quality" in error and SECRET not in error
    assert SECRET in caplog.text  # still there for whoever runs the server


def test_agent_model_failure_does_not_show_the_exception_text(client, monkeypatch, caplog):
    # was: the response carried the provider's own message, AWS account and ARN included
    from backend.agent import loop

    def boom():
        raise RuntimeError(SECRET)

    monkeypatch.setattr(loop, "provider", boom)
    r = client.post("/api/agent/chat", json={"question": "a question with no recording"})
    assert r.status_code == 200
    assert r.json()["error"] and SECRET not in r.text
    assert SECRET in caplog.text
