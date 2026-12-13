"""D2 + D7 + D8 (first half) · One pass per SmartCare user-plane file → small aggregates.

The disk cannot hold a slim copy of ~240 M sessions, so each file is read once and reduced to:

- ``up_counts``  customer × day × usage (data, video) : good / degraded / eligible counts per QoE
                 dimension (plan F1) + sessions per RAT (technology continuity is scored later,
                 once the customer's best RAT over the window is known);
- ``up_cells``   customer × day × cell : sessions (cells really used, plan Part C);
- ``up_device``  customer × device : sessions;
- ``up_access``  Maxbox only, box × day × hour : presence, distinct cells and RATs per day (access proxy).

References are frozen on the first file of each product (``qoe_refs``): median ``dl_thr_kbps``
of sessions ≥ 500 kB per RAT (mobile) and per offer (Maxbox), and the ``dl_delay_ms`` cut-offs
that give the same good / degraded / bad shares as round-trip time (latency fallback, plan F1).

Streaming columns are empty in the files, so video is a proxy: sessions of video apps with
``dl_traffic_kb ≥ 2000``. Every output carries ``product`` and ``day`` partitions.
"""

from __future__ import annotations

import sys
from pathlib import Path

from pipeline.common import paths
from pipeline.common.config import band_sql, thresholds
from pipeline.common.db import connect, step, write

VIDEO_APPS = ["YouTube", "TikTok", "Netflix", "Shahid", "Twitch", "Dailymotion", "Instagram", "Facebook_Video", "OSN", "Watchit"]
COLUMNS = {
    "start_time": "TIMESTAMP", "msisdn": "VARCHAR", "device_brand": "VARCHAR", "device_model": "VARCHAR",
    "device_os": "VARCHAR", "xdr_type": "VARCHAR", "app_name": "VARCHAR", "rat": "VARCHAR", "cell": "VARCHAR",
    "dl_traffic_kb": "DOUBLE", "dl_thr_kbps": "DOUBLE", "dl_packet_loss_pct": "DOUBLE", "dl_delay_ms": "DOUBLE",
    "dl_rtt_us": "DOUBLE", "dl_tcp_retrans_pct": "DOUBLE",
}
OUT = paths.SLIM / "up_agg"


def files(product: str) -> list[Path]:
    return sorted((paths.RAW_LOT / "smartcare_userplane" / product).glob(f"up_{product}_*.csv.gz"))


def source(f: Path) -> str:
    """The CSV as a relation: only the needed columns are typed and kept (the file has 55)."""
    return (f"(SELECT {', '.join(f'"{c}"' for c in COLUMNS)} FROM read_csv('{f}', header = true, auto_detect = true, "
            f"sample_size = 20000, types = {{{', '.join(f"'{c}': '{t}'" for c, t in COLUMNS.items())}}}))")


SAMPLE_ROWS = 3_000_000  # Maxbox files hold ~40 M sessions: references come from a reservoir sample


def build_refs(con, product: str) -> None:
    ref_path = paths.slim(f"qoe_refs_{product}")
    if ref_path.exists():
        return
    cfg = thresholds()["qoe"]["data"]
    with step(f"frozen QoE references ({product}, {files(product)[0].name}, sample of {SAMPLE_ROWS:,d} sessions)"):
        con.execute(f"CREATE OR REPLACE TEMP TABLE u AS SELECT * FROM {source(files(product)[0])} USING SAMPLE reservoir({SAMPLE_ROWS} ROWS) REPEATABLE (7)")
        key = "u.rat" if product == "mobile" else "coalesce(d.offer_name, 'unknown')"
        lat = cfg["latency_ms"]
        g, gd = con.execute(f"""SELECT count_if(dl_rtt_us / 1000 <= {lat['good']}) / count(*),
                                       count_if(dl_rtt_us / 1000 <= {lat['bad']}) / count(*)
                                FROM u WHERE dl_rtt_us IS NOT NULL""").fetchone()
        sk = key.replace("u.", "s.").replace("d.", "s.")
        write(con, f"""
            WITH s AS (SELECT u.*, d.offer_name FROM u LEFT JOIN read_parquet('{paths.mart('dim_customer')}') d USING (msisdn))
            SELECT 'throughput_median' AS ref, {sk} AS key, median(dl_thr_kbps) AS value, count(*) AS n
            FROM s WHERE dl_traffic_kb >= {cfg['throughput_min_kb']['value']} AND dl_thr_kbps > 0 GROUP BY 2
            UNION ALL
            SELECT 'delay_good_ms', 'all', quantile_cont(dl_delay_ms, {g:.6f}), count(*) FROM s WHERE dl_delay_ms IS NOT NULL
            UNION ALL
            SELECT 'delay_bad_ms', 'all', quantile_cont(dl_delay_ms, {gd:.6f}), count(*) FROM s WHERE dl_delay_ms IS NOT NULL""", ref_path)
        con.execute("DROP TABLE IF EXISTS u")
        print(con.execute(f"SELECT * FROM read_parquet('{ref_path}') ORDER BY ref, n DESC").df().head(12).to_string())


