"""Settings, the read-only DuckDB view over the Parquet tables, and config files."""
import logging
import os
import threading
from functools import lru_cache
from pathlib import Path

import duckdb
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
log = logging.getLogger("netvision")

DATA_MODE = os.getenv("DATA_MODE", "mock")  # mock | real
# NV_DATA_DIR: another folder of tables (the tests point real mode at a partial set with it)
DATA_DIR = Path(os.getenv("NV_DATA_DIR") or ROOT / "data" / ("marts" if DATA_MODE == "real" else "mock"))
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://netvision:netvision@localhost:5434/netvision")
AUDIT_FILE = ROOT / "data" / "audit" / "audit.jsonl"

# Tables the app reads. Missing ones are reported by /api/health, not fatal.
TABLES = ["customer_scores", "dim_site", "kpi_site", "complaints", "timeline_national"]
# Real marts (docs/data_tables.md, ai branch) the real-mode adapter also exposes as m_<name>.
# QoE parameters (M3): what each usage score is made of, 0 to 100
QOE_DIMS = ["data_throughput", "data_latency", "data_reliability", "data_continuity", "video_throughput", "video_no_stall",
            "voice_setup", "voice_delay", "voice_no_drop", "access_availability", "access_stability"]
REAL_EXTRA = ["priority_sites", "site_quadrant", "silent_sufferers", "complaint_check", "device_effects",
              "qos_site_week", "qos_site_day", "churn_scores", "forecast_site_day", "quality_report",
              "complaint_flags", "complaint_kpi_month", "event_effects", "trajectories", "bad_starts", "timeline_national", "cx_kpi_pred",
              "inv_cells", "incidents", "incidents_sites", "forecast_backtest_site", "behaviour_month", "segment_risk"]

_con = None
_lock = threading.Lock()
_present = set()

OWNER_ACTION = """
    CASE t.verdict WHEN 'network' THEN 'Radio team' WHEN 'device' THEN 'Commercial'
                   WHEN 'customer_side' THEN 'Customer care' END AS owner,
    CASE t.verdict WHEN 'network' THEN 'Curative fix on the site (simulate in the twin)'
                   WHEN 'device' THEN 'Device or box replacement offer'
                   WHEN 'customer_side' THEN 'Call back with an adapted plan or top-up'
                   WHEN 'undetermined' THEN 'None proposed: not enough data' END AS action"""


def _has_col(src, col, con):
    return col in [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()]


NEW_LEVELS = ("imada_id", "imada_name", "region_id", "region_name", "district_id", "district_name")


def _as_table(con, name):
    """The mock reads parquet through views; the placement below needs tables it can update."""
    if con.execute("SELECT count(*) FROM duckdb_views() WHERE view_name = ?", [name]).fetchone()[0]:
        con.execute(f"CREATE TABLE _{name} AS SELECT * FROM {name}")
        con.execute(f"DROP VIEW {name}")
        con.execute(f"ALTER TABLE _{name} RENAME TO {name}")


