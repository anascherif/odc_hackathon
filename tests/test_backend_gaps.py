"""The plan's remaining read endpoints (architecture section 5, tasks B2, B4, B5, B11), and real mode with tables
missing: every read endpoint must answer, not fail, while the AI track's marts are still arriving."""
import os
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]


def _a_site(client):
    return client.get("/api/priorities/sites?limit=1&actions=false").json()["rows"][0]["site_code"]


def test_site_panel_and_its_pseudonymised_customers(client):
    site = _a_site(client)
    p = client.get(f"/api/sites/{site}").json()
    assert p["name"] == site and p["customers"] >= 1 and p["why"]
    assert p == client.get(f"/api/zones/site/{site}").json()  # one panel, two paths
    c = client.get(f"/api/sites/{site}/customers").json()
    assert c["total"] == p["customers"]
    assert all(r["home_site"] == site for r in c["rows"])
    assert not any("msisdn" in r for r in c["rows"])
    assert client.get("/api/sites/NO_SUCH_SITE").status_code == 404
    assert client.get("/api/sites/sectors").status_code == 200  # the fixed path still wins over /sites/{code}


def test_compare_two_zones(client):
    g = [x["id"] for x in client.get("/api/meta").json()["governorates"][:2]]
    d = client.get(f"/api/compare?a=governorate:{g[0]}&b=governorate:{g[1]}").json()
    za = client.get(f"/api/zones/governorate/{g[0]}").json()
    assert d["a"]["share_below_65"] == za["share_below_65"]  # same formulas as the zone panel
    m = {r["metric"]: r for r in d["metrics"]}
    s = m["share_below_65"]
    assert s["gap"] == round(s["a"] - s["b"], 2)
    if s["gap"]:
        assert s["leader"] == ("b" if s["gap"] > 0 else "a")  # fewer customers below 65 is better
    nat = client.get(f"/api/compare?a=governorate:{g[0]}").json()  # b defaults to national
    assert nat["b"]["name"] == "National"
    assert nat["b"]["customers"] == client.get("/api/dashboard").json()["national"]["customers"]
    assert client.get("/api/compare?a=planet:1").status_code == 400
    assert client.get("/api/compare?a=governorate:NOPE").status_code == 404


def test_priority_customers_show_the_terms_of_the_rule(client):
    d = client.get("/api/priorities/customers?limit=20").json()
    p = [r["priority_tnd"] for r in d["rows"]]
    assert p == sorted(p, reverse=True)
    for r in d["rows"]:
        t = r["terms"]
        assert abs(t["value_12m"] * t["churn_p"] * (1 + t["gravity"]) - r["priority_tnd"]) <= 1  # rounding only


def test_top_sites_carry_the_twins_recommended_fix(client):
    d = client.get("/api/priorities/sites?limit=5").json()
    for r in d["rows"]:
        plan = client.get(f"/api/twin/{r['site_code']}").json()
        assert (r["action"] or {}).get("fix") == plan["recommended"]
    assert "action" not in client.get("/api/priorities/sites?limit=5&actions=false").json()["rows"][0]


def test_drift_per_site(client):
    d = client.get("/api/drift?limit=500").json()
    assert d["available"]
    assert len(d["rows"]) == min(d["summary"]["sites"], 500)
    for r in d["rows"]:
        assert r["abs_gap"] >= abs(r["gap"]) - 0.05
        assert r["alert"] == (r["severity"] is not None)
    g = [r["abs_gap"] for r in d["rows"]]
    assert g == sorted(g, reverse=True)


def test_drift_alert_rule(client, monkeypatch):
    """Synthetic gaps around the thresholds: 10 points or 15 % is an alert, twice either is critical."""
    from backend.deps import cursor
    from backend.services import drift
    cur = cursor()
    cur.execute("CREATE OR REPLACE TABLE t_drift (site_code VARCHAR, date TIMESTAMP, lead INTEGER, observed DOUBLE, p10 DOUBLE, p50 DOUBLE, p90 DOUBLE)")
    # mean |observed - p50| per site: A 2 (fine), B 11 (high), C 25 (critical), D 9 on p50 = 50 → 18 % (high)
    cur.execute("""INSERT INTO t_drift VALUES
        ('A', '2026-11-27', 1, 82, 75, 80, 85), ('B', '2026-11-27', 1, 69, 75, 80, 85),
        ('C', '2026-11-27', 1, 55, 75, 80, 85), ('D', '2026-11-27', 1, 41, 45, 50, 55)""")
    monkeypatch.setattr(drift, "TABLE", "t_drift")
    monkeypatch.setattr(drift, "available_tables", lambda: ["t_drift"])
    from backend.services.common import Filters
    try:
        rows = {r["site_code"]: r for r in drift.drift(Filters())["rows"]}
        assert rows["A"]["severity"] is None and not rows["A"]["alert"]
        assert rows["B"]["severity"] == "high"
        assert rows["C"]["severity"] == "critical"
        assert rows["D"]["severity"] == "high" and rows["D"]["pct_gap"] == 18.0
        assert rows["C"]["gap"] == -25.0  # observed below the forecast: the site did worse
        only = drift.drift(Filters(), alerts_only=True)["rows"]
        assert {r["site_code"] for r in only} == {"B", "C", "D"}
    finally:
        cur.execute("DROP TABLE t_drift")


