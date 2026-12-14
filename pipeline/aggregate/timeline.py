"""D16b. Time series for the timeline and for the day / week / month filter.

    python -m pipeline.aggregate.timeline

timeline_national   one row per day: network score over the whole KPI history (14 Feb to 10 Dec), events,
                    then the 4-week forecast with its range
agg_zone_day        governorate and delegation x day x product: QoE counts (re-summable to any period) and network score
"""
from __future__ import annotations

import time

import pandas as pd

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, write_log


def main() -> None:
    con = connect(threads=4)
    t0 = time.time()
    M = paths.MARTS
    ev = pd.read_csv(paths.REPO / "config" / "events_calendar.csv")
    con.register("ev_df", ev)
    con.execute("CREATE TEMP TABLE ev AS SELECT CAST(date_from AS DATE) AS d0, CAST(date_to AS DATE) AS d1, event, type FROM ev_df")
    con.execute(f"""
      COPY (
        WITH obs AS (
          SELECT date, sum(qos * users) / sum(users) AS qos, avg(qos) AS qos_unweighted,
                 avg((qos < 65)::INT) AS share_sites_below_65, count(*) AS sites, sum(incident_min) AS incident_min,
                 sum(availability * users) / sum(users) AS availability, sum(saturation * users) / nullif(sum(users) FILTER (saturation IS NOT NULL), 0) AS saturation,
                 sum(coverage * users) / nullif(sum(users) FILTER (coverage IS NOT NULL), 0) AS coverage
          FROM '{M}/qos_site_day.parquet' GROUP BY 1
        ), fc AS (
          SELECT date, avg(p10) AS p10, avg(p50) AS p50, avg(p90) AS p90, sum(at_risk) AS sites_at_risk FROM '{M}/forecast_site_day.parquet' GROUP BY 1
        ), d AS (SELECT date FROM obs UNION SELECT date FROM fc)
        SELECT d.date, obs.qos, obs.qos_unweighted, obs.share_sites_below_65, obs.sites, obs.incident_min, obs.availability, obs.saturation, obs.coverage,
               fc.p10 AS forecast_p10, fc.p50 AS forecast_p50, fc.p90 AS forecast_p90, fc.sites_at_risk AS forecast_sites_at_risk,
               (obs.date IS NULL)::INT AS is_forecast,
               (SELECT string_agg(event, ', ') FROM ev WHERE d.date BETWEEN ev.d0 AND ev.d1) AS events
        FROM d LEFT JOIN obs USING (date) LEFT JOIN fc USING (date) ORDER BY d.date
      ) TO '{M}/timeline_national.parquet' (FORMAT parquet)""")
    # before / after each event: mean score during the event against the 14 days before and after
    con.execute(f"""
      COPY (
        SELECT e.event, e.type, e.d0 AS date_from, e.d1 AS date_to,
               (SELECT avg(qos) FROM '{M}/timeline_national.parquet' t WHERE t.date BETWEEN e.d0 AND e.d1 AND is_forecast = 0) AS qos_during,
               (SELECT avg(qos) FROM '{M}/timeline_national.parquet' t WHERE t.date BETWEEN e.d0 - INTERVAL 14 DAY AND e.d0 - INTERVAL 1 DAY AND is_forecast = 0) AS qos_before,
               (SELECT avg(qos) FROM '{M}/timeline_national.parquet' t WHERE t.date BETWEEN e.d1 + INTERVAL 1 DAY AND e.d1 + INTERVAL 14 DAY AND is_forecast = 0) AS qos_after,
               (SELECT count(*) FROM '{M}/timeline_national.parquet' t WHERE t.date BETWEEN e.d0 - INTERVAL 14 DAY AND e.d0 - INTERVAL 1 DAY AND is_forecast = 0) AS days_before_available
        FROM ev e
      ) TO '{M}/event_effects.parquet' (FORMAT parquet)""")
    # zone x day: QoE counts and network score
    D = thresholds()["qoe"]["data"]["weights"]
    con.execute(f"""
      COPY (
        WITH c AS (SELECT s.msisdn, d.gov_id, d.deleg_id FROM '{M}/customer_scores.parquet' s JOIN '{M}/dim_site.parquet' d USING (site_code)),
        q AS (
          SELECT c.gov_id, c.deleg_id, x.day AS date, x.product, x.usage, count(DISTINCT x.msisdn) AS customers, sum(x.sessions) AS sessions,
                 sum(thr_g) AS thr_g, sum(thr_d) AS thr_d, sum(thr_e) AS thr_e, sum(lat_g) AS lat_g, sum(lat_d) AS lat_d, sum(lat_e) AS lat_e,
                 sum(rel_g) AS rel_g, sum(rel_d) AS rel_d, sum(rel_e) AS rel_e, sum(con_g) AS con_g, sum(con_d) AS con_d, sum(con_e) AS con_e,
                 sum(vthr_g) AS vthr_g, sum(vthr_d) AS vthr_d, sum(vthr_e) AS vthr_e
          FROM '{M}/qoe_data_daily.parquet' x JOIN c USING (msisdn) GROUP BY 1, 2, 3, 4, 5
        )
        SELECT * FROM q
      ) TO '{M}/agg_zone_day.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"""
      COPY (
        SELECT d.gov_id, d.deleg_id, q.date, sum(q.qos * q.users) / sum(q.users) AS qos, avg((q.qos < 65)::INT) AS share_sites_below_65,
               count(*) AS sites, sum(q.incident_min) AS incident_min
        FROM '{M}/qos_site_day.parquet' q JOIN '{M}/dim_site.parquet' d USING (site_code) WHERE d.deleg_id IS NOT NULL GROUP BY 1, 2, 3
      ) TO '{M}/qos_zone_day.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    months = con.execute(f"""SELECT date_trunc('month', date)::DATE, round(avg(qos), 2), round(100 * avg(share_sites_below_65), 2), round(sum(incident_min) / 60)
                             FROM '{M}/timeline_national.parquet' WHERE is_forecast = 0 GROUP BY 1 ORDER BY 1""").fetchall()
    events = con.execute(f"SELECT event, round(qos_before, 2), round(qos_during, 2), round(qos_after, 2), days_before_available FROM '{M}/event_effects.parquet' ORDER BY date_from").fetchall()
    worst = con.execute(f"SELECT date, round(qos, 2), round(100 * share_sites_below_65, 1), events FROM '{M}/timeline_national.parquet' WHERE is_forecast = 0 ORDER BY qos LIMIT 5").fetchall()
    write_log("timeline", {"months": months, "events": events, "worst_days": worst, "seconds": round(time.time() - t0, 1)})
    print("month, national network score (user-weighted), % sites under 65, incident hours"); [print("  ", r) for r in months]
    print("event, score 14 days before, during, 14 days after, days available before"); [print("  ", r) for r in events]
    print("worst days:", worst)


if __name__ == "__main__":
    main()
