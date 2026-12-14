"""D8. QoE per customer, from session data (plan Part F1).

    python -m pipeline.scores.qoe counts          # one pass over the slim user plane and voice
    python -m pipeline.scores.qoe score [END]     # customer scores up to END (default: all days)

Stage `counts` writes, per customer and day:
    qoe_data_daily   one row per (customer, day, usage): good / degraded / eligible per dimension
    qoe_voice_daily  one row per (customer, day)
    qoe_refs         the frozen throughput references
Stage `score` turns counts into notes, usage scores and the customer QoE, for any period.

Note of an indicator = 100 x (good + 0.5 x degraded) / eligible. A dimension with nothing eligible
gives its weight to the others. A usage under the minimum evidence is "not evaluated".
"""
from __future__ import annotations

import sys
import time

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, write_log

RAT_RANK = "CASE rat WHEN 'NR' THEN 4 WHEN 'EUTRAN' THEN 3 WHEN 'UTRAN' THEN 2 WHEN 'GERAN' THEN 1 END"


def counts() -> None:
    T = thresholds()["qoe"]
    d, v = T["data"], T["video"]
    con = connect()
    t0 = time.time()
    up = f"read_parquet('{paths.SLIM}/up/*/*.parquet', hive_partitioning = true)"
    cust = paths.mart("dim_customer")
    kb = d["throughput"]["min_traffic_kb"]

    # frozen references: mobile = national median per technology; Maxbox = median per offer
    con.execute(f"""
      CREATE TEMP TABLE refs AS
      SELECT 'mobile' AS product, rat AS ref_key, median(dl_thr_kbps) AS ref_kbps, count(*) AS n
      FROM {up} WHERE product = 'mobile' AND dl_traffic_kb >= {kb} AND dl_thr_kbps IS NOT NULL GROUP BY rat
      UNION ALL
      SELECT 'maxbox', coalesce(c.offer_name, 'unknown offer'), median(u.dl_thr_kbps), count(*)
      FROM {up} u LEFT JOIN '{cust}' c USING (msisdn)
      WHERE u.product = 'maxbox' AND u.dl_traffic_kb >= {kb} AND u.dl_thr_kbps IS NOT NULL GROUP BY 2""")
    con.execute(f"COPY refs TO '{paths.mart('qoe_refs')}' (FORMAT parquet)")
    print("references:", con.execute("SELECT product, ref_key, round(ref_kbps), n FROM refs ORDER BY 1, 2").fetchall(), flush=True)

    # best technology each customer reached in the window (for the continuity dimension)
    con.execute(f"CREATE TEMP TABLE best AS SELECT msisdn, max({RAT_RANK}) AS best_rank FROM {up} GROUP BY 1")
    lat, rel = d["latency_rtt_ms"], d["reliability"]
    out = paths.mart("qoe_data_daily")
    con.execute(f"""
      COPY (
        WITH s AS (
          SELECT u.msisdn, u.product, u.start_time::DATE AS day,
                 CASE WHEN u.service_type = 'Video Streaming' THEN 'video' ELSE 'data' END AS usage,
                 u.dl_traffic_kb, u.dl_thr_kbps, u.dl_rtt_us / 1000.0 AS rtt_ms,
                 u.dl_packet_loss_pct AS loss, u.dl_tcp_retrans_pct AS retr, u.stall_count,
                 u.dl_thr_kbps / r.ref_kbps AS thr_ratio,
                 {RAT_RANK} AS rk, b.best_rank
          FROM {up} u
          LEFT JOIN '{cust}' c USING (msisdn)
          LEFT JOIN refs r ON r.product = u.product
               AND r.ref_key = CASE WHEN u.product = 'mobile' THEN u.rat ELSE coalesce(c.offer_name, 'unknown offer') END
          LEFT JOIN best b ON b.msisdn = u.msisdn
        )
        SELECT msisdn, product, day, usage,
          count(*) AS sessions, sum(dl_traffic_kb) AS dl_kb,
          -- throughput against the reference (data and Maxbox access)
          count(*) FILTER (dl_traffic_kb >= {kb} AND thr_ratio IS NOT NULL) AS thr_e,
          count(*) FILTER (dl_traffic_kb >= {kb} AND thr_ratio >= {d['throughput']['good_ratio']}) AS thr_g,
          count(*) FILTER (dl_traffic_kb >= {kb} AND thr_ratio >= {d['throughput']['degraded_ratio']} AND thr_ratio < {d['throughput']['good_ratio']}) AS thr_d,
          -- absolute throughput (video)
          count(*) FILTER (dl_traffic_kb >= {v['throughput_kbps']['min_traffic_kb']} AND dl_thr_kbps IS NOT NULL) AS vthr_e,
          count(*) FILTER (dl_traffic_kb >= {v['throughput_kbps']['min_traffic_kb']} AND dl_thr_kbps >= {v['throughput_kbps']['good']}) AS vthr_g,
          count(*) FILTER (dl_traffic_kb >= {v['throughput_kbps']['min_traffic_kb']} AND dl_thr_kbps >= {v['throughput_kbps']['degraded']} AND dl_thr_kbps < {v['throughput_kbps']['good']}) AS vthr_d,
          -- latency: round-trip time
          count(rtt_ms) AS lat_e,
          count(*) FILTER (rtt_ms <= {lat['good']}) AS lat_g,
          count(*) FILTER (rtt_ms > {lat['good']} AND rtt_ms <= {lat['degraded']}) AS lat_d,
          -- reliability: packet loss and retransmission (a missing one counts as passing)
          count(*) FILTER (loss IS NOT NULL OR retr IS NOT NULL) AS rel_e,
          count(*) FILTER ((loss IS NOT NULL OR retr IS NOT NULL) AND coalesce(loss, 0) <= {rel['loss_pct']['good']} AND coalesce(retr, 0) <= {rel['retrans_pct']['good']}) AS rel_g,
          count(*) FILTER ((loss IS NOT NULL OR retr IS NOT NULL) AND NOT (coalesce(loss, 0) <= {rel['loss_pct']['good']} AND coalesce(retr, 0) <= {rel['retrans_pct']['good']})
                           AND coalesce(loss, 0) <= {rel['loss_pct']['degraded']} AND coalesce(retr, 0) <= {rel['retrans_pct']['degraded']}) AS rel_d,
          -- technology continuity
          count(rk) AS con_e,
          count(*) FILTER (rk = best_rank) AS con_g,
          count(*) FILTER (rk = best_rank - 1) AS con_d,
          -- stalls (video)
          count(stall_count) AS stall_e,
          count(*) FILTER (stall_count <= {v['stalls']['good']}) AS stall_g,
          count(*) FILTER (stall_count > {v['stalls']['good']} AND stall_count <= {v['stalls']['degraded']}) AS stall_d
        FROM s GROUP BY 1, 2, 3, 4
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    n_data = con.execute(f"SELECT count(*), count(DISTINCT msisdn), min(day), max(day) FROM '{out}'").fetchone()
    print(f"qoe_data_daily rows={n_data[0]:,} customers={n_data[1]:,} {n_data[2]}..{n_data[3]} {time.time() - t0:,.0f}s", flush=True)

    # Maxbox access: per box and day, hours seen and cells used
    acc = paths.mart("qoe_access_daily")
    con.execute(f"""
      COPY (
        SELECT msisdn, start_time::DATE AS day, count(DISTINCT hour(start_time)) AS hours_seen,
               count(DISTINCT cell) AS cells, count(DISTINCT rat) AS rats, count(*) AS sessions
        FROM {up} WHERE product = 'maxbox' GROUP BY 1, 2
      ) TO '{acc}' (FORMAT parquet, COMPRESSION zstd)""")

    # cells really used (D7) and device per customer, from the same pass
    con.execute(f"""
      COPY (
        SELECT msisdn, product, cell, count(*) AS sessions, sum(dl_traffic_kb) AS dl_kb, count(DISTINCT start_time::DATE) AS days
        FROM {up} WHERE cell IS NOT NULL GROUP BY 1, 2, 3
      ) TO '{paths.mart('customer_cell_sessions')}' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"""
      COPY (
        SELECT msisdn, product, mode(device_brand) AS device_brand, mode(device_model) AS device_model,
               mode(device_os) AS device_os, count(DISTINCT device_model) AS device_models
        FROM {up} GROUP BY 1, 2
      ) TO '{paths.mart('customer_device')}' (FORMAT parquet, COMPRESSION zstd)""")

    vo = thresholds()["qoe"]["voice"]["delay_ms"]
    vout = paths.mart("qoe_voice_daily")
    con.execute(f"""
      COPY (
        SELECT msisdn, start_time::DATE AS day, count(*) AS calls,
          count(*) FILTER (cdr_status = 'normal' AND connection_status IN ('success', 'failure')) AS setup_e,
          count(*) FILTER (cdr_status = 'normal' AND connection_status = 'success') AS setup_g,
          count(*) FILTER (cdr_status = 'normal' AND alerting_time_ms IS NOT NULL) AS delay_e,
          count(*) FILTER (cdr_status = 'normal' AND alerting_time_ms <= {vo['good']}) AS delay_g,
          count(*) FILTER (cdr_status = 'normal' AND alerting_time_ms > {vo['good']} AND alerting_time_ms <= {vo['degraded']}) AS delay_d,
          count(*) FILTER (cdr_status = 'normal' AND connection_status = 'success') AS drop_e,
          count(*) FILTER (cdr_status = 'normal' AND connection_status = 'success' AND wireless_drop_time_ms IS NULL) AS drop_g
        FROM '{paths.SLIM}/voice.parquet' GROUP BY 1, 2
      ) TO '{vout}' (FORMAT parquet, COMPRESSION zstd)""")
    n_voice = con.execute(f"SELECT count(*), count(DISTINCT msisdn) FROM '{vout}'").fetchone()
    write_log("qoe_counts", {"data_rows": n_data[0], "data_customers": n_data[1], "first_day": n_data[2], "last_day": n_data[3],
                             "voice_rows": n_voice[0], "voice_customers": n_voice[1], "seconds": round(time.time() - t0, 1)})
    print(f"qoe_voice_daily rows={n_voice[0]:,} customers={n_voice[1]:,}  total {time.time() - t0:,.0f}s")


