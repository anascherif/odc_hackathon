"""T3, step 1. One row per customer: the QoS and QoE parameters the formula may use.

    python -m models.qoe_formula.params

Sources: SmartCare data sessions (22/11 -> 10/12), SmartCare voice calls (12/11 -> 09/12),
and the network score and incidents of the customer's home site. No BSS measure enters the
table except the home site, which is only the join key to the network.
`sessions` and `dl_kb` are kept to describe the evidence behind a row; the formula does not score them.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.db import connect, write_log

SPEED_KB = 500      # sessions smaller than this do not measure speed
VIDEO_KB = 2000


def main() -> None:
    con = connect()
    t0 = time.time()
    up = f"read_parquet('{paths.SLIM}/up/*/*.parquet', hive_partitioning = true)"
    cust = f"'{paths.SLIM}/task_qoe_customers.parquet'"
    con.execute(f"""
      CREATE TEMP TABLE d AS
      SELECT msisdn,
        count(*) AS sessions, sum(dl_traffic_kb) AS dl_kb, count(DISTINCT start_time::DATE) AS data_days,
        median(dl_thr_kbps) FILTER (dl_traffic_kb >= {SPEED_KB}) AS thr_med,
        quantile_cont(dl_thr_kbps, 0.10) FILTER (dl_traffic_kb >= {SPEED_KB}) AS thr_p10,
        count(*) FILTER (dl_traffic_kb >= {SPEED_KB} AND dl_thr_kbps IS NOT NULL) AS thr_n,
        median(dl_thr_kbps) FILTER (service_type = 'Browsing' AND dl_traffic_kb >= {SPEED_KB}) AS web_thr_med,
        median(dl_thr_kbps) FILTER (service_type = 'Video Streaming' AND dl_traffic_kb >= {VIDEO_KB}) AS video_thr_med,
        count(*) FILTER (service_type = 'Video Streaming' AND dl_traffic_kb >= {VIDEO_KB}) AS video_n,
        median(dl_rtt_us) / 1000.0 AS rtt_med, quantile_cont(dl_rtt_us, 0.90) / 1000.0 AS rtt_p90, count(dl_rtt_us) AS rtt_n,
        avg(dl_tcp_retrans_pct) AS retr_mean, quantile_cont(dl_tcp_retrans_pct, 0.90) AS retr_p90,
        avg(dl_packet_loss_pct) AS loss_mean, count(dl_tcp_retrans_pct) AS rel_n,
        avg((dl_tcp_retrans_pct > 5)::INT) AS retr_bad_share,
        avg((dl_rtt_us > 100000)::INT) AS rtt_bad_share,
        median(dl_jitter_ms) AS jitter_med,
        median(page_response_delay_ms) AS page_med, quantile_cont(page_response_delay_ms, 0.90) AS page_p90, count(page_response_delay_ms) AS page_n,
        avg((page_response_delay_ms > 3000)::INT) AS page_slow_share,
        avg((stall_count > 0)::INT) AS stall_share, median(initial_buffer_delay_ms) AS buffer_med,
        avg(low_def_duration_ms) AS lowdef_mean,
        avg((rat = 'NR')::INT) AS share_5g, avg((rat = 'EUTRAN')::INT) AS share_4g,
        avg((rat IN ('UTRAN', 'GERAN'))::INT) AS share_2g3g,
        count(DISTINCT cell) AS cells, avg((dl_thr_kbps IS NULL)::INT) AS no_speed_share,
        avg((dl_traffic_kb < 10)::INT) AS tiny_share,
        avg((dl_traffic_kb < 1)::INT) AS empty_share,
        avg((dl_traffic_kb < 10)::INT) FILTER (service_type = 'Browsing') AS web_tiny_share,
        avg((coalesce(dl_traffic_kb, 0) < coalesce(ul_traffic_kb, 0))::INT) AS ul_heavier_share,
        median(epoch(end_time) - epoch(start_time)) AS session_secs_med,
        count(DISTINCT (start_time::DATE, hour(start_time))) AS data_hours,
        date_diff('day', min(start_time)::DATE, max(start_time)::DATE) + 1 AS data_span_days,
        avg((service_type = 'Video Streaming')::INT) AS video_share,
        -- timing inside the window: when the line was seen, not how much
        min(start_time)::DATE AS first_data_day, max(start_time)::DATE AS last_data_day,
        count(DISTINCT start_time::DATE) FILTER (start_time < TIMESTAMP '2026-12-01') AS data_days_nov,
        count(DISTINCT start_time::DATE) FILTER (start_time >= TIMESTAMP '2026-12-01') AS data_days_dec,
        avg((start_time < TIMESTAMP '2026-12-01')::INT) AS nov_session_share,
        count(*) FILTER (start_time < TIMESTAMP '2026-12-01') AS sessions_nov,
        count(*) FILTER (start_time < TIMESTAMP '2026-12-01' AND dl_traffic_kb >= 10) AS sessions_nov_real,
        (min(start_time) FILTER (dl_traffic_kb >= 10))::DATE AS first_real_session_day,
        count(*) FILTER (start_time >= TIMESTAMP '2026-12-01' AND dl_traffic_kb >= 10) AS sessions_dec_real,
        count(DISTINCT start_time::DATE) FILTER (start_time < TIMESTAMP '2026-12-01' AND dl_traffic_kb >= 10) AS data_days_nov_real,
        avg((dl_traffic_kb < 10)::INT) FILTER (start_time < TIMESTAMP '2026-12-01') AS tiny_share_nov,
        avg((coalesce(dl_traffic_kb, 0) < coalesce(ul_traffic_kb, 0))::INT) FILTER (start_time < TIMESTAMP '2026-12-01') AS ul_heavier_share_nov,
        avg((dl_traffic_kb < 10)::INT) FILTER (start_time >= TIMESTAMP '2026-12-01') AS tiny_share_dec,
        sum(dl_traffic_kb) FILTER (start_time < TIMESTAMP '2026-12-01') / nullif(sum(dl_traffic_kb), 0) AS nov_dl_share
      FROM {up} WHERE msisdn IN (SELECT msisdn FROM {cust}) GROUP BY 1""")
    # connected hours: an hour in which the customer had sessions. "Empty" = the whole hour brought back
    # less than 100 KB: the line was up and nothing useful came through.
    con.execute(f"""
      CREATE TEMP TABLE hh AS
      SELECT msisdn, count(*) AS connected_hours, avg((dl_kb_hour < 100)::INT) AS empty_hour_share,
             median(dl_kb_hour) AS dl_kb_per_hour_med, avg((sessions_hour >= 5 AND dl_kb_hour < 100)::INT) AS busy_empty_hour_share
      FROM (SELECT msisdn, start_time::DATE AS d, hour(start_time) AS h, sum(coalesce(dl_traffic_kb, 0)) AS dl_kb_hour, count(*) AS sessions_hour
            FROM {up} WHERE msisdn IN (SELECT msisdn FROM {cust}) GROUP BY 1, 2, 3)
      GROUP BY 1""")
    # days the product line has files at all: the denominator of "days with service"
    con.execute(f"""
      CREATE TEMP TABLE win AS
      SELECT product, count(DISTINCT start_time::DATE) AS window_days FROM {up} GROUP BY 1""")
    con.execute(f"""
      CREATE TEMP TABLE v AS
      SELECT msisdn, count(*) AS calls,
        avg((connection_status = 'failure')::INT) AS call_fail_rate,
        avg((connection_status = 'user_failure')::INT) AS call_userfail_rate,
        avg((wireless_drop_time_ms IS NOT NULL)::INT) FILTER (connection_status = 'success') AS call_drop_rate,
        median(alerting_time_ms) AS alert_med,
        avg((alerting_time_ms > 6000)::INT) AS alert_slow_share,
        avg((initial_access_type = '2G')::INT) AS call_2g_share,
        avg((last_access_type <> initial_access_type)::INT) AS call_rat_change_share,
        count(DISTINCT start_time::DATE) AS call_days,
        date_diff('day', DATE '2026-11-12', min(start_time)::DATE) AS first_call_day_idx,
        date_diff('day', DATE '2026-11-12', max(start_time)::DATE) AS last_call_day_idx,
        date_diff('day', DATE '2026-11-12', (min(start_time) FILTER (direction = 'MO'))::DATE) AS first_mo_day_idx,
        avg((start_time < TIMESTAMP '2026-12-01')::INT) AS nov_call_share,
        count(*) FILTER (direction = 'MO' AND start_time < TIMESTAMP '2026-12-01') AS calls_mo_nov,
        count(*) FILTER (start_time < TIMESTAMP '2026-12-01' AND connection_status = 'success' AND answer_time_ms IS NOT NULL) AS answered_nov,
        count(*) FILTER (start_time >= TIMESTAMP '2026-12-01' AND connection_status = 'success' AND answer_time_ms IS NOT NULL) AS answered_dec,
        count(DISTINCT start_time::DATE) FILTER (start_time < TIMESTAMP '2026-12-01' AND connection_status = 'success' AND answer_time_ms IS NOT NULL) AS answered_days_nov,
        count(*) FILTER (start_time < TIMESTAMP '2026-12-01') AS cdr_nov,
        -- outgoing calls through the window, period by period: an inactive line mostly receives
        avg((direction = 'MO')::INT) FILTER (start_time < TIMESTAMP '2026-11-21') AS mo_share_p1,
        avg((direction = 'MO')::INT) FILTER (start_time >= TIMESTAMP '2026-11-21' AND start_time < TIMESTAMP '2026-12-01') AS mo_share_p2,
        avg((direction = 'MO')::INT) FILTER (start_time >= TIMESTAMP '2026-12-01') AS mo_share_p3,
        count(DISTINCT start_time::DATE) FILTER (direction = 'MO' AND connection_status = 'success' AND answer_time_ms IS NOT NULL) AS answered_mo_days,
        count(DISTINCT start_time::DATE) FILTER (direction = 'MT' AND connection_status = 'success' AND answer_time_ms IS NOT NULL) AS answered_mt_days,
        date_diff('day', (max(start_time) FILTER (direction = 'MO' AND connection_status = 'success' AND answer_time_ms IS NOT NULL))::DATE, DATE '2026-12-09') AS days_since_answered_mo,
        avg((answer_time_ms IS NOT NULL)::INT) FILTER (direction = 'MO') AS mo_answered_rate,
        avg((answer_time_ms IS NOT NULL)::INT) FILTER (direction = 'MT') AS mt_answered_rate,
        median(end_time_ms - answer_time_ms) FILTER (direction = 'MO' AND answer_time_ms IS NOT NULL) / 1000.0 AS mo_talk_secs_med,
        (min(start_time) FILTER (connection_status = 'success' AND answer_time_ms IS NOT NULL))::DATE AS first_answered_day,
        (min(start_time) FILTER (direction = 'MO' AND connection_status = 'success' AND answer_time_ms IS NOT NULL))::DATE AS first_answered_mo_day,
        (max(start_time) FILTER (connection_status = 'success' AND answer_time_ms IS NOT NULL))::DATE AS last_answered_day,
        count(*) FILTER (start_time < TIMESTAMP '2026-12-01' AND direction = 'MO' AND connection_status = 'success' AND answer_time_ms IS NOT NULL) AS answered_mo_nov,
        count(*) FILTER (start_time < TIMESTAMP '2026-12-01' AND direction = 'MT' AND connection_status = 'success' AND answer_time_ms IS NOT NULL) AS answered_mt_nov,
        count(*) FILTER (direction = 'MO' AND connection_status = 'success' AND start_time < TIMESTAMP '2026-12-01') AS calls_mo_ok_nov,
        avg((connection_status <> 'success')::INT) FILTER (direction = 'MO' AND start_time < TIMESTAMP '2026-12-01') AS call_mo_fail_rate_nov,
        avg((connection_status <> 'success')::INT) FILTER (direction = 'MO' AND start_time >= TIMESTAMP '2026-12-01') AS call_mo_fail_rate_dec,
        avg((direction = 'MO')::INT) FILTER (start_time < TIMESTAMP '2026-12-01') AS mo_share_nov,
        count(DISTINCT start_time::DATE) FILTER (direction = 'MO' AND connection_status = 'success' AND start_time < TIMESTAMP '2026-12-01') AS mo_ok_days_nov,
        avg((start_time < TIMESTAMP '2026-12-01')::INT) FILTER (direction = 'MO') AS nov_mo_share,
        avg((start_time < TIMESTAMP '2026-12-01')::INT) FILTER (direction = 'MO' AND connection_status = 'success') AS nov_mo_ok_share,
        count(DISTINCT start_time::DATE) FILTER (start_time < TIMESTAMP '2026-12-01') AS call_days_nov,
        count(DISTINCT start_time::DATE) FILTER (start_time >= TIMESTAMP '2026-12-01') AS call_days_dec,
        count(*) FILTER (direction = 'MO') AS calls_mo,
        count(*) FILTER (connection_status = 'success') AS calls_connected,
        avg((direction = 'MO')::INT) AS call_mo_share,
        avg((connection_status <> 'success')::INT) FILTER (direction = 'MO') AS call_mo_fail_rate,
        avg((connection_status = 'user_failure')::INT) FILTER (direction = 'MO') AS call_mo_userfail_rate,
        avg((connection_status = 'failure')::INT) FILTER (direction = 'MO') AS call_mo_netfail_rate,
        avg((connection_status <> 'success')::INT) FILTER (direction = 'MT') AS call_mt_fail_rate,
        avg((release_direction = 'intelligent')::INT) AS call_network_release_share,
        avg(((end_time_ms - answer_time_ms) < 5000)::INT) FILTER (connection_status = 'success' AND answer_time_ms IS NOT NULL) AS call_short_share,
        avg((answer_time_ms IS NULL)::INT) FILTER (connection_status = 'success') AS call_unanswered_share
      FROM '{paths.SLIM}/voice.parquet' WHERE cdr_status = 'normal' AND msisdn IN (SELECT msisdn FROM {cust}) GROUP BY 1""")
    # home site: the last one the BSS gives; only used to reach the network tables
    con.execute(f"""
      CREATE TEMP TABLE home AS
      SELECT msisdn, arg_max(site, month) AS home_site FROM '{paths.SLIM}/bss_month.parquet'
      WHERE site IS NOT NULL GROUP BY 1""")
    con.execute(f"""
      CREATE TEMP TABLE s AS
      SELECT site_code, avg(qos) AS site_qos, avg(availability) AS site_availability, avg(saturation) AS site_saturation,
             avg(coverage) AS site_coverage, sum(incident_min) AS site_incident_min, sum(incidents) AS site_incidents,
             avg((qos < 65)::INT) AS site_bad_day_share
      FROM '{paths.mart("qos_site_day")}' WHERE date >= DATE '2026-11-01' GROUP BY 1""")
    # BSS state of the customer in October (the last month we have), for the variants that use it
    F = f"'{paths.FEATURES}/features_customer_month.parquet'"
    skip = {"msisdn", "as_of", "mi", "label_next"}
    BSS = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {F}").fetchall() if r[0] not in skip and r[1] != "VARCHAR"]
    bss_sel = ", ".join(f"f.{c} AS bss_{c}" for c in BSS)
    con.execute(f"CREATE TEMP TABLE bs AS SELECT f.msisdn, {bss_sel} FROM {F} f WHERE f.as_of = 202610")
    # customer-service contacts in November. The complaint file has no typology for November; the T2 training file
    # has it for its customers, and for the T2 test contacts we take the T2 model's probabilities.
    S = paths.SLIM
    proba = paths.FEATURES / "typology_proba_max.parquet"
    if proba.exists():
        pc = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{proba}'").fetchall()]
        p_res = " + ".join(f'p."{c}"' for c in pc if c.startswith("RES")) or "0"
        p_ret = " + ".join(f'p."{c}"' for c in pc if c.startswith("RET")) or "0"
        fam = f"""LEFT JOIN '{S}/task_typology_train.parquet' t USING (contact_id) LEFT JOIN '{proba}' p USING (contact_id)"""
        res_expr = f"CASE WHEN t.typologie IS NOT NULL THEN (t.typologie LIKE 'RES%')::INT WHEN p.contact_id IS NOT NULL THEN {p_res} ELSE 0 END"
        ret_expr = f"CASE WHEN t.typologie IS NOT NULL THEN (t.typologie LIKE 'RET%')::INT WHEN p.contact_id IS NOT NULL THEN {p_ret} ELSE 0 END"
    else:
        fam, res_expr, ret_expr = "", "0", "0"
    con.execute(f"""
      CREATE TEMP TABLE cn AS
      SELECT c.msisdn, count(*) AS c_nov_n, count(DISTINCT c.creation_date::DATE) AS c_nov_days,
             count(*) FILTER (day(c.creation_date) > 20) AS c_nov_late,
             sum({res_expr}) AS c_nov_cancellation, sum({ret_expr}) AS c_nov_technical
      FROM '{S}/complaints_meta.parquet' c {fam}
      WHERE c.creation_date >= TIMESTAMP '2026-11-01' AND c.creation_date < TIMESTAMP '2026-12-01' GROUP BY 1""")
    # churn model of T1 applied to the October row (probability of churning in November), for the variants that use it
    cs = paths.mart("churn_scores")
    risk_join = f"LEFT JOIN (SELECT msisdn, churn_p FROM '{cs}') r USING (msisdn)" if cs.exists() else ""
    risk_col = ("100 * (1 - power(coalesce(r.churn_p, 0), 1.0 / 3)) AS churn_model_stay_note, "
                "100 * (1 - power(coalesce(r.churn_p, 0), 0.25)) AS churn_model_stay_note4,") if cs.exists() else ""
    out = paths.FEATURES / "qoe_params.parquet"
    con.execute(f"""
      COPY (
        SELECT c.msisdn, c.product, h.home_site, {risk_col}
               coalesce(cn.c_nov_n, 0) AS c_nov_n, coalesce(cn.c_nov_days, 0) AS c_nov_days, coalesce(cn.c_nov_late, 0) AS c_nov_late,
               coalesce(cn.c_nov_cancellation, 0) AS c_nov_cancellation, coalesce(cn.c_nov_n, 0) - coalesce(cn.c_nov_technical, 0) AS c_nov_not_technical, d.* EXCLUDE (msisdn), v.* EXCLUDE (msisdn), s.* EXCLUDE (site_code), hh.* EXCLUDE (msisdn), bs.* EXCLUDE (msisdn),
               d.data_days / w.window_days AS data_day_share, d.data_hours / (24.0 * d.data_days) AS hours_per_day_share,
               d.data_days / d.data_span_days AS span_day_share, d.cells / d.data_days AS cells_per_day,
               v.call_days / 28.0 AS call_day_share,
               date_diff('day', CASE WHEN c.product = 'maxbox' THEN DATE '2026-12-01' ELSE DATE '2026-11-22' END, d.first_data_day) AS first_data_day_idx,
               date_diff('day', d.last_data_day, DATE '2026-12-10') AS days_since_last_data,
               d.dl_kb / nullif(d.data_days, 0) AS dl_kb_per_day, d.sessions / nullif(d.data_days, 0) AS sessions_per_day,
               v.call_days_nov / 19.0 AS call_day_share_nov, v.calls / nullif(v.call_days, 0) AS calls_per_day,
               v.answered_mo_days / nullif(v.call_days, 0) AS answered_mo_day_share, v.answered_mt_days / nullif(v.call_days, 0) AS answered_mt_day_share,
               v.mo_share_p3 - v.mo_share_p1 AS mo_share_trend,
               date_diff('day', DATE '2026-11-12', v.first_answered_day) AS first_answered_day_idx,
               date_diff('day', DATE '2026-11-12', v.first_answered_mo_day) AS first_answered_mo_day_idx,
               -- "able to churn in October AND silent in November": the two sources read together
               CASE WHEN v.calls IS NULL THEN NULL ELSE coalesce(bs.bss_flag_30, 0) * (1 - least(coalesce(v.mo_ok_days_nov, 0) / 5.0, 1)) END AS mob_risk_silent_calls,
               CASE WHEN v.calls IS NULL THEN NULL ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.calls_mo_ok_nov, 0) = 0)::INT END AS mob_risk_no_outgoing_nov,
               CASE WHEN v.calls IS NULL THEN NULL ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.nov_call_share, 0) = 0)::INT END AS mob_risk_no_calls_nov,
               CASE WHEN d.sessions IS NULL OR c.product <> 'mobile' THEN NULL ELSE coalesce(bs.bss_flag_30, 0) * (1 - least(coalesce(d.data_days_nov, 0) / 3.0, 1)) END AS mob_risk_silent_data,
               -- the organisers' definition read on SmartCare: a line inactive in November completed no call (either direction)
               -- and had no real data session in the November part of the window
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.answered_nov, 0) = 0 AND coalesce(d.sessions_nov_real, 0) = 0)::INT END AS mob_risk_inactive_nov,
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    ELSE coalesce(bs.bss_flag_30, 0) * (1 - least((coalesce(v.answered_days_nov, 0) + coalesce(d.data_days_nov_real, 0)) / 3.0, 1)) END AS mob_risk_inactive_nov_graded,
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.answered_nov, 0) = 0 AND coalesce(d.sessions_nov_real, 0) = 0
                          AND coalesce(v.answered_dec, 0) + coalesce(d.sessions_dec_real, 0) > 0)::INT END AS mob_risk_back_in_dec,
               -- cut-off search: active in October and nothing completed before a given date
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.first_answered_day, DATE '2099-01-01') >= DATE '2026-11-15'
                          AND coalesce(d.first_real_session_day, DATE '2099-01-01') >= DATE '2026-11-15')::INT END AS mob_silent_until_1115,
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.first_answered_day, DATE '2099-01-01') >= DATE '2026-11-18'
                          AND coalesce(d.first_real_session_day, DATE '2099-01-01') >= DATE '2026-11-18')::INT END AS mob_silent_until_1118,
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.first_answered_day, DATE '2099-01-01') >= DATE '2026-11-21'
                          AND coalesce(d.first_real_session_day, DATE '2099-01-01') >= DATE '2026-11-21')::INT END AS mob_silent_until_1121,
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.first_answered_day, DATE '2099-01-01') >= DATE '2026-11-24'
                          AND coalesce(d.first_real_session_day, DATE '2099-01-01') >= DATE '2026-11-24')::INT END AS mob_silent_until_1124,
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.first_answered_day, DATE '2099-01-01') >= DATE '2026-11-27'
                          AND coalesce(d.first_real_session_day, DATE '2099-01-01') >= DATE '2026-11-27')::INT END AS mob_silent_until_1127,
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    ELSE (coalesce(bs.bss_flag_30, 0) = 1 AND coalesce(v.first_answered_day, DATE '2099-01-01') >= DATE '2026-12-05'
                          AND coalesce(d.first_real_session_day, DATE '2099-01-01') >= DATE '2026-12-05')::INT END AS mob_silent_until_1205,
               -- what SmartCare shows of November for a mobile line, as a level from 0 (certainly in use) to 1 (nothing at all):
               --   0.00  an answered outgoing call or a real data session in November
               --   0.50  only answered incoming calls
               --   0.85  only failed or unanswered attempts
               --   1.00  no record in November
               CASE WHEN c.product <> 'mobile' OR (v.calls IS NULL AND d.sessions IS NULL) THEN NULL
                    WHEN coalesce(v.answered_mo_nov, 0) > 0 OR coalesce(d.sessions_nov_real, 0) > 0 THEN 0.0
                    WHEN coalesce(v.answered_mt_nov, 0) > 0 THEN 0.5
                    WHEN coalesce(v.cdr_nov, 0) > 0 OR coalesce(d.sessions_nov, 0) > 0 THEN 0.85
                    ELSE 1.0 END AS mob_nov_silence,
               CASE WHEN d.sessions IS NULL OR c.product <> 'maxbox' THEN NULL
                    ELSE coalesce(bs.bss_flag_facturation, 0) * least(date_diff('day', DATE '2026-12-01', d.first_data_day) / 2.0, 1) END AS box_risk_late
        FROM {cust} c LEFT JOIN d USING (msisdn) LEFT JOIN v USING (msisdn) LEFT JOIN hh USING (msisdn) LEFT JOIN bs USING (msisdn) LEFT JOIN cn USING (msisdn) {risk_join} LEFT JOIN win w USING (product)
        LEFT JOIN home h USING (msisdn) LEFT JOIN s ON s.site_code = h.home_site
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    cov = con.execute(f"""SELECT product, count(*), avg((sessions IS NOT NULL)::INT), avg((calls IS NOT NULL)::INT),
                                 avg((sessions IS NOT NULL OR calls IS NOT NULL)::INT), avg((site_qos IS NOT NULL)::INT)
                          FROM '{out}' GROUP BY 1""").fetchall()
    write_log("qoe_params", {"coverage_product_rows_data_voice_any_site": cov, "seconds": round(time.time() - t0, 1)})
    for r in cov:
        print(f"{r[0]:7s} rows={r[1]:,} data={r[2]:.3f} voice={r[3]:.3f} any={r[4]:.3f} site={r[5]:.3f}")
    print(f"done {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
