"""T2: the customer's own measured connection (session data), one row per customer of the T2 files.

    python -m models.typology.customer_qoe

The contact context only had the network figures of the customer's home SITE. session data also has every line's and box's
own sessions (22 November to 10 December) and calls (12 November to 9 December). They are dated after most contacts
(allowed since the organisers' message of 14 December), but the radio conditions of a fixed box change little over
months, and they describe what the three large technical codes are about: slow, cannot connect, keeps dropping.

Per customer: speed, response time, retransmission and loss, share of sessions on each technology, cells used, hours and
days seen, hours and sessions that deliver nothing, evening share; for mobile lines the call failures and drops; and
the device seen. A customer never seen in session data has every column empty and `q_seen` = 0, which is itself information
(a box that is gone by December). The same computation for training and test customers; no label is used.
"""
from __future__ import annotations

import time

import pandas as pd

from pipeline.common import paths
from pipeline.common.db import connect, write_log


def main() -> None:
    con = connect()
    t0 = time.time()
    S = paths.SLIM
    up = f"read_parquet('{S}/up/*/*.parquet', hive_partitioning = true)"
    con.execute(f"""CREATE TEMP TABLE cust AS SELECT DISTINCT msisdn FROM '{S}/task_typology_train.parquet'
                    UNION SELECT DISTINCT msisdn FROM '{S}/task_typology_test.parquet'""")
    d = con.execute(f"""
      SELECT msisdn, count(*) AS q_sessions, sum(dl_traffic_kb) AS q_dl_kb, sum(ul_traffic_kb) AS q_ul_kb,
        count(DISTINCT start_time::DATE) AS q_days, count(DISTINCT (start_time::DATE, hour(start_time))) AS q_hours,
        median(dl_thr_kbps) FILTER (dl_traffic_kb >= 500) AS q_thr_med,
        quantile_cont(dl_thr_kbps, 0.10) FILTER (dl_traffic_kb >= 500) AS q_thr_p10,
        quantile_cont(dl_thr_kbps, 0.90) FILTER (dl_traffic_kb >= 500) AS q_thr_p90,
        median(dl_thr_kbps) FILTER (service_type = 'Video Streaming' AND dl_traffic_kb >= 2000) AS q_video_thr_med,
        median(dl_thr_kbps) FILTER (dl_traffic_kb >= 500 AND hour(start_time) BETWEEN 19 AND 23) AS q_thr_evening,
        median(dl_thr_kbps) FILTER (dl_traffic_kb >= 500 AND hour(start_time) BETWEEN 2 AND 7) AS q_thr_night,
        median(dl_rtt_us) / 1000.0 AS q_rtt_med, quantile_cont(dl_rtt_us, 0.90) / 1000.0 AS q_rtt_p90,
        avg(dl_tcp_retrans_pct) AS q_retr_mean, quantile_cont(dl_tcp_retrans_pct, 0.90) AS q_retr_p90, avg(dl_packet_loss_pct) AS q_loss_mean,
        median(dl_jitter_ms) AS q_jitter_med, median(page_response_delay_ms) AS q_page_med, quantile_cont(page_response_delay_ms, 0.90) AS q_page_p90,
        avg((stall_count > 0)::INT) AS q_stall_share, median(initial_buffer_delay_ms) AS q_buffer_med,
        avg((rat = 'NR')::INT) AS q_share_5g, avg((rat = 'EUTRAN')::INT) AS q_share_4g, avg((rat IN ('UTRAN', 'GERAN'))::INT) AS q_share_2g3g,
        count(DISTINCT cell) AS q_cells, count(DISTINCT left(cell, 8)) AS q_sites,
        avg((dl_traffic_kb < 10)::INT) AS q_tiny_share, avg((dl_traffic_kb < 1)::INT) AS q_empty_share,
        avg((coalesce(dl_traffic_kb, 0) < coalesce(ul_traffic_kb, 0))::INT) AS q_ul_heavier_share,
        median(epoch(end_time) - epoch(start_time)) AS q_session_secs_med,
        avg((service_type = 'Video Streaming')::INT) AS q_video_share, avg((dl_thr_kbps IS NULL)::INT) AS q_no_speed_share,
        avg((hour(start_time) BETWEEN 19 AND 23)::INT) AS q_evening_share, avg((hour(start_time) BETWEEN 0 AND 6)::INT) AS q_night_share,
        date_diff('day', DATE '2026-11-22', min(start_time)::DATE) AS q_first_day, date_diff('day', max(start_time)::DATE, DATE '2026-12-10') AS q_days_since_last,
        mode(device_brand) AS q_device_brand, mode(device_model) AS q_device_model, mode(device_os) AS q_device_os, count(DISTINCT device_model) AS q_devices
      FROM {up} WHERE msisdn IN (SELECT msisdn FROM cust) GROUP BY 1""").df()
    h = con.execute(f"""
      SELECT msisdn, avg((dl_h < 100)::INT) AS q_empty_hour_share, median(dl_h) AS q_dl_kb_per_hour_med, avg(cells_h) AS q_cells_per_hour,
             quantile_cont(thr_h, 0.10) AS q_hour_thr_p10, stddev_samp(thr_h) / nullif(avg(thr_h), 0) AS q_hour_thr_cv
      FROM (SELECT msisdn, start_time::DATE AS dd, hour(start_time) AS hh, sum(coalesce(dl_traffic_kb, 0)) AS dl_h, count(DISTINCT cell) AS cells_h,
                   median(dl_thr_kbps) FILTER (dl_traffic_kb >= 500) AS thr_h
            FROM {up} WHERE msisdn IN (SELECT msisdn FROM cust) GROUP BY 1, 2, 3) GROUP BY 1""").df()
    v = con.execute(f"""
      SELECT msisdn, count(*) AS qv_calls, avg((connection_status = 'failure')::INT) AS qv_fail_rate,
             avg((connection_status = 'user_failure')::INT) AS qv_userfail_rate,
             avg((wireless_drop_time_ms IS NOT NULL)::INT) FILTER (connection_status = 'success') AS qv_drop_rate,
             median(alerting_time_ms) AS qv_alert_med, avg((initial_access_type = '2G')::INT) AS qv_2g_share,
             avg((direction = 'MO')::INT) AS qv_mo_share, count(DISTINCT start_time::DATE) AS qv_days
      FROM '{S}/voice.parquet' WHERE cdr_status = 'normal' AND msisdn IN (SELECT msisdn FROM cust) GROUP BY 1""").df()
    cust = con.execute("SELECT msisdn FROM cust").df()
    out = cust.merge(d, on="msisdn", how="left").merge(h, on="msisdn", how="left").merge(v, on="msisdn", how="left")
    out["q_seen"] = out["q_sessions"].notna().astype(int)
    out["qv_seen"] = out["qv_calls"].notna().astype(int)
    out["q_cells_per_day"] = out["q_cells"] / out["q_days"]
    out["q_hours_per_day"] = out["q_hours"] / out["q_days"]
    out["q_dl_kb_per_day"] = out["q_dl_kb"] / out["q_days"]
    out["q_thr_evening_ratio"] = out["q_thr_evening"] / out["q_thr_night"]
    out["q_thr_spread"] = out["q_thr_p90"] / out["q_thr_p10"]
    for c in ("q_device_brand", "q_device_model", "q_device_os"):
        top = out[c].value_counts()
        out[c] = out[c].where(out[c].isin(top[top >= 100].index))          # rare devices grouped as missing
    out.to_parquet(paths.FEATURES / "typology_customer_qoe.parquet", index=False)
    write_log("typology_customer_qoe", {"customers": int(len(out)), "seen_data": float(out["q_seen"].mean()), "seen_voice": float(out["qv_seen"].mean()),
                                        "columns": int(out.shape[1] - 1), "seconds": round(time.time() - t0, 1)})
    print(f"typology_customer_qoe customers={len(out):,} columns={out.shape[1] - 1} | seen in data sessions {out['q_seen'].mean():.3f} | "
          f"seen in calls {out['qv_seen'].mean():.3f} | {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
