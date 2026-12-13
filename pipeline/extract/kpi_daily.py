"""D4 · Daily KPIs of the four technologies → data/slim/kpi_daily/techno=<t>.parquet.

Keeps the KPIs of plan Part F2 plus a traffic measure used as the cell weight, and attaches
the site: ``inventaire_cellules.cell_name`` first, else the first 8 characters of a standard
cell name (``Z02_0003_C01_309_f1`` → ``Z02_0003``). The KPI files' ``site``/``nodeb``/
``enodeb``/``gnodeb`` columns hold node names, not site codes (plan Part C), and are not used.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.db import connect, step, write

TECHNOS = {
    "2g": {"traffic": "speech_traffic_erl",
           "kpis": ["integrity_pct", "cssr_speech_pct", "tch_blocking_pct", "drop_rate_speech_pct", "ho_sr_pct"]},
    "3g": {"traffic": "data_volume_dlul",
           "kpis": ["integrity_pct", "radio_congestion_pct", "code_congestion_pct", "hsdpa_user_thr_kbps", "avg_hsdpa_users"]},
    "4g": {"traffic": "dl_volume_gb",
           "kpis": ["integrity_pct", "cssr_pct", "dl_prb_load_pct", "dl_user_thr_mbps", "avg_cqi", "drop_rate_pct",
                    "intra_ho_sr_pct", "avg_rrc_users", "dl_radio_delay_ms"]},
    "5g": {"traffic": "dl_volume_gb",
           "kpis": ["integrity_pct", "sgnb_add_sr_pct", "dl_prb_load_pct", "dl_user_thr_kbps", "avg_cqi",
                    "drb_drop_rate_pct", "avg_nsa_users"]},
}


def main() -> dict[str, int]:
    con = connect()
    out = {}
    for t, spec in TECHNOS.items():
        src = paths.RAW_LOT / "kpi_radio" / f"kpi_radio_{t}_daily.csv"
        cols = ", ".join(f"k.{c}" for c in spec["kpis"])
        with step(f"slim/kpi_daily/{t}"):
            out[t] = write(con, f"""
                SELECT CAST(k.date AS DATE) AS date, k.cell, '{t}' AS techno,
                       coalesce(c.site_code, CASE WHEN regexp_matches(k.cell, '^Z[0-9]{{2}}_[0-9]{{4}}') THEN left(k.cell, 8) END) AS site_code,
                       CASE WHEN c.site_code IS NOT NULL THEN 'inventory' WHEN regexp_matches(k.cell, '^Z[0-9]{{2}}_[0-9]{{4}}') THEN 'name_prefix' ELSE 'unmatched' END AS site_match,
                       coalesce(k.{spec['traffic']}, 0) AS traffic, {cols}
                FROM read_csv_auto('{src}', sample_size = 100000) k
                LEFT JOIN read_parquet('{paths.mart('dim_cell')}') c ON c.cell_name = k.cell""",
                paths.SLIM / "kpi_daily" / f"techno={t}" / "part.parquet")
            print(f"    {out[t]:>12,d} rows")
    print(con.execute(f"""SELECT techno, min(date), max(date), count(DISTINCT date) AS days,
            datediff('day', min(date), max(date)) + 1 AS span, count(DISTINCT cell) AS cells,
            round(count_if(site_match = 'inventory') / count(*), 4) AS inv, round(count_if(site_match = 'unmatched') / count(*), 4) AS unmatched
        FROM read_parquet('{paths.SLIM}/kpi_daily/*/*.parquet', hive_partitioning = true) GROUP BY 1 ORDER BY 1""").df().to_string())
    return out


if __name__ == "__main__":
    main()