def _place_sites(con, real):
    """Every site in the imada drawn around it, which gives its delegation, governorate, economic region and
    district (Map Tunisia, 2024 census). Real data also takes the delegation and governorate from there (the
    marts carry 2014 delegations); the mock keeps its own so the tests' fixtures stay put."""
    from .services.geo_assign import governorate_levels, place_sites
    if "dim_site" not in _present:
        return
    for t in ("dim_site", "customer_scores"):
        if t in _present:
            _as_table(con, t)
    for t in ("dim_site", "customer_scores"):
        if t in _present:
            for c in NEW_LEVELS:
                con.execute(f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS {c} VARCHAR")
    rows = con.execute("SELECT site_code, longitude, latitude FROM dim_site WHERE latitude IS NOT NULL").fetchall()
    found = place_sites(rows)
    gov_names = dict(con.execute("SELECT gov_id, any_value(gouvernorat) FROM dim_site WHERE gov_id IS NOT NULL GROUP BY 1").fetchall())
    con.execute("""CREATE TEMP TABLE _place (site_code VARCHAR, imada_id VARCHAR, imada_name VARCHAR, deleg_id VARCHAR,
                   ville VARCHAR, gov_id VARCHAR, gouvernorat VARCHAR, region_id VARCHAR, region_name VARCHAR,
                   district_id VARCHAR, district_name VARCHAR)""")
    con.executemany("INSERT INTO _place VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        (code, p["imada_id"], p["imada_name"], p["deleg_id"], p["deleg_name"], p["gov_id"],
         gov_names.get(p["gov_id"], p["gov_name"]), p["region_id"], p["region_name"], p["district_id"], p["district_name"])
        for code, p in found.items()])
    moved = con.execute("""SELECT count(*) FROM dim_site d JOIN _place n USING (site_code)
                           WHERE d.deleg_id IS DISTINCT FROM n.deleg_id""").fetchone()[0]
    sets = ["imada_id = n.imada_id", "imada_name = n.imada_name"]
    if real:
        sets += ["deleg_id = n.deleg_id", "ville = n.ville", "gov_id = n.gov_id", "gouvernorat = n.gouvernorat"]
    con.execute(f"UPDATE dim_site SET {', '.join(sets)} FROM _place n WHERE dim_site.site_code = n.site_code")
    con.execute("DROP TABLE _place")
    # region and district follow the governorate (also for the sites with no coordinates)
    levels = governorate_levels()
    con.execute("CREATE TEMP TABLE _gov (gov_id VARCHAR, region_id VARCHAR, region_name VARCHAR, district_id VARCHAR, district_name VARCHAR)")
    con.executemany("INSERT INTO _gov VALUES (?, ?, ?, ?, ?)", [
        (g, p.get("region_id"), p.get("region_name"), p.get("district_id"), p.get("district_name")) for g, p in levels.items()])
    con.execute("""UPDATE dim_site SET region_id = g.region_id, region_name = g.region_name,
                   district_id = g.district_id, district_name = g.district_name FROM _gov g WHERE dim_site.gov_id = g.gov_id""")
    con.execute("DROP TABLE _gov")
    if "customer_scores" in _present:
        cols = list(NEW_LEVELS) + (["deleg_id", "ville", "gov_id", "gouvernorat"] if real else [])
        con.execute(f"""UPDATE customer_scores SET {', '.join(f'{c} = d.{c}' for c in cols)}
                        FROM dim_site d WHERE customer_scores.home_site = d.site_code""")
    log.info("sites: %d of %d located sites placed in an imada, %d in another delegation than the data's",
             len(found), len(rows), moved)