READ_PATHS = ["/api/health", "/api/meta", "/api/dashboard", "/api/sites/sectors", "/api/sites/{site}",
              "/api/sites/{site}/customers", "/api/compare?a=governorate:{gov}", "/api/drift", "/api/predictive",
              "/api/timeline", "/api/proof/mean_score", "/api/zones", "/api/zones?level=site", "/api/zones/governorate/{gov}",
              "/api/zones/site/{site}", "/api/customers", "/api/customers/{ref}", "/api/priorities/sites",
              "/api/priorities/customers", "/api/quadrant", "/api/insights/complaints", "/api/fixes", "/api/quality",
              "/api/formulas", "/api/models", "/api/twin/{site}"]

SWEEP = """
import sys
from fastapi.testclient import TestClient
from backend.main import app
c = TestClient(app)
row = c.get("/api/customers?limit=1").json()["rows"][0]
gov = c.get("/api/meta").json()["governorates"][0]["id"]
bad = []
for p in sys.argv[1:]:
    p = p.format(site=row["home_site"], ref=row["customer_ref"], gov=gov)
    try:
        r = c.get(p)
        if r.status_code != 200:
            bad.append(f"{r.status_code} {p}")
    except Exception as e:
        bad.append(f"{type(e).__name__} {p}: {str(e)[:120]}")
h = c.get("/api/health").json()
assert "complaints" not in h["tables"] and "kpi_site" not in h["tables"], h["tables"]
assert c.get("/api/twin/" + row["home_site"]).json()["available"] is False
assert c.get("/api/insights/complaints").json()["contacts_available"] is False
print("\\n".join(bad) or "ALL OK")
"""


def test_real_mode_with_only_the_core_marts_answers_every_read_endpoint(tmp_path):
    """Real mode, only customer_scores and dim_site (real column names): no 500, missing tables reported."""
    m = ROOT / "data" / "mock"
    duckdb.sql(f"""COPY (SELECT msisdn, customer_ref, product, home_site AS site_code, offer_name, life_time, qos, qoe,
              behaviour, state, global, value_month, complaints_3m AS contacts_3, is_new::INT AS is_new, qoe_voice,
              qoe_data, qoe_video, qoe_access, NULL::VARCHAR AS grid_label
              FROM '{m}/customer_scores.parquet') TO '{tmp_path}/customer_scores.parquet'""")
    duckdb.sql(f"""COPY (SELECT site_code, gouvernorat AS gov_name, gov_id, ville AS deleg_name, deleg_id,
              latitude AS map_lat, latitude, longitude AS map_lon, longitude, '4G' AS technos
              FROM '{m}/dim_site.parquet') TO '{tmp_path}/dim_site.parquet'""")
    env = {**os.environ, "DATA_MODE": "real", "NV_DATA_DIR": str(tmp_path), "PYTHONPATH": str(ROOT)}
    out = subprocess.run([sys.executable, "-c", SWEEP, *READ_PATHS], env=env, cwd=ROOT,
                         capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.strip().splitlines()[-1] == "ALL OK", out.stdout


def test_twin_prefers_the_cheaper_of_two_equally_helpful_fixes(client):
    """When no fix lifts half the customers, a fix that helps as many for less must win over network health alone."""
    from simulation import twin
    for r in client.get("/api/priorities/sites", params={"limit": 20}).json()["rows"]:
        plan = twin.plan(r["site_code"])
        ok = [f for f in plan["fixes"] if not f["blocked"]]
        if not plan["recommended"] or not ok:
            continue
        best = next(f for f in ok if f["fix"]["id"] == plan["recommended"])
        same = [f for f in ok if f["customers"]["helped"]["mid"] == best["customers"]["helped"]["mid"]
                and f["customers"].get("improved", {}).get("mid", 0) == best["customers"].get("improved", {}).get("mid", 0)]
        if best["customers"]["helped"]["mid"] < 0.5 * best["customers"]["network_below_65"]:
            assert best["cost_tnd"] == min(f["cost_tnd"] for f in same), r["site_code"]
        act = r["action"]
        if act and act.get("fix"):
            assert act["cost_tnd"] == best["cost_tnd"] and act["helped"] == best["customers"]["helped"]["mid"]
