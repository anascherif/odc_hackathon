"""Facts known about a customer just before each contact. Used by task T2 (typology).

    python -m models.features.contact_context

One row per contact of the complaint files (118,058). Every feature is dated strictly before
the contact time:
- timing of the contact and of the customer's earlier contacts
- how many other customers of the same home site, and of the same product, called in the hours before
- incidents that started on the home site before the contact
- the customer's latest BSS month before the contact's month (from the shared feature table),
  and how long ago that month was: a customer already gone from BSS is a signal in itself

Labels of earlier contacts are not used: a customer is either in train or in test, so a test
customer's earlier contacts have no label and the feature would not exist at scoring time.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.db import connect, write_log

# Columns of the shared customer-month table that are NOT taken into the contact context:
# identifiers, labels, and counts of typed contacts (they exist only for sampled customers).
BSS_EXCLUDE = {"msisdn", "as_of", "mi", "home_site", "pdv", "label_next", "ligne_pdt"}
# Everything computed from the customer's OWN typed contacts is left out: a test customer of T2 has no typology
# at all, so these columns would be filled for training customers and empty for test customers.
BSS_EXCLUDE_PREFIX = ("c_typed", "c_tech", "c_com", "c_res", "c_other", "k_", "months_since_tech", "months_since_com",
                      "months_since_res", "months_since_susp", "months_since_react", "months_since_bill", "n_contacts_tech")
CONTACT_CATS = ["product", "type_offre", "offer_name", "prgname", "entity_type_name", "localisation", "contract_status", "contract_status_lag1"]


def main() -> None:
    con = connect()
    t0 = time.time()
    S, F = paths.SLIM, paths.FEATURES
    con.execute(f"""
      CREATE TEMP TABLE task_ids AS
        SELECT contact_id FROM '{S}/task_typology_train.parquet'
        UNION SELECT contact_id FROM '{S}/task_typology_test.parquet'""")
    # home site: the customer's site in the month before the contact, else the first one ever seen
    con.execute(f"""
      CREATE TEMP TABLE c0 AS
      SELECT c.contact_id, c.msisdn, c.product, c.creation_date AS ts, epoch(c.creation_date) AS es,
             year(c.creation_date) * 12 + month(c.creation_date) AS mi,
             c.mois_crm, c.plusieurs_lignes, (c.site_mentionne IS NOT NULL)::INT AS site_mentioned, c.site_mentionne,
             (t.contact_id IS NOT NULL)::INT AS in_task
      FROM '{S}/complaints_meta.parquet' c LEFT JOIN task_ids t USING (contact_id)
      WHERE c.creation_date IS NOT NULL""")
    # The customer's latest BSS month BEFORE the month of the contact (not necessarily the month just before):
    # a customer who already vanished from BSS, or who is not in it yet, is a signal in itself.
    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{F}/features_customer_month.parquet'").fetchall()]
    bss_cols = [c for c in cols if c not in BSS_EXCLUDE and not c.startswith(BSS_EXCLUDE_PREFIX)]
    con.execute(f"""
      CREATE TEMP TABLE bx AS
      SELECT c0.contact_id, max(f.mi) AS last_mi, min(f.mi) AS first_mi, count(*) AS bss_months_before
      FROM c0 JOIN '{F}/features_customer_month.parquet' f ON f.msisdn = c0.msisdn AND f.mi < c0.mi GROUP BY 1""")
    con.execute(f"""
      CREATE TEMP TABLE c1 AS
      SELECT c0.*, coalesce(f.home_site, fs.first_site) AS home_site, {", ".join("f." + c for c in bss_cols)},
             (bx.last_mi = c0.mi - 1)::INT AS has_bss_prev_month,
             c0.mi - bx.last_mi AS bss_gap_months, c0.mi - bx.first_mi AS bss_months_since_first, bx.bss_months_before,
             (bx.contact_id IS NULL)::INT AS never_in_bss_before
      FROM c0
      LEFT JOIN bx USING (contact_id)
      LEFT JOIN '{F}/features_customer_month.parquet' f ON f.msisdn = c0.msisdn AND f.mi = bx.last_mi
      LEFT JOIN (SELECT msisdn, arg_min(home_site, mi) FILTER (home_site IS NOT NULL) AS first_site
                 FROM '{F}/features_customer_month.parquet' GROUP BY 1) fs ON fs.msisdn = c0.msisdn""")
    con.execute("UPDATE c1 SET has_bss_prev_month = 0 WHERE has_bss_prev_month IS NULL")
    w_c = "PARTITION BY msisdn ORDER BY es"
    w_s = "PARTITION BY home_site ORDER BY es"
    w_sc = "PARTITION BY home_site, msisdn ORDER BY es"
    w_p = "PARTITION BY product ORDER BY es"
    con.execute(f"""
      CREATE TEMP TABLE c2 AS
      SELECT c1.*,
        hour(ts) AS hour, dayofweek(ts) AS dow, day(ts) AS dom, mi - 24312 AS month_index,
        (mois_crm - (year(ts) * 100 + month(ts))) AS crm_month_gap,
        count(*) OVER ({w_c} ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_contacts,
        sum(in_task) OVER ({w_c} ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_in_task,
        count(*) OVER ({w_c} RANGE BETWEEN 86400 PRECEDING AND 1 PRECEDING) AS prior_1d,
        count(*) OVER ({w_c} RANGE BETWEEN 604800 PRECEDING AND 1 PRECEDING) AS prior_7d,
        count(*) OVER ({w_c} RANGE BETWEEN 2592000 PRECEDING AND 1 PRECEDING) AS prior_30d,
        sum(in_task) OVER ({w_c} RANGE BETWEEN 2592000 PRECEDING AND 1 PRECEDING) AS prior_in_task_30d,
        es - lag(es) OVER ({w_c}) AS secs_since_prev,
        lag(in_task) OVER ({w_c}) AS prev_in_task,
        es - min(es) OVER (PARTITION BY msisdn) AS secs_since_first,
        -- other customers of the same home site calling shortly before: a sign of a local outage
        count(*) OVER ({w_s} RANGE BETWEEN 86400 PRECEDING AND 1 PRECEDING)
          - count(*) OVER ({w_sc} RANGE BETWEEN 86400 PRECEDING AND 1 PRECEDING) AS site_others_1d,
        count(*) OVER ({w_s} RANGE BETWEEN 259200 PRECEDING AND 1 PRECEDING)
          - count(*) OVER ({w_sc} RANGE BETWEEN 259200 PRECEDING AND 1 PRECEDING) AS site_others_3d,
        count(*) OVER ({w_s} RANGE BETWEEN 2592000 PRECEDING AND 1 PRECEDING)
          - count(*) OVER ({w_sc} RANGE BETWEEN 2592000 PRECEDING AND 1 PRECEDING) AS site_others_30d,
        sum(in_task) OVER ({w_s} RANGE BETWEEN 259200 PRECEDING AND 1 PRECEDING) AS site_in_task_3d,
        count(*) OVER ({w_p} RANGE BETWEEN 86400 PRECEDING AND 1 PRECEDING) AS product_contacts_1d,
        sum(in_task) OVER ({w_p} RANGE BETWEEN 86400 PRECEDING AND 1 PRECEDING) AS product_in_task_1d,
        count(*) OVER ({w_p} RANGE BETWEEN 3600 PRECEDING AND 1 PRECEDING) AS product_contacts_1h
      FROM c1""")
    # incidents that started on the home site before the contact
    con.execute(f"""
      CREATE TEMP TABLE inc AS
      SELECT site_code, epoch(TRY_CAST(date_debut AS TIMESTAMP)) AS s, epoch(TRY_CAST(date_fin AS TIMESTAMP)) AS e
      FROM '{S}/incidents_sites.parquet' WHERE TRY_CAST(date_debut AS TIMESTAMP) IS NOT NULL""")
    con.execute("""
      CREATE TEMP TABLE ci AS
      SELECT c.contact_id,
             count(*) FILTER (i.s >= c.es - 86400) AS inc_started_1d,
             count(*) FILTER (i.s >= c.es - 604800) AS inc_started_7d,
             count(*) AS inc_started_30d,
             count(*) FILTER (i.e IS NULL OR i.e >= c.es) AS inc_ongoing,
             min(c.es - i.s) AS secs_since_last_incident,
             sum(least(coalesce(i.e, c.es), c.es) - i.s) FILTER (i.s >= c.es - 604800) AS inc_seconds_7d
      FROM c2 c JOIN inc i ON i.site_code = c.home_site AND i.s < c.es AND i.s >= c.es - 2592000
      GROUP BY 1""")
    out = F / "contact_context.parquet"
    # network state of the home site on the day before the contact, and how unusual that day was
    site_day = F / "site_day.parquet"
    sd_join, sd_cols = "", ""
    if site_day.exists():
        names = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{site_day}'").fetchall() if r[0] not in ("site_code", "date")]
        sd_cols = ", " + ", ".join(f"sd.{c} AS prev_{c}" for c in names)
        sd_cols += ", sd.d4_prb - sd.d4_prb_d7 AS prev_prb_jump, sd.d4_thr / nullif(sd.d4_thr_d7, 0) AS prev_thr_ratio"
        sd_cols += ", sd.d4_users / nullif(sd.d4_users_d7, 0) AS prev_users_ratio, sd.d5_thr / nullif(sd.d5_thr_d7, 0) AS prev_thr5_ratio"
        sd_join = f"LEFT JOIN '{site_day}' sd ON sd.site_code = c2.home_site AND sd.date = c2.ts::DATE - INTERVAL 1 DAY"
    con.execute(f"""
      COPY (
        SELECT c2.* EXCLUDE (site_mentionne, mois_crm, es), c2.es::BIGINT AS es,
               coalesce(ci.inc_started_1d, 0) AS inc_started_1d, coalesce(ci.inc_started_7d, 0) AS inc_started_7d,
               coalesce(ci.inc_started_30d, 0) AS inc_started_30d, coalesce(ci.inc_ongoing, 0) AS inc_ongoing,
               ci.secs_since_last_incident, coalesce(ci.inc_seconds_7d, 0) AS inc_seconds_7d
               {sd_cols}
        FROM c2 LEFT JOIN ci USING (contact_id) {sd_join}
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    rows, with_bss, with_site = con.execute(
        f"SELECT count(*), sum(has_bss_prev_month), count(home_site) FROM '{out}'").fetchone()
    write_log("contact_context", {"rows": rows, "with_bss_previous_month": with_bss, "with_home_site": with_site,
                                  "seconds": round(time.time() - t0, 1)})
    print(f"contact_context rows={rows:,} with_bss_prev_month={with_bss:,} with_home_site={with_site:,} {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    main()