def _real_views(con, d):
    """Build the views the API reads (same names and columns as the mock) from the real marts."""
    f = lambda t: f"read_parquet('{(d / f'{t}.parquet').as_posix()}')"
    has = lambda t: (d / f"{t}.parquet").exists()
    for t in REAL_EXTRA:
        if has(t):
            con.execute(f"CREATE VIEW m_{t} AS SELECT * FROM {f(t)}")
            _present.add(f"m_{t}")
    if has("dim_site"):
        con.execute(f"""CREATE TABLE dim_site AS
            SELECT site_code, gov_name AS gouvernorat, gov_id, deleg_name AS ville, deleg_id,
                   coalesce(map_lat, latitude) AS latitude, coalesce(map_lon, longitude) AS longitude, technos
            FROM {f('dim_site')}""")
        _present.add("dim_site")
    if has("customer_scores") and has("dim_site"):
        opt = lambda t, sql: sql if has(t) else ""
        con.execute(f"""CREATE TABLE customer_scores AS
            SELECT s.customer_ref, s.msisdn, s.product, s.site_code AS home_site,
                   d.gouvernorat, d.gov_id, d.ville, d.deleg_id,
                   s.offer_name, {'dev.device_model' if has('customer_device') else 'NULL::VARCHAR'} AS device_model,
                   s.life_time, s.qos, s.qoe, s.behaviour, s.state, s.global,
                   NULL::DOUBLE AS global_prev,
                   {'t.verdict' if has('triage') else 'NULL::VARCHAR'} AS verdict, {OWNER_ACTION if has('triage') else 'NULL::VARCHAR AS owner, NULL::VARCHAR AS action'},
                   {'p.churn_p' if has('priority_customers') else 'NULL::DOUBLE'} AS churn_p,
                   {'coalesce(p.value_month_tnd, s.value_month)' if has('priority_customers') else 's.value_month'} AS value_month,
                   {'p.priority_tnd' if has('priority_customers') else 'NULL::DOUBLE'} AS priority_tnd,
                   {'p.churn_reasons' if has('priority_customers') else 'NULL::VARCHAR'} AS churn_reasons,
                   {'p.value_is_assumed' if has('priority_customers') else 'NULL::INTEGER'} AS value_is_assumed,
                   {'cs.churn_rank_pct' if has('churn_scores') else 'NULL::DOUBLE'} AS churn_rank_pct,
                   {'(ss.msisdn IS NOT NULL)' if has('silent_sufferers') else 'FALSE'} AS is_silent,
                   {'sg.segment' if has('segment_risk') else 'NULL::VARCHAR'} AS segment,
                   {'coalesce(bs.bad_start = 1, FALSE)' if has('bad_starts') else '(s.is_new = 1 AND s.global < 65)'} AS bad_start,
                   {'tr.profile' if has('trajectories') else 'NULL::VARCHAR'} AS trajectory,
                   {'tr.break_month' if has('trajectories') else 'NULL::BIGINT'} AS break_month,
                   {'bs.reasons' if has('bad_starts') else 'NULL::VARCHAR'} AS bad_start_reasons,
                   s.contacts_3::BIGINT AS complaints_3m,
                   {'s.promise_gap' if _has_col(f('customer_scores'), 'promise_gap', con) else 'NULL::DOUBLE'} AS promise_gap,
                   (s.is_new = 1) AS is_new,
                   s.qoe_voice, s.qoe_data, s.qoe_video, s.qoe_access, s.grid_label AS grid_label_raw,
                   {', '.join((f's.{k}' if _has_col(f('customer_scores'), k, con) else f'NULL::DOUBLE AS {k}') for k in QOE_DIMS)}
            FROM {f('customer_scores')} s
            LEFT JOIN dim_site d ON d.site_code = s.site_code
            {opt('triage', f"LEFT JOIN {f('triage')} t ON t.msisdn = s.msisdn")}
            {opt('priority_customers', f"LEFT JOIN {f('priority_customers')} p ON p.msisdn = s.msisdn")}
            {opt('customer_device', f"LEFT JOIN {f('customer_device')} dev ON dev.msisdn = s.msisdn")}
            {opt('churn_scores', f"LEFT JOIN {f('churn_scores')} cs ON cs.msisdn = s.msisdn")}
            {opt('silent_sufferers', f"LEFT JOIN {f('silent_sufferers')} ss ON ss.msisdn = s.msisdn")}
            {opt('segment_risk', f"LEFT JOIN {f('segment_risk')} sg ON sg.msisdn = s.msisdn")}
            {opt('bad_starts', f"LEFT JOIN {f('bad_starts')} bs ON bs.msisdn = s.msisdn")}
            {opt('trajectories', f"LEFT JOIN {f('trajectories')} tr ON tr.msisdn = s.msisdn")}""")
        _present.add("customer_scores")
    if has("complaints"):  # D11: one row per contact, family and its source (organisers / model / CRM)
        con.execute(f"""CREATE TABLE complaints AS
            SELECT contact_id, msisdn, creation_date, typology,
                   CASE family WHEN 'technique' THEN 'technical' WHEN 'commerciale' THEN 'commercial'
                               WHEN 'resiliation' THEN 'termination' WHEN 'autre' THEN 'other' ELSE 'unclassified' END AS family,
                   family_source AS label_source,
                   CASE check_result WHEN 'confirmed by measurement' THEN 'confirmed' WHEN 'not confirmed' THEN 'not_confirmed'
                                     WHEN 'not measurable' THEN 'not_measurable' END AS confirmed
            FROM {f('complaints')}""")
        _present.add("complaints")
    elif has("complaints_meta"):
        chk = has("complaint_check")
        con.execute(f"""CREATE TABLE complaints AS
            SELECT k.contact_id, k.msisdn, k.creation_date,
                   CASE WHEN {'c.contact_id IS NOT NULL' if chk else 'FALSE'} OR k.type_reclamation = 'Réclamation technique' THEN 'technical'
                        WHEN k.type_reclamation = 'Réclamation commerciale' THEN 'commercial'
                        WHEN k.type_reclamation = 'Résiliation' THEN 'termination'
                        ELSE 'unclassified' END AS family,
                   CASE WHEN k.typologie IS NOT NULL THEN 'crm' {"WHEN c.family_source IS NOT NULL THEN c.family_source" if chk else ""} ELSE NULL END AS label_source,
                   {"CASE c.check_result WHEN 'confirmed by measurement' THEN 'confirmed' WHEN 'not confirmed' THEN 'not_confirmed' WHEN 'not measurable' THEN 'not_measurable' END" if chk else 'NULL'} AS confirmed
            FROM {f('complaints_meta')} k {f"LEFT JOIN {f('complaint_check')} c ON c.contact_id = k.contact_id" if chk else ''}""")
        _present.add("complaints")
    if has("kpi_site"):
        con.execute(f"""CREATE VIEW kpi_site AS
            SELECT k.* EXCLUDE (bande, tilt), TRY_CAST(k.bande AS INTEGER) AS band,
                   {'t.tilt' if has('inv_cells') else 'k.tilt'} AS tilt
            FROM {f('kpi_site')} k
            {f"LEFT JOIN (SELECT site_code, round(avg(tilt_elec))::BIGINT AS tilt FROM {f('inv_cells')} WHERE techno = '4G' GROUP BY 1) t USING (site_code)" if has('inv_cells') else ''}
            WHERE k.prb_load IS NOT NULL""")
        _present.add("kpi_site")
    if has("timeline_national"):  # D16: daily national network score, events and forecast, read weekly
        con.execute(f"""CREATE VIEW timeline_national AS
            SELECT date_trunc('week', date)::DATE AS week, 'all' AS product, round(avg(qos), 1) AS mean_score,
                   round(avg(share_sites_below_65), 1) AS share_below_65, max(sites) AS measured, NULL AS event
            FROM {f('timeline_national')} WHERE NOT is_forecast GROUP BY 1""")
        _present.add("timeline_national")
    elif has("qos_site_week"):
        # The year in real data is the network: customer QoE exists only for the SmartCare window.
        # mean_score = mean weekly site network score; share_below_65 = % of sites under 80 that week.
        con.execute(f"""CREATE VIEW timeline_national AS
            SELECT week, 'all' AS product, round(avg(qos), 1) AS mean_score,
                   round(100.0 * avg((qos < 80)::INT), 1) AS share_below_65, count(*) AS measured, NULL AS event
            FROM {f('qos_site_week')} GROUP BY week""")
        _present.add("timeline_national")


