"""D12 · customer_scores, the central table (plan Part F4, idea 3).

Base: customers with a BSS row in November 2026 (= the 109,465 customers of the segmentation task).

- behaviour: behaviour_month of November;
- QoS (F2 step 5): Σ share × site QoS over the SmartCare window (22 Nov – 10 Dec) for the sites the
  customer really used; else the home site over the last 30 KPI days (``qos_source = home_site``);
- QoE: qoe_customer;
- Global = 0.4 behaviour + 0.2 QoS + 0.4 QoE.  measured: all three; partial: QoE missing →
  (0.4 B + 0.2 QoS) / 0.6, excluded from averages and map colour; not_evaluated otherwise;
- promise gap = mean session throughput / frozen reference (RAT median for mobile, offer median for Maxbox);
- churn_p: churn model scores (``data/marts/churn_scores.parquet``, AI track) when present, else the
  empirical churn rate of the customer's cell (product × value segment × behaviour band) over
  September–November, ``churn_source = empirical_rate``;
- zone attachment: BSS home site, else the most-used SmartCare site (``site_source``).
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, step, write

WINDOW = ("2026-11-22", "2026-12-10")
HOME_QOS_FROM = "2026-11-11"
SNAPSHOT_MONTH = 202611


def main() -> dict[str, int]:
    con = connect()
    gw = thresholds()["global_weights"]
    grid = thresholds()["grid"]
    churn = paths.mart("churn_scores")
    churn_join = (f"LEFT JOIN read_parquet('{churn}') cs USING (msisdn)" if churn.exists()
                  else "LEFT JOIN (SELECT NULL::VARCHAR AS msisdn, NULL::DOUBLE AS churn_p, NULL::VARCHAR AS churn_top_reasons) cs USING (msisdn)")
    out = {}
    with step("marts/customer_scores"):
        out["customer_scores"] = write(con, f"""
        WITH base AS (
            SELECT d.* FROM read_parquet('{paths.mart('dim_customer')}') d WHERE d.last_month = {SNAPSHOT_MONTH}),
        site_win AS (
            SELECT site_code, avg(qos) AS qos FROM read_parquet('{paths.mart('qos_site_day')}')
            WHERE date BETWEEN DATE '{WINDOW[0]}' AND DATE '{WINDOW[1]}' GROUP BY 1),
        site_home AS (
            SELECT site_code, avg(qos) AS qos, mode(probable_cause) AS cause FROM read_parquet('{paths.mart('qos_site_day')}')
            WHERE date >= DATE '{HOME_QOS_FROM}' GROUP BY 1),
        cells AS (
            SELECT c.msisdn, sum(c.usage_share * s.qos) / nullif(sum(c.usage_share) FILTER (WHERE s.qos IS NOT NULL), 0) AS qos_used,
                   arg_max(c.site_code, c.usage_share) AS top_site
            FROM read_parquet('{paths.mart('customer_cells')}') c LEFT JOIN site_win s USING (site_code) GROUP BY 1),
        beh AS (SELECT msisdn, behaviour, contacts3, hard3 FROM read_parquet('{paths.mart('behaviour_month')}') WHERE month = {SNAPSHOT_MONTH}),
        churn_emp AS (
            SELECT b.product, v.value_segment, CASE WHEN bm.behaviour >= 80 THEN 'high' WHEN bm.behaviour >= 65 THEN 'mid' ELSE 'low' END AS band,
                   avg(CASE WHEN b.product = 'maxbox' THEN b.churn_max ELSE b.churn_mobile END) AS rate
            FROM read_parquet('{paths.slim('bss_month')}') b
            JOIN read_parquet('{paths.mart('behaviour_month')}') bm USING (msisdn, month)
            JOIN read_parquet('{paths.mart('customer_value')}') v USING (msisdn)
            WHERE b.month BETWEEN 202609 AND 202611 GROUP BY ALL),
        j AS (
            SELECT b.msisdn, b.customer_ref, b.product, b.offer_name, b.type_offre, b.prgname, b.life_time, b.is_new,
                   b.home_site, coalesce(b.home_site, c.top_site) AS site_code,
                   CASE WHEN b.home_site IS NOT NULL THEN 'home_site' WHEN c.top_site IS NOT NULL THEN 'top_used_site' END AS site_source,
                   be.behaviour, be.contacts3 AS complaints_3m, be.hard3 AS multi_or_unresolved_3m,
                   round(coalesce(c.qos_used, sh.qos), 1) AS qos,
                   CASE WHEN c.qos_used IS NOT NULL THEN 'cells_used' WHEN sh.qos IS NOT NULL THEN 'home_site' END AS qos_source,
                   sh.cause AS home_site_cause,
                   q.qoe, round(q.qoe_data, 1) AS qoe_data, round(q.qoe_voice, 1) AS qoe_voice, round(q.qoe_video, 1) AS qoe_video,
                   round(q.qoe_access, 1) AS qoe_access,
                   round(q.data_throughput, 1) AS data_throughput, round(q.data_latency, 1) AS data_latency, q.lat_source,
                   round(q.data_reliability, 1) AS data_reliability, round(q.data_continuity, 1) AS data_continuity,
                   round(q.voice_setup, 1) AS voice_setup, round(q.voice_delay, 1) AS voice_delay, round(q.voice_drop, 1) AS voice_drop,
                   round(q.access_availability, 1) AS access_availability, round(q.access_stability, 1) AS access_stability,
                   q.data_sessions, q.video_sessions, q.calls, round(q.mean_thr_kbps) AS mean_thr_kbps,
                   round(q.mean_thr_ratio, 2) AS promise_gap,
                   v.value_month, v.value_segment, v.value_source,
                   coalesce(cs.churn_p, ce.rate) AS churn_p,
                   CASE WHEN cs.churn_p IS NOT NULL THEN 'model' WHEN ce.rate IS NOT NULL THEN 'empirical_rate' END AS churn_source,
                   cs.churn_top_reasons
            FROM base b
            LEFT JOIN beh be USING (msisdn)
            LEFT JOIN cells c USING (msisdn)
            LEFT JOIN site_home sh ON sh.site_code = b.home_site
            LEFT JOIN read_parquet('{paths.mart('qoe_customer')}') q USING (msisdn)
            LEFT JOIN read_parquet('{paths.mart('customer_value')}') v USING (msisdn)
            {churn_join}
            LEFT JOIN churn_emp ce ON ce.product = b.product AND ce.value_segment = v.value_segment
                 AND ce.band = CASE WHEN be.behaviour >= 80 THEN 'high' WHEN be.behaviour >= 65 THEN 'mid' ELSE 'low' END),
        s AS (
            SELECT *,
              CASE WHEN behaviour IS NOT NULL AND qos IS NOT NULL AND qoe IS NOT NULL THEN 'measured'
                   WHEN behaviour IS NOT NULL AND qos IS NOT NULL THEN 'partial' ELSE 'not_evaluated' END AS state
            FROM j)
        SELECT *,
          round(CASE state WHEN 'measured' THEN {gw['behaviour']} * behaviour + {gw['qos']} * qos + {gw['qoe']} * qoe
                           WHEN 'partial' THEN ({gw['behaviour']} * behaviour + {gw['qos']} * qos) / ({gw['behaviour']} + {gw['qos']}) END, 1) AS global,
          round(({gw['behaviour']} * behaviour + {gw['qos']} * qos) / ({gw['behaviour']} + {gw['qos']}), 1) AS partial_score,
          CASE WHEN state = 'not_evaluated' THEN 0.0 WHEN state = 'partial' THEN 0.6 ELSE 1.0 END AS coverage
        FROM s""", paths.mart("customer_scores"))
        tmp = paths.MARTS / "customer_scores_stage.parquet"
        paths.mart("customer_scores").replace(tmp)
        out["customer_scores"] = write(con, f"""
            SELECT *, CASE WHEN global IS NULL THEN 'not_evaluated' WHEN global >= {grid['very_good']} THEN 'very_good'
                           WHEN global >= {grid['satisfactory']} THEN 'satisfactory' WHEN global >= {grid['degraded']} THEN 'degraded'
                           WHEN global >= {grid['strongly_degraded']} THEN 'strongly_degraded' ELSE 'critical' END AS grid_label
            FROM read_parquet('{tmp}')""", paths.mart("customer_scores"))
        tmp.unlink()
    print(con.execute(f"""SELECT product, state, count(*) n, round(avg(global),1) mean_global, round(count_if(global < 65)/count(*),3) below_65,
            round(avg(behaviour),1) beh, round(avg(qos),1) qos, round(avg(qoe),1) qoe
        FROM read_parquet('{paths.mart('customer_scores')}') GROUP BY 1, 2 ORDER BY 1, 2""").df().to_string())
    return out


if __name__ == "__main__":
    main()