def process(con, product: str, f: Path) -> None:
    day = f.name.split("_")[-1].removesuffix(".csv.gz")
    done = OUT / "up_counts" / f"product={product}" / f"day={day}.parquet"
    marker = OUT / "_done" / f"{product}_{day}"
    if marker.exists():
        print(f"skip {f.name}")
        return
    q = thresholds()["qoe"]
    d, v = q["data"], q["video_proxy"]
    refs = paths.slim(f"qoe_refs_{product}")
    with step(f"userplane {f.name}"):
        ref_key = "u.rat" if product == "mobile" else "coalesce(dc.offer_name, 'unknown')"
        lat_ms = "u.dl_rtt_us / 1000"
        rel_good = f"coalesce(u.dl_packet_loss_pct, 0) <= {d['loss_pct']['good']} AND coalesce(u.dl_tcp_retrans_pct, 0) <= {d['retrans_pct']['good']}"
        rel_deg = f"coalesce(u.dl_packet_loss_pct, 0) <= {d['loss_pct']['bad']} AND coalesce(u.dl_tcp_retrans_pct, 0) <= {d['retrans_pct']['bad']}"
        rel_elig = "(u.dl_packet_loss_pct IS NOT NULL OR u.dl_tcp_retrans_pct IS NOT NULL)"
        video = "u.app_name IN (" + ", ".join(f"'{a}'" for a in VIDEO_APPS) + f") AND u.dl_traffic_kb >= {v['min_kb']['value']}"
        thr_data = band_sql("thr_ratio", d["throughput_ratio"])
        thr_video = band_sql("dl_thr_kbps", v["throughput_kbps"])
        min_kb = d["throughput_min_kb"]["value"]
        # One streaming pass: sessions are classified on the fly and reduced to customer × hour × cell × RAT ×
        # usage × device. Every later output is a sum over this grain, so the file is never held in full.
        con.execute(f"""
            CREATE OR REPLACE TEMP TABLE g AS
            WITH s AS (
                SELECT u.msisdn, u.cell, u.rat, u.device_brand, u.device_model, u.device_os, u.dl_traffic_kb, u.dl_thr_kbps,
                       CAST(u.start_time AS DATE) AS day_, hour(u.start_time) AS hour_,
                       u.dl_thr_kbps / nullif(r.value, 0) AS thr_ratio,
                       {band_sql(lat_ms, d['latency_ms'])} AS lat_cls,
                       CASE WHEN u.dl_delay_ms IS NULL THEN NULL WHEN u.dl_delay_ms <= dg.value THEN 1.0 WHEN u.dl_delay_ms <= db.value THEN 0.5 ELSE 0.0 END AS delay_cls,
                       CASE WHEN NOT {rel_elig} THEN NULL WHEN {rel_good} THEN 1.0 WHEN {rel_deg} THEN 0.5 ELSE 0.0 END AS rel_cls,
                       CASE WHEN {video} THEN 'video' ELSE 'data' END AS usage
                FROM {source(f)} u
                LEFT JOIN read_parquet('{paths.mart('dim_customer')}') dc USING (msisdn)
                LEFT JOIN (SELECT key, value FROM read_parquet('{refs}') WHERE ref = 'throughput_median') r ON r.key = {ref_key}
                CROSS JOIN (SELECT value FROM read_parquet('{refs}') WHERE ref = 'delay_good_ms') dg
                CROSS JOIN (SELECT value FROM read_parquet('{refs}') WHERE ref = 'delay_bad_ms') db
                WHERE u.xdr_type IS DISTINCT FROM 'VoIP'),
            c AS (SELECT *, CASE WHEN usage = 'video' THEN {thr_video} WHEN dl_traffic_kb >= {min_kb} THEN {thr_data} END AS thr_cls FROM s)
            SELECT msisdn, day_, hour_, cell, rat, usage, device_brand, device_model, device_os, count(*) AS sessions,
                   count_if(thr_cls = 1.0) AS thr_good, count_if(thr_cls = 0.5) AS thr_degraded, count(thr_cls) AS thr_eligible,
                   count_if(lat_cls = 1.0) AS lat_good, count_if(lat_cls = 0.5) AS lat_degraded, count(lat_cls) AS lat_eligible,
                   count_if(delay_cls = 1.0) AS delay_good, count_if(delay_cls = 0.5) AS delay_degraded, count(delay_cls) AS delay_eligible,
                   count_if(rel_cls = 1.0) AS rel_good, count_if(rel_cls = 0.5) AS rel_degraded, count(rel_cls) AS rel_eligible,
                   sum(dl_traffic_kb) AS dl_kb,
                   sum(dl_thr_kbps) FILTER (WHERE dl_traffic_kb >= {min_kb}) AS thr_sum,
                   count(dl_thr_kbps) FILTER (WHERE dl_traffic_kb >= {min_kb}) AS thr_n,
                   sum(thr_ratio) FILTER (WHERE dl_traffic_kb >= {min_kb}) AS ratio_sum
            FROM c GROUP BY ALL""")
        n, k = con.execute("SELECT sum(sessions), count(*) FROM g").fetchone()
        print(f"    {n:,d} sessions → {k:,d} grain rows")
        write(con, """
            SELECT msisdn, day_ AS day, usage, sum(sessions) AS sessions,
                   sum(thr_good) AS thr_good, sum(thr_degraded) AS thr_degraded, sum(thr_eligible) AS thr_eligible,
                   sum(lat_good) AS lat_good, sum(lat_degraded) AS lat_degraded, sum(lat_eligible) AS lat_eligible,
                   sum(delay_good) AS delay_good, sum(delay_degraded) AS delay_degraded, sum(delay_eligible) AS delay_eligible,
                   sum(rel_good) AS rel_good, sum(rel_degraded) AS rel_degraded, sum(rel_eligible) AS rel_eligible,
                   coalesce(sum(sessions) FILTER (WHERE rat = 'NR'), 0) AS n_nr, coalesce(sum(sessions) FILTER (WHERE rat = 'EUTRAN'), 0) AS n_eutran,
                   coalesce(sum(sessions) FILTER (WHERE rat = 'UTRAN'), 0) AS n_utran, coalesce(sum(sessions) FILTER (WHERE rat = 'GERAN'), 0) AS n_geran,
                   sum(dl_kb) AS dl_kb, sum(thr_sum) AS thr_sum, sum(thr_n) AS thr_n, sum(ratio_sum) AS ratio_sum
            FROM g GROUP BY 1, 2, 3""", done)
        write(con, "SELECT msisdn, day_ AS day, cell, sum(sessions) AS sessions FROM g WHERE cell IS NOT NULL GROUP BY 1, 2, 3",
              OUT / "up_cells" / f"product={product}" / f"day={day}.parquet")
        write(con, "SELECT msisdn, device_brand, device_model, device_os, sum(sessions) AS sessions FROM g GROUP BY 1, 2, 3, 4",
              OUT / "up_device" / f"product={product}" / f"day={day}.parquet")
        if product == "maxbox":
            write(con, """SELECT msisdn, day_ AS day, hour_ AS hour, sum(sessions) AS sessions,
                                 count(DISTINCT cell) AS cells, count(DISTINCT rat) AS rats FROM g GROUP BY 1, 2, 3""",
                  OUT / "up_access" / f"product={product}" / f"day={day}.parquet")
        con.execute("DROP TABLE IF EXISTS g")
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(f"{n}\n")  # written last: a crash mid-file leaves no marker


def main(products: list[str]) -> None:
    con = connect()
    for product in products:
        build_refs(con, product)
        for f in sorted(files(product), key=lambda p: p.stat().st_size):
            process(con, product, f)


if __name__ == "__main__":
    main(sys.argv[1:] or ["mobile", "maxbox"])