# Optional tables some queries join: when one is missing, an empty table with its columns stands in, so a page
# shows "none" instead of failing. They stay out of _present: /api/health still lists them as missing.
PLACEHOLDERS = {
    "complaints": "contact_id VARCHAR, msisdn VARCHAR, creation_date TIMESTAMP, typology VARCHAR, family VARCHAR, "
                  "label_source VARCHAR, confirmed VARCHAR",
    "kpi_site": "site_code VARCHAR, prb_load DOUBLE, cqi DOUBLE, throughput_kbps DOUBLE, active_users DOUBLE, "
                "band INTEGER, tilt BIGINT",
}


def _serve_imadas(con):
    """imada_served: for every imada with no measured customer of its own (no site inside, or none measured),
    the up-to-3 nearest sites within 15 km that have measured customers. The map then reads such an imada from
    the customers of the sites that cover it, and says so; beyond 15 km it stays 'not evaluated' (no coverage)."""
    from .services.geo_assign import all_imadas, served_by
    con.execute("""CREATE TABLE IF NOT EXISTS imada_served (served_imada VARCHAR, served_name VARCHAR, served_deleg VARCHAR,
                   served_deleg_name VARCHAR, served_gov_name VARCHAR, served_site VARCHAR, served_km DOUBLE, served_rank INTEGER)""")
    if "customer_scores" not in _present or "dim_site" not in _present:
        return
    measured = {r[0] for r in con.execute("""SELECT imada_id FROM customer_scores WHERE state = 'measured' AND imada_id IS NOT NULL
                                              GROUP BY 1""").fetchall()}
    empty = [i for i in all_imadas() if i not in measured]
    sites = con.execute("""SELECT d.site_code, d.longitude, d.latitude FROM dim_site d
                           WHERE d.latitude IS NOT NULL AND d.site_code IN
                                 (SELECT home_site FROM customer_scores WHERE state = 'measured' GROUP BY 1)""").fetchall()
    found = served_by(empty, sites)
    rows = [(iid, v["props"]["imada_name"], v["props"]["deleg_id"], v["props"]["deleg_name"], v["props"]["gov_name"], code, km, n)
            for iid, v in found.items() for n, (code, km) in enumerate(v["sites"], 1)]
    if rows:
        con.executemany("INSERT INTO imada_served VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
    log.info("imadas: %d with measured customers, %d filled from nearby sites, %d with no site within 15 km",
             len(measured), len({r[0] for r in rows}), len(empty) - len({r[0] for r in rows}))


def _placeholders(con):
    for t, cols in PLACEHOLDERS.items():
        if t not in _present:
            con.execute(f"CREATE TABLE {t} ({cols})")
            log.warning("%s is missing: an empty stand-in is used (pages show none, /api/health lists it)", t)


def _connect():
    con = duckdb.connect()
    if DATA_MODE == "real":
        _real_views(con, DATA_DIR)
        _place_sites(con, real=True)
        _serve_imadas(con)
        _placeholders(con)
        return con
    for t in TABLES:
        f = DATA_DIR / f"{t}.parquet"
        if f.exists():
            sql = f"SELECT * FROM read_parquet('{f.as_posix()}')"
            if t == "complaints":  # mock contacts carry no CRM typology
                sql = f"SELECT *, NULL::VARCHAR AS typology FROM read_parquet('{f.as_posix()}')"
            if t == "customer_scores":  # the agent's filters, computed on the mock rows
                sql = f"""SELECT *, NULL::VARCHAR AS segment, (is_new AND global < 65) AS bad_start,
                                NULL::VARCHAR AS trajectory, NULL::BIGINT AS break_month, NULL::VARCHAR AS bad_start_reasons, percent_rank() OVER (ORDER BY churn_p) AS churn_rank_pct,
                                (qoe < 65 AND complaints_3m = 0 AND churn_p >= quantile_cont(churn_p, 2/3) OVER ()) AS is_silent
                         FROM read_parquet('{f.as_posix()}')"""
            con.execute(f"CREATE VIEW {t} AS {sql}")
            _present.add(t)
    f = DATA_DIR / "forecast_backtest.parquet"
    if f.exists():  # M8 test weeks in the mock's older shape, read as the real forecast_backtest_site
        con.execute(f"""CREATE VIEW m_forecast_backtest_site AS
            SELECT site_code, date, NULL::INTEGER AS lead, observed, p10, predicted AS p50, p90
            FROM read_parquet('{f.as_posix()}')""")
        _present.add("m_forecast_backtest_site")
    _place_sites(con, real=False)
    _serve_imadas(con)
    _placeholders(con)
    return con


def cursor():
    """One cursor per request: DuckDB connections are not shared across threads."""
    global _con
    with _lock:
        if _con is None:
            _con = _connect()
        return _con.cursor()


def available_tables():
    cursor()  # make sure the views exist
    return [t for t in TABLES if t in _present] + sorted(t for t in _present if t.startswith("m_"))


def query(sql, params=None):
    """Run SQL and return a list of dicts."""
    cur = cursor()
    res = cur.execute(sql, params or [])
    cols = [d[0] for d in res.description]
    return [dict(zip(cols, row)) for row in res.fetchall()]


def query_one(sql, params=None):
    rows = query(sql, params)
    return rows[0] if rows else None


@lru_cache
def config(name):
    return yaml.safe_load((ROOT / "config" / f"{name}.yaml").read_text(encoding="utf-8"))
