"""T2: where a contact sits in its customer's sequence of contacts, and site mentions on the customer's other contacts.

    python -m models.typology.sequence

Found by the independent review of the T2 pipeline. Built from every contact of the complaint file (118,504), not only the
ones of the task, and from no label: the same computation for training and test contacts.

Sequence (`sq_*`): whether the next, second-next and second-previous contacts of the customer are in the task; time to
the next and previous contact in and out of the task; contacts of the customer within one minute to seven days on both
sides; rank within the day; customer totals (contacts in and out of the task, span, days, CRM months, mean hour);
contacts of OTHER customers of the same home site and of the same product around the contact (volumes only);
whether the customer is in the T1 test list (their BSS stops in September).

Site mentions (`sm_*`): the agent cited a site on the previous / next contact, within a day, a week, a month, before,
after, and over all the customer's contacts. A Maxbox customer with a site mention anywhere has slowness 38 to 40 % of
the time against 23 %, disconnection 16 to 20 % against 9.5 %.
"""
from __future__ import annotations

import time

import pandas as pd

from pipeline.common import paths
from pipeline.common.db import connect, write_log


def main() -> None:
    con = connect()
    t0 = time.time()
    S, F = paths.SLIM, paths.FEATURES
    con.execute(f"""CREATE TEMP TABLE c AS
        SELECT x.contact_id, x.msisdn, x.product, x.es, x.in_task, x.home_site, x.site_mentioned, m.site_mentionne, m.mois_crm,
               minute(m.creation_date) AS minute, second(m.creation_date) AS sec
        FROM '{F}/contact_context.parquet' x JOIN '{S}/complaints_meta.parquet' m USING (contact_id)""")
    w = "PARTITION BY msisdn ORDER BY es, contact_id"
    wr = "PARTITION BY msisdn ORDER BY es"
    ws, wsc, wp = "PARTITION BY home_site ORDER BY es", "PARTITION BY home_site, msisdn ORDER BY es", "PARTITION BY product ORDER BY es"
    seq = con.sql(f"""
      SELECT contact_id, msisdn,
        lead(in_task) OVER ({w}) AS sq_next_in_task, lead(in_task, 2) OVER ({w}) AS sq_next2_in_task, lag(in_task, 2) OVER ({w}) AS sq_prev2_in_task,
        lead(es) OVER ({w}) - es AS sq_secs_to_next, lead(es, 2) OVER ({w}) - es AS sq_secs_to_next2, es - lag(es, 2) OVER ({w}) AS sq_secs_since_prev2,
        min(CASE WHEN in_task = 1 THEN es END) OVER ({w} ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) - es AS sq_secs_to_next_task,
        min(CASE WHEN in_task = 0 THEN es END) OVER ({w} ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) - es AS sq_secs_to_next_nontask,
        es - max(CASE WHEN in_task = 1 THEN es END) OVER ({w} ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS sq_secs_since_prev_task,
        es - max(CASE WHEN in_task = 0 THEN es END) OVER ({w} ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS sq_secs_since_prev_nontask,
        count(*) OVER (PARTITION BY msisdn, es) AS sq_same_second,
        count(*) OVER ({wr} RANGE BETWEEN 60 PRECEDING AND 60 FOLLOWING) AS sq_pm_1min,
        count(*) OVER ({wr} RANGE BETWEEN 600 PRECEDING AND 600 FOLLOWING) AS sq_pm_10min,
        count(*) OVER ({wr} RANGE BETWEEN 3600 PRECEDING AND 3600 FOLLOWING) AS sq_pm_1h,
        sum(in_task) OVER ({wr} RANGE BETWEEN 3600 PRECEDING AND 3600 FOLLOWING) AS sq_pm_1h_task,
        sum(in_task) OVER ({wr} RANGE BETWEEN 86400 PRECEDING AND 86400 FOLLOWING) AS sq_pm_1d_task,
        count(*) OVER ({wr} RANGE BETWEEN 86400 PRECEDING AND 86400 FOLLOWING) AS sq_pm_1d,
        count(*) OVER ({wr} RANGE BETWEEN 604800 PRECEDING AND 604800 FOLLOWING) AS sq_pm_7d,
        sum(in_task) OVER ({wr} RANGE BETWEEN 604800 PRECEDING AND 604800 FOLLOWING) AS sq_pm_7d_task,
        row_number() OVER (PARTITION BY msisdn, es // 86400 ORDER BY es, contact_id) AS sq_rank_in_day,
        sum(in_task) OVER (PARTITION BY msisdn, es // 86400) AS sq_task_same_day,
        sum(in_task) OVER (PARTITION BY msisdn) AS sq_cust_task,
        count(*) OVER (PARTITION BY msisdn) - sum(in_task) OVER (PARTITION BY msisdn) AS sq_cust_nontask,
        avg(in_task) OVER (PARTITION BY msisdn) AS sq_cust_task_share,
        max(es) OVER (PARTITION BY msisdn) - min(es) OVER (PARTITION BY msisdn) AS sq_cust_span,
        max(es) OVER (PARTITION BY msisdn) - es AS sq_secs_to_last,
        (min(es) OVER (PARTITION BY msisdn)) // 86400 AS sq_cust_first_day, (max(es) OVER (PARTITION BY msisdn)) // 86400 AS sq_cust_last_day,
        count(DISTINCT es // 86400) OVER (PARTITION BY msisdn) AS sq_cust_days, count(DISTINCT mois_crm) OVER (PARTITION BY msisdn) AS sq_cust_months,
        avg(hour(to_timestamp(es))) OVER (PARTITION BY msisdn) AS sq_cust_hour_mean,
        sum(site_mentioned) OVER (PARTITION BY msisdn) AS sq_cust_site_mentions,
        (site_mentionne = home_site)::INT AS sq_mentioned_is_home,
        es // 86400 AS sq_day, es AS sq_es, (es % 86400) AS sq_sod, minute AS sq_minute, sec AS sq_sec, mois_crm AS sq_mois_crm,
        count(*) OVER ({ws} RANGE BETWEEN 1 FOLLOWING AND 86400 FOLLOWING) - count(*) OVER ({wsc} RANGE BETWEEN 1 FOLLOWING AND 86400 FOLLOWING) AS sq_site_others_next_1d,
        count(*) OVER ({ws} RANGE BETWEEN 1 FOLLOWING AND 259200 FOLLOWING) - count(*) OVER ({wsc} RANGE BETWEEN 1 FOLLOWING AND 259200 FOLLOWING) AS sq_site_others_next_3d,
        count(*) OVER ({ws} RANGE BETWEEN 3600 PRECEDING AND 3600 FOLLOWING) - count(*) OVER ({wsc} RANGE BETWEEN 3600 PRECEDING AND 3600 FOLLOWING) AS sq_site_others_pm_1h,
        sum(in_task) OVER ({ws} RANGE BETWEEN 86400 PRECEDING AND 86400 FOLLOWING) - sum(in_task) OVER ({wsc} RANGE BETWEEN 86400 PRECEDING AND 86400 FOLLOWING) AS sq_site_task_others_pm_1d,
        count(*) OVER ({wp} RANGE BETWEEN 1 FOLLOWING AND 3600 FOLLOWING) AS sq_prod_next_1h,
        sum(in_task) OVER ({wp} RANGE BETWEEN 1 FOLLOWING AND 3600 FOLLOWING) AS sq_prod_task_next_1h,
        sum(in_task) OVER ({wp} RANGE BETWEEN 1 FOLLOWING AND 86400 FOLLOWING) AS sq_prod_task_next_1d,
        count(*) OVER ({wp} RANGE BETWEEN 600 PRECEDING AND 600 FOLLOWING) AS sq_prod_pm_10min,
        sum(in_task) OVER ({wp} RANGE BETWEEN 600 PRECEDING AND 600 FOLLOWING) AS sq_prod_task_pm_10min,
        count(*) OVER (PARTITION BY product, es // 86400) AS sq_prod_day, sum(in_task) OVER (PARTITION BY product, es // 86400) AS sq_prod_task_day
      FROM c""").df()
    t1_test = set(pd.read_parquet(S / "task_churn_test.parquet", columns=["msisdn"])["msisdn"])
    seq["sq_in_t1_test"] = seq["msisdn"].isin(t1_test).astype(int)
    seq = seq.drop(columns="msisdn")
    seq["sq_prod_task_share_day"] = seq["sq_prod_task_day"] / seq["sq_prod_day"]
    sm = con.sql(f"""
      SELECT contact_id,
        lag(site_mentioned) OVER ({w}) AS sm_prev, lead(site_mentioned) OVER ({w}) AS sm_next,
        sum(site_mentioned) OVER ({wr} RANGE BETWEEN 86400 PRECEDING AND 86400 FOLLOWING) AS sm_pm_1d,
        sum(site_mentioned) OVER ({wr} RANGE BETWEEN 604800 PRECEDING AND 604800 FOLLOWING) AS sm_pm_7d,
        sum(site_mentioned) OVER ({wr} RANGE BETWEEN 2592000 PRECEDING AND 2592000 FOLLOWING) AS sm_pm_30d,
        sum(site_mentioned) OVER ({w} ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS sm_before,
        sum(site_mentioned) OVER ({w} ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS sm_after,
        min(CASE WHEN site_mentioned = 1 THEN es END) OVER ({w} ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) - es AS sm_secs_to_next,
        es - max(CASE WHEN site_mentioned = 1 THEN es END) OVER ({w} ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS sm_secs_since_prev,
        sum(site_mentioned * (1 - in_task)) OVER (PARTITION BY msisdn) AS sm_cust_nontask, sum(site_mentioned * in_task) OVER (PARTITION BY msisdn) AS sm_cust_task,
        avg(site_mentioned) OVER (PARTITION BY msisdn) AS sm_cust_share,
        count(DISTINCT site_mentionne) OVER (PARTITION BY msisdn) AS sm_cust_distinct_sites,
        max((site_mentionne = home_site)::INT) OVER (PARTITION BY msisdn) AS sm_cust_any_home,
        es - min(CASE WHEN site_mentioned = 1 THEN es END) OVER (PARTITION BY msisdn) AS sm_secs_from_first
      FROM c""").df()
    out = seq.merge(sm, on="contact_id", how="left")
    out.to_parquet(F / "typology_sequence.parquet", index=False)
    write_log("typology_sequence", {"rows": int(len(out)), "columns": int(out.shape[1] - 1), "seconds": round(time.time() - t0, 1)})
    print(f"typology_sequence rows={len(out):,} columns={out.shape[1] - 1} | {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
