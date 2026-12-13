"""Test data: a small, consistent slice of the real marts (one governorate), built at test time.

Nothing is committed: the slice is written to a temporary folder from ``data/marts``. Customer
tables keep the customers attached to the governorate's sites; network tables keep its sites;
zone tables keep the national row and the governorate's zones. Tests skip when the marts are absent.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

CUSTOMER_TABLES = ["customer_scores", "triage", "complaint_check", "customer_priority", "customer_cells", "customer_history", "behaviour_month", "complaints"]
SITE_TABLES = ["dim_site", "dim_cell", "qos_site_day", "qos_site_week", "priority_sites", "site_kpis_30d"]
ZONE_TABLES = ["agg_zone_month", "agg_zone_qos"]
COPY_TABLES = ["customer_cells_stats"]


def build(marts: Path, out: Path, gov_id: str = "TN61") -> Path:
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET memory_limit = '600MB'")
    src = lambda t: f"read_parquet('{marts / (t + '.parquet')}')"  # noqa: E731
    con.execute(f"CREATE TEMP TABLE sites AS SELECT site_code, deleg_id FROM {src('dim_site')} WHERE gov_id = '{gov_id}'")
    con.execute(f"CREATE TEMP TABLE cust AS SELECT msisdn FROM {src('customer_scores')} WHERE site_code IN (SELECT site_code FROM sites)")
    for t in CUSTOMER_TABLES:
        if (marts / f"{t}.parquet").exists():
            con.execute(f"COPY (SELECT * FROM {src(t)} WHERE msisdn IN (SELECT msisdn FROM cust)) TO '{out / (t + '.parquet')}' (FORMAT parquet)")
    for t in SITE_TABLES:
        if (marts / f"{t}.parquet").exists():
            con.execute(f"COPY (SELECT * FROM {src(t)} WHERE site_code IN (SELECT site_code FROM sites)) TO '{out / (t + '.parquet')}' (FORMAT parquet)")
    for t in ZONE_TABLES:
        if (marts / f"{t}.parquet").exists():
            con.execute(f"""COPY (SELECT * FROM {src(t)} WHERE level = 'national' OR (level = 'governorate' AND zone_id = '{gov_id}')
                            OR (level = 'delegation' AND zone_id IN (SELECT deleg_id FROM sites)) OR (level = 'site' AND zone_id IN (SELECT site_code FROM sites)))
                            TO '{out / (t + '.parquet')}' (FORMAT parquet)""")
    for t in COPY_TABLES:
        if (marts / f"{t}.parquet").exists():
            con.execute(f"COPY (SELECT * FROM {src(t)}) TO '{out / (t + '.parquet')}' (FORMAT parquet)")
    return out


if __name__ == "__main__":
    # A small data/mock folder (one governorate of the real marts) for DATA_MODE=mock.
    import sys

    repo = Path(__file__).resolve().parents[2]
    print(build(repo / "data" / "marts", repo / "data" / "mock", sys.argv[1] if len(sys.argv) > 1 else "TN61"))
