"""D16 · Zone history for trend, timeline and the day/week/month QoS filter.

The current period (customer scores) is aggregated live by the backend from ``customer_scores``,
so every filter combination is exact. This stage writes what needs history:

``agg_zone_month``  level × zone × month × product: customers active that month, mean partial score
                    (0.4 behaviour + 0.2 home-site monthly QoS) / 0.6 and its share below 65, mean
                    behaviour and QoS, observed churn rate (BSS churn flags), complaints per 1,000.
                    QoE has no monthly history (SmartCare window only), so history uses the partial score.
``agg_zone_qos``    level × zone × period (day, ISO week, month): site QoS mean, sites, sites below 65,
                    most frequent probable cause — the brief's "degraded zones" filter on KPI history.
Levels: national, governorate, delegation, site. Zones use dim_site's registry ids.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, step, write


def levels_sql(src: str) -> str:
    return f"""
        SELECT *, 'national' AS level, 'TN' AS zone_id FROM {src}
        UNION ALL SELECT *, 'governorate', gov_id FROM {src} WHERE gov_id IS NOT NULL
        UNION ALL SELECT *, 'delegation', deleg_id FROM {src} WHERE deleg_id IS NOT NULL
        UNION ALL SELECT *, 'site', site_code FROM {src} WHERE site_code IS NOT NULL"""


def main() -> dict[str, int]:
    con = connect()
    gw = thresholds()["global_weights"]
    out = {}
    with step("marts/agg_zone_month"):
        out["agg_zone_month"] = write(con, f"""
        WITH sq AS (SELECT site_code, (year(date) * 100 + month(date)) AS month, avg(qos) AS qos
                    FROM read_parquet('{paths.mart('qos_site_day')}') GROUP BY 1, 2),
        b AS (
            SELECT b.msisdn, b.month, b.product, b.site AS site_code, s.gov_id, s.deleg_id,
                   bm.behaviour, sq.qos,
                   ({gw['behaviour']} * bm.behaviour + {gw['qos']} * sq.qos) / ({gw['behaviour']} + {gw['qos']}) AS partial,
                   CASE WHEN b.product = 'maxbox' THEN b.churn_max ELSE b.churn_mobile END AS churn
            FROM read_parquet('{paths.slim('bss_month')}') b
            LEFT JOIN read_parquet('{paths.mart('behaviour_month')}') bm USING (msisdn, month)
            LEFT JOIN read_parquet('{paths.mart('dim_site')}') s ON s.site_code = b.site
            LEFT JOIN sq ON sq.site_code = b.site AND sq.month = b.month),
        cm AS (SELECT msisdn, CAST(replace(month, '-', '') AS INT) AS month, count(*) AS n FROM read_parquet('{paths.mart('complaints')}') GROUP BY 1, 2),
        bc AS (SELECT b.*, coalesce(cm.n, 0) AS complaints FROM b LEFT JOIN cm USING (msisdn, month)),
        lv AS ({levels_sql('bc')}),
        pr AS (SELECT *, product AS prod FROM lv UNION ALL SELECT *, 'all' FROM lv)
        SELECT level, zone_id, month, prod AS product, count(*) AS customers,
               count(partial) AS evaluated, round(avg(partial), 1) AS mean_partial,
               round(count_if(partial < 65) / nullif(count(partial), 0), 4) AS share_below_65_partial,
               round(avg(behaviour), 1) AS mean_behaviour, round(avg(qos), 1) AS mean_qos,
               round(avg(churn), 4) AS churn_rate, round(1000.0 * sum(complaints) / count(*), 1) AS complaints_per_1000
        FROM pr GROUP BY level, zone_id, month, prod""", paths.mart("agg_zone_month"))
    with step("marts/agg_zone_qos"):
        out["agg_zone_qos"] = write(con, f"""
        WITH d AS (
            SELECT q.*, s.gov_id, s.deleg_id FROM read_parquet('{paths.mart('qos_site_day')}') q
            JOIN read_parquet('{paths.mart('dim_site')}') s USING (site_code)),
        p AS (
            SELECT *, 'day' AS period_type, strftime(date, '%Y-%m-%d') AS period FROM d
            UNION ALL SELECT *, 'week', strftime(date, '%G-W%V') FROM d
            UNION ALL SELECT *, 'month', strftime(date, '%Y-%m') FROM d),
        site_p AS (
            SELECT site_code, gov_id, deleg_id, period_type, period, avg(qos) AS qos,
                   mode(probable_cause) AS cause, sum(incident_minutes) AS incident_minutes
            FROM p GROUP BY ALL),
        lv AS ({levels_sql('site_p')})
        SELECT level, zone_id, period_type, period, count(*) AS sites, round(avg(qos), 1) AS mean_qos,
               count_if(qos < 65) AS sites_below_65, round(count_if(qos < 65) / count(*), 4) AS share_sites_below_65,
               mode(cause) FILTER (WHERE cause <> 'none') AS main_cause, sum(incident_minutes) AS incident_minutes
        FROM lv GROUP BY ALL""", paths.mart("agg_zone_qos"))
    print(con.execute(f"SELECT level, count(*) FROM read_parquet('{paths.mart('agg_zone_month')}') GROUP BY 1").fetchall())
    print(con.execute(f"""SELECT month, customers, mean_partial, share_below_65_partial, mean_qos, churn_rate
        FROM read_parquet('{paths.mart('agg_zone_month')}') WHERE level = 'national' AND product = 'all' ORDER BY month""").df().to_string())
    return out


if __name__ == "__main__":
    main()