def cells() -> None:
    """Per cell and day: the same good / degraded / eligible counts, for the twin's KPI-to-QoE model."""
    T = thresholds()["qoe"]
    d = T["data"]
    con = connect()
    t0 = time.time()
    up = f"read_parquet('{paths.SLIM}/up/*/*.parquet', hive_partitioning = true)"
    kb = d["throughput"]["min_traffic_kb"]
    lat, rel = d["latency_rtt_ms"], d["reliability"]
    out = paths.mart("qoe_cell_daily")
    con.execute(f"""
      COPY (
        SELECT u.cell, u.start_time::DATE AS day, u.product, u.rat,
               count(*) AS sessions, count(DISTINCT u.msisdn) AS customers,
               count(*) FILTER (u.dl_traffic_kb >= {kb} AND r.ref_kbps IS NOT NULL AND u.dl_thr_kbps IS NOT NULL) AS thr_e,
               count(*) FILTER (u.dl_traffic_kb >= {kb} AND u.dl_thr_kbps / r.ref_kbps >= {d['throughput']['good_ratio']}) AS thr_g,
               count(*) FILTER (u.dl_traffic_kb >= {kb} AND u.dl_thr_kbps / r.ref_kbps >= {d['throughput']['degraded_ratio']} AND u.dl_thr_kbps / r.ref_kbps < {d['throughput']['good_ratio']}) AS thr_d,
               median(u.dl_thr_kbps) FILTER (u.dl_traffic_kb >= {kb}) AS thr_median_kbps,
               count(u.dl_rtt_us) AS lat_e,
               count(*) FILTER (u.dl_rtt_us / 1000.0 <= {lat['good']}) AS lat_g,
               count(*) FILTER (u.dl_rtt_us / 1000.0 > {lat['good']} AND u.dl_rtt_us / 1000.0 <= {lat['degraded']}) AS lat_d,
               count(*) FILTER (u.dl_packet_loss_pct IS NOT NULL OR u.dl_tcp_retrans_pct IS NOT NULL) AS rel_e,
               count(*) FILTER ((u.dl_packet_loss_pct IS NOT NULL OR u.dl_tcp_retrans_pct IS NOT NULL) AND coalesce(u.dl_packet_loss_pct, 0) <= {rel['loss_pct']['good']} AND coalesce(u.dl_tcp_retrans_pct, 0) <= {rel['retrans_pct']['good']}) AS rel_g,
               count(*) FILTER ((u.dl_packet_loss_pct IS NOT NULL OR u.dl_tcp_retrans_pct IS NOT NULL) AND NOT (coalesce(u.dl_packet_loss_pct, 0) <= {rel['loss_pct']['good']} AND coalesce(u.dl_tcp_retrans_pct, 0) <= {rel['retrans_pct']['good']})
                                AND coalesce(u.dl_packet_loss_pct, 0) <= {rel['loss_pct']['degraded']} AND coalesce(u.dl_tcp_retrans_pct, 0) <= {rel['retrans_pct']['degraded']}) AS rel_d
        FROM {up} u
        LEFT JOIN '{paths.mart('dim_customer')}' c USING (msisdn)
        LEFT JOIN '{paths.mart('qoe_refs')}' r ON r.product = u.product
             AND r.ref_key = CASE WHEN u.product = 'mobile' THEN u.rat ELSE coalesce(c.offer_name, 'unknown offer') END
        WHERE u.cell IS NOT NULL GROUP BY 1, 2, 3, 4
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    # sessions of each customer on each cell, by technology: the twin needs to know which sessions a 4G fix can reach
    con.execute(f"""
      COPY (
        SELECT msisdn, product, cell, rat, count(*) AS sessions
        FROM {up} WHERE cell IS NOT NULL AND service_type <> 'Video Streaming' GROUP BY 1, 2, 3, 4
      ) TO '{paths.mart('customer_cell_rat')}' (FORMAT parquet, COMPRESSION zstd)""")
    n = con.execute(f"SELECT count(*), count(DISTINCT cell), min(day), max(day) FROM '{out}'").fetchone()
    write_log("qoe_cells", {"rows": n[0], "cells": n[1], "first_day": n[2], "last_day": n[3], "seconds": round(time.time() - t0, 1)})
    print(f"qoe_cell_daily rows={n[0]:,} cells={n[1]:,} {n[2]}..{n[3]} {time.time() - t0:,.0f}s")


def promise() -> None:
    """Promise gap per customer: the median of (session throughput / reference) over the sessions that measure speed.

    Reference = national median of the technology (mobile) or median of the offer (Maxbox), frozen in qoe_refs.
    1.0 means "receives what customers on the same offer or technology typically receive"; 0.5 means half of it.
    The lot gives no sold speed per customer, so this is a gap to the typical delivery, not to a contract figure.
    """
    T = thresholds()["qoe"]["data"]["throughput"]
    con = connect()
    t0 = time.time()
    up = f"read_parquet('{paths.SLIM}/up/*/*.parquet', hive_partitioning = true)"
    out = paths.mart("customer_promise")
    con.execute(f"""
      COPY (
        SELECT u.msisdn, u.product, count(*) AS speed_sessions,
               -- exact medians: the approximate ones keep a large sketch per customer and ran out of memory
               median(u.dl_thr_kbps) AS median_kbps,
               avg(r.ref_kbps) AS reference_kbps,
               median(u.dl_thr_kbps / r.ref_kbps) AS promise_ratio
        FROM {up} u LEFT JOIN '{paths.mart('dim_customer')}' c USING (msisdn)
        LEFT JOIN '{paths.mart('qoe_refs')}' r ON r.product = u.product
             AND r.ref_key = CASE WHEN u.product = 'mobile' THEN u.rat ELSE coalesce(c.offer_name, 'unknown offer') END
        WHERE u.dl_traffic_kb >= {T['min_traffic_kb']} AND u.dl_thr_kbps IS NOT NULL AND r.ref_kbps IS NOT NULL
        GROUP BY 1, 2 HAVING count(*) >= 5
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    res = con.execute(f"""SELECT product, count(*), round(median(promise_ratio), 2), round(100 * avg((promise_ratio < 0.5)::INT), 1), round(100 * avg((promise_ratio < 0.8)::INT), 1)
                          FROM '{out}' GROUP BY 1 ORDER BY 1""").fetchall()
    write_log("qoe_promise", {"by_product": res, "seconds": round(time.time() - t0, 1)})
    print("promise gap (product, customers, median ratio, % under half, % under 80 %):", res, f"{time.time() - t0:,.0f}s")


def note(g: str, dgr: str, e: str) -> str:
    return f"100.0 * (sum({g}) + 0.5 * sum({dgr})) / nullif(sum({e}), 0)"


def weighted(parts: dict[str, str], weights: dict[str, float]) -> str:
    """Weighted mean of the notes that exist; a missing note gives its weight to the others."""
    num = " + ".join(f"coalesce({parts[k]} * {w}, 0)" for k, w in weights.items())
    den = " + ".join(f"(CASE WHEN {parts[k]} IS NOT NULL THEN {w} ELSE 0 END)" for k, w in weights.items())
    return f"({num}) / nullif({den}, 0)"


def score(end: str | None = None, name: str = "customer_qoe") -> None:
    T = thresholds()["qoe"]
    con = connect()
    t0 = time.time()
    where = f"WHERE day <= DATE '{end}'" if end else ""
    D, V, A, VO = T["data"]["weights"], T["video"]["weights"], T["access"]["weights"], T["voice"]["weights"]
    stab = T["access"]["stability_cells_per_day"]
    con.execute(f"""
      CREATE TEMP TABLE u AS
      SELECT msisdn, product, usage, sum(sessions) AS sessions, count(DISTINCT day) AS days,
             {note('thr_g', 'thr_d', 'thr_e')} AS n_thr, {note('vthr_g', 'vthr_d', 'vthr_e')} AS n_vthr,
             {note('lat_g', 'lat_d', 'lat_e')} AS n_lat, {note('rel_g', 'rel_d', 'rel_e')} AS n_rel,
             {note('con_g', 'con_d', 'con_e')} AS n_con, {note('stall_g', 'stall_d', 'stall_e')} AS n_stall,
             sum(thr_e) AS thr_e, sum(lat_e) AS lat_e, sum(rel_e) AS rel_e
      FROM '{paths.mart('qoe_data_daily')}' {where} GROUP BY 1, 2, 3""")
    data_score = weighted({"throughput": "n_thr", "latency": "n_lat", "reliability": "n_rel", "continuity": "n_con"}, D)
    video_score = weighted({"throughput": "n_vthr", "no_stall": "n_stall", "reliability": "n_rel", "latency": "n_lat"}, V)
    con.execute(f"""
      CREATE TEMP TABLE us AS
      SELECT msisdn, product, usage, sessions, days, n_thr, n_vthr, n_lat, n_rel, n_con, n_stall,
             CASE WHEN sessions >= {T['min_sessions']} THEN (CASE WHEN usage = 'data' THEN {data_score} ELSE {video_score} END) END AS score
      FROM u""")
    # Maxbox access proxy. Availability: share of the box's usual hours in which it was seen.
    con.execute(f"""
      CREATE TEMP TABLE acc AS
      WITH a AS (SELECT * FROM '{paths.mart('qoe_access_daily')}' {where}),
           usual AS (SELECT msisdn, quantile_cont(hours_seen, 0.9) AS usual_hours, count(*) AS days FROM a GROUP BY 1)
      SELECT a.msisdn, any_value(usual.days) AS days,
             100.0 * avg(least(a.hours_seen / nullif(usual.usual_hours, 0), 1.0)) AS n_avail,
             100.0 * avg(CASE WHEN a.cells <= {stab['good']} THEN 1.0 WHEN a.cells <= {stab['degraded']} THEN 0.5 ELSE 0.0 END) AS n_stab
      FROM a JOIN usual USING (msisdn) GROUP BY 1""")
    con.execute(f"""
      CREATE TEMP TABLE vo AS
      SELECT msisdn, sum(calls) AS calls,
             100.0 * sum(setup_g) / nullif(sum(setup_e), 0) AS n_setup,
             {note('delay_g', 'delay_d', 'delay_e')} AS n_delay,
             100.0 * sum(drop_g) / nullif(sum(drop_e), 0) AS n_drop
      FROM '{paths.mart('qoe_voice_daily')}' {where} GROUP BY 1""")
    voice_score = weighted({"setup": "n_setup", "delay": "n_delay", "no_drop": "n_drop"}, VO)
    access_score = weighted({"availability": "acc.n_avail", "stability": "acc.n_stab", "throughput": "d.n_thr"}, A)
    uw = T["usage_weights"]
    out = paths.mart(name)
    mob = weighted({"data": "qoe_data", "voice": "qoe_voice", "video": "qoe_video"}, uw["mobile"])
    mbx = weighted({"access": "qoe_access", "data": "qoe_data", "video": "qoe_video"}, uw["maxbox"])
    con.execute(f"""
      COPY (
        WITH ids AS (SELECT DISTINCT msisdn, product FROM us UNION SELECT msisdn, 'mobile' FROM vo),
        j AS (
          SELECT ids.msisdn, ids.product,
                 d.score AS qoe_data, v.score AS qoe_video,
                 CASE WHEN vo.calls >= {T['min_calls']} AND ids.product = 'mobile' THEN {voice_score} END AS qoe_voice,
                 CASE WHEN ids.product = 'maxbox' AND d.sessions >= {T['min_sessions']} THEN {access_score} END AS qoe_access,
                 d.n_thr AS data_throughput, d.n_lat AS data_latency, d.n_rel AS data_reliability, d.n_con AS data_continuity,
                 v.n_vthr AS video_throughput, v.n_stall AS video_no_stall,
                 vo.n_setup AS voice_setup, vo.n_delay AS voice_delay, vo.n_drop AS voice_no_drop,
                 acc.n_avail AS access_availability, acc.n_stab AS access_stability,
                 coalesce(d.sessions, 0) AS data_sessions, coalesce(v.sessions, 0) AS video_sessions, coalesce(vo.calls, 0) AS calls,
                 coalesce(d.days, 0) AS data_days
          FROM ids
          LEFT JOIN us d ON d.msisdn = ids.msisdn AND d.product = ids.product AND d.usage = 'data'
          LEFT JOIN us v ON v.msisdn = ids.msisdn AND v.product = ids.product AND v.usage = 'video'
          LEFT JOIN vo ON vo.msisdn = ids.msisdn
          LEFT JOIN acc ON acc.msisdn = ids.msisdn AND ids.product = 'maxbox'
        )
        SELECT j.*, CASE WHEN product = 'mobile' THEN {mob} ELSE {mbx} END AS qoe
        FROM j
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    res = con.execute(f"""SELECT product, count(*), count(qoe), round(avg(qoe), 1), round(median(qoe), 1),
                                 round(100 * avg((qoe < 65)::INT) FILTER (qoe IS NOT NULL), 1),
                                 round(avg(qoe_data), 1), round(avg(qoe_video), 1), round(avg(qoe_voice), 1), round(avg(qoe_access), 1)
                          FROM '{out}' GROUP BY 1 ORDER BY 1""").fetchall()
    write_log(f"qoe_score_{name}", {"end": end, "by_product": res, "seconds": round(time.time() - t0, 1)})
    print(f"{name} (end={end}):")
    for r in res:
        print(f"  {r[0]:7s} customers={r[1]:>8,} scored={r[2]:>8,} mean={r[3]} median={r[4]} below65={r[5]}% data={r[6]} video={r[7]} voice={r[8]} access={r[9]}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] == "counts":
        counts()
    if args and args[0] == "cells":
        cells()
    if args and args[0] == "promise":
        promise()
    if not args or args[0] == "score":
        score(args[1] if len(args) > 1 else None)
        if len(args) <= 1:
            score("2026-11-30", "customer_qoe_to_nov30")   # the cut the segmentation task allows
