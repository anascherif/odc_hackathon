""""The customer was right" (plan idea 5): each technical complaint against the measurement of the 7 days before.

Site = the customer's BSS home site. In the 7 days before the complaint:
- confirmed     — a site day below 65, or an incident on the site, or the site's mean QoS ≥ 5 points below
                  its own mean of the 30 days before that, or (complaint inside the SmartCare window) QoE < 65;
- not_confirmed — the site was measured and none of the above;
- not_measurable — no KPI day for the site (unknown site, or before the KPI history starts).
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.db import connect, step, write

DROP_POINTS = 5


def main() -> dict[str, int]:
    con = connect()
    m = paths.mart
    with step("marts/complaint_check"):
        n = write(con, f"""
        WITH q AS (SELECT * FROM read_parquet('{m('qos_site_day')}')),
        tc AS (SELECT k.contact_id, k.msisdn, k.day, k.month, d.home_site AS site_code
               FROM read_parquet('{m('complaints')}') k LEFT JOIN read_parquet('{m('dim_customer')}') d USING (msisdn)
               WHERE k.family = 'technical'),
        w7 AS (SELECT tc.contact_id, min(q.qos) AS min_qos, avg(q.qos) AS mean_qos, sum(q.incident_minutes) AS incident_minutes, count(q.qos) AS days
               FROM tc JOIN q ON q.site_code = tc.site_code AND q.date BETWEEN tc.day - INTERVAL 7 DAY AND tc.day - INTERVAL 1 DAY GROUP BY 1),
        b30 AS (SELECT tc.contact_id, avg(q.qos) AS base_qos
                FROM tc JOIN q ON q.site_code = tc.site_code AND q.date BETWEEN tc.day - INTERVAL 37 DAY AND tc.day - INTERVAL 8 DAY GROUP BY 1),
        j AS (SELECT tc.*, w7.min_qos, round(w7.mean_qos, 1) AS mean_qos_7d, round(b30.base_qos, 1) AS base_qos_30d, w7.incident_minutes,
                     CASE WHEN tc.day >= DATE '2026-11-22' THEN cs.qoe END AS qoe_window
              FROM tc LEFT JOIN w7 USING (contact_id) LEFT JOIN b30 USING (contact_id)
              LEFT JOIN read_parquet('{m('customer_scores')}') cs USING (msisdn))
        SELECT contact_id, msisdn, day, month, site_code, min_qos, mean_qos_7d, base_qos_30d, incident_minutes, qoe_window,
               CASE WHEN min_qos IS NULL AND qoe_window IS NULL THEN 'not_measurable'
                    WHEN min_qos < 65 OR coalesce(incident_minutes, 0) > 0 OR mean_qos_7d <= base_qos_30d - {DROP_POINTS} OR qoe_window < 65 THEN 'confirmed'
                    ELSE 'not_confirmed' END AS label,
               concat_ws('; ',
                 CASE WHEN min_qos < 65 THEN 'site day below 65' END,
                 CASE WHEN coalesce(incident_minutes, 0) > 0 THEN 'incident on the site' END,
                 CASE WHEN mean_qos_7d <= base_qos_30d - {DROP_POINTS} THEN 'site QoS dropped against its previous 30 days' END,
                 CASE WHEN qoe_window < 65 THEN 'measured QoE below 65' END) AS evidence
        FROM j""", m("complaint_check"))
    print(con.execute(f"SELECT label, count(*) FROM read_parquet('{m('complaint_check')}') GROUP BY 1 ORDER BY 2 DESC").fetchall())
    return {"complaint_check": n}


if __name__ == "__main__":
    main()
