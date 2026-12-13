"""Read API on the mock tables: shapes, filters, and the brief's rules (grid, 65 threshold, n.e. never averaged)."""
import pytest

GRID_MIN = {"Very good": 90, "Satisfactory": 80, "Degraded": 65, "Strongly degraded": 50, "Critical": 0}


def test_health(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["data_mode"] == "mock"
    assert "customer_scores" in h["tables"]


def test_meta(client):
    m = client.get("/api/meta").json()
    assert {p["id"] for p in m["products"]} == {"mobile", "maxbox"}
    assert m["governorates"] and all({"id", "name"} <= set(g) for g in m["governorates"])
    assert len(m["presets"]) == 5


def test_dashboard_national_and_tiles(client):
    d = client.get("/api/dashboard").json()
    n = d["national"]
    assert 0 <= n["below_65"] <= n["measured"] <= n["customers"]
    assert {t["key"] for t in d["tiles"]} == {"global", "qoe", "qos", "behaviour"}
    for t in d["tiles"]:
        assert 0 <= t["score"] <= 100
        assert t["score"] >= GRID_MIN[t["grid_label"]]
    assert sum(v["n"] for v in d["verdicts"]) == n["below_65"]


def test_dashboard_filter_narrows(client):
    all_ = client.get("/api/dashboard").json()["national"]["customers"]
    mobile = client.get("/api/dashboard", params={"product": "mobile"}).json()["national"]["customers"]
    maxbox = client.get("/api/dashboard", params={"product": "maxbox"}).json()["national"]["customers"]
    assert mobile + maxbox == all_ and 0 < mobile < all_


@pytest.mark.parametrize("level", ["governorate", "delegation", "site"])
def test_zone_levels(client, level):
    rows = client.get("/api/zones", params={"level": level}).json()["rows"]
    assert rows
    for r in rows:
        if r["measured"]:
            assert 0 <= r["share_below_65"] <= 100
        assert r["bucket"] in {"lt10", "10to20", "20to35", "ge35", "not_evaluated"}


def test_zone_bad_level(client):
    assert client.get("/api/zones", params={"level": "planet"}).status_code == 400


def test_zone_drilldown(client):
    gov = client.get("/api/zones", params={"level": "governorate"}).json()["rows"][0]
    panel = client.get(f"/api/zones/governorate/{gov['id']}").json()
    assert panel["name"] == gov["name"]
    dels = client.get("/api/zones", params={"level": "delegation", "gov": gov["id"]}).json()["rows"]
    assert dels and sum(d["customers"] for d in dels) == panel["customers"]


def test_unknown_zone_is_404(client):
    assert client.get("/api/zones/governorate/TN99").status_code == 404


def test_customers_sorted_and_paged(client):
    page = client.get("/api/customers", params={"sort": "priority", "limit": 20}).json()
    p = [r["priority_tnd"] for r in page["rows"] if r["priority_tnd"] is not None]
    assert p == sorted(p, reverse=True)
    assert len(page["rows"]) <= 20 and page["total"] >= len(page["rows"])
    nxt = client.get("/api/customers", params={"sort": "priority", "limit": 20, "offset": 20}).json()
    assert not {r["customer_ref"] for r in page["rows"]} & {r["customer_ref"] for r in nxt["rows"]}


def test_customers_below_65(client):
    rows = client.get("/api/customers", params={"score_max": 65, "limit": 200}).json()["rows"]
    assert rows and all(r["global"] < 65 for r in rows)


def test_customer_list_never_shows_msisdn(client):
    rows = client.get("/api/customers", params={"limit": 5}).json()["rows"]
    assert rows and not any("msisdn" in r for r in rows)


@pytest.mark.parametrize("preset", ["high_value_device", "half_speed", "score_drop", "bad_start", "silent"])
def test_presets_run(client, preset):
    assert client.get("/api/customers", params={"preset": preset, "limit": 5}).status_code == 200


def test_customer_card(client):
    ref = client.get("/api/customers", params={"limit": 1}).json()["rows"][0]["customer_ref"]
    c = client.get(f"/api/customers/{ref}").json()
    assert c["customer_ref"] == ref
    assert [p["weight"] for p in c["parts"]] == [0.4, 0.2, 0.4]
    assert client.get("/api/customers/C-999999999").status_code == 404


def test_priorities_rank(client):
    by_p = client.get("/api/priorities/sites", params={"by": "p", "limit": 10}).json()["rows"]
    assert [r["p"] for r in by_p] == sorted((r["p"] for r in by_p), reverse=True)
    by_tnd = client.get("/api/priorities/sites", params={"by": "tnd", "limit": 10}).json()["rows"]
    assert [r["p_tnd"] for r in by_tnd] == sorted((r["p_tnd"] for r in by_tnd), reverse=True)


def test_quadrant_counts_match_points(client):
    q = client.get("/api/quadrant").json()
    assert sum(q["counts"].values()) == len(q["points"])


def test_complaints(client):
    c = client.get("/api/insights/complaints").json()
    assert c["by_family"] and c["monthly"]


@pytest.mark.parametrize("metric", ["mean_score", "below_65", "value_at_risk", "churn_expected", "not_evaluated", "qoe", "qos", "behaviour", "share_below_65"])
def test_proof_cards(client, metric):
    p = client.get(f"/api/proof/{metric}").json()
    assert p["formula"] and p["source"]


def test_unknown_proof_is_404(client):
    assert client.get("/api/proof/vibes").status_code == 404


def test_trust(client):
    assert client.get("/api/quality").status_code == 200
    f = client.get("/api/formulas").json()
    assert f["grid"]["levels"][0]["min"] == 90
    assert client.get("/api/fixes").json()


def test_timeline(client):
    rows = client.get("/api/timeline").json()["rows"]
    assert rows and all(0 <= r["mean_score"] <= 100 for r in rows)


def test_complaint_breakdowns_keep_a_stable_order(client):
    # was: no ORDER BY, so the bars swapped places between two loads of the same page
    d = client.get("/api/insights/complaints").json()
    order = {"confirmed": 0, "not_confirmed": 1}
    keys = [order.get(r["confirmed"], 2) for r in d["confirmed"]]
    assert keys == sorted(keys)
    assert [r["product"] for r in d["per_1000"]] == sorted((r["product"] for r in d["per_1000"]), reverse=True)
    for _ in range(3):
        assert client.get("/api/insights/complaints").json() == d


def test_customer_pages_neither_repeat_nor_skip(client):
    # was: ORDER BY value alone; customers with equal values could land on two pages, or on none
    for sort in ["priority", "score", "churn", "value"]:
        seen = []
        for page in range(4):
            seen += [r["customer_ref"] for r in client.get("/api/customers", params={"sort": sort, "limit": 50, "offset": 50 * page}).json()["rows"]]
        whole = [r["customer_ref"] for r in client.get("/api/customers", params={"sort": sort, "limit": 200}).json()["rows"]]
        assert seen == whole and len(set(seen)) == len(seen)


@pytest.mark.parametrize("path", ["/api/dashboard", "/api/zones", "/api/insights/complaints", "/api/quadrant", "/api/priorities/sites"])
def test_empty_selection_is_not_a_500(client, path):
    # was: 0/0 coverage became NaN, which JSON cannot carry: one governorate + one verdict gave a 500
    assert client.get(path, params={"gov": "NOPE", "verdict": "network"}).status_code == 200
def test_every_division_of_map_tunisia(client):
    """Regions (7), districts (5) and imadas come from the site's place on the map's own boundaries."""
    regions = client.get("/api/zones?level=region").json()["rows"]
    districts = client.get("/api/zones?level=district").json()["rows"]
    assert regions and len(regions) <= 7 and all(r["id"] and r["name"] for r in regions)
    assert districts and len(districts) <= 5 and all(r["id"].startswith("district-") for r in districts)
    deleg = client.get("/api/zones?level=delegation").json()["rows"][0]["id"]
    imadas = client.get(f"/api/zones?level=imada&deleg={deleg}").json()["rows"]
    if imadas:  # a mock delegation can fall outside the imadas drawn for it
        i = imadas[0]["id"]
        sites = client.get(f"/api/zones?level=site&imada={i}").json()["rows"]
        assert sites and sum(s["customers"] for s in sites) == imadas[0]["customers"]
        assert client.get(f"/api/zones/imada/{i}").status_code == 200


def test_irritant_counters_have_monthly_series_on_the_same_rules(client):
    d = client.get("/api/insights/complaints").json()
    for k in ("unhappy", "unresolved"):
        months = [r["month"] for r in d["series"][k]]
        assert months == sorted(months) and all(r["n"] > 0 for r in d["series"][k])
    # a customer counted as unresolved started a repeat in some month: the months cover every one of them
    assert sum(r["n"] for r in d["series"]["unresolved"]) >= d["unresolved"]
    assert "silent" not in d["series"] and "bad_starts" not in d["series"]  # snapshots: no invented history
