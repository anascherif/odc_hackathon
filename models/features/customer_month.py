"""M1. Shared feature table: one row per customer and month, using only that month and earlier.

    python -m models.features.customer_month

A row with `as_of = m` describes the customer at the end of month m. Its label is the churn
flag of month m + 1. Nothing dated after m enters the row, so the same table serves every
split: train on rows with `as_of < m0`, test on rows with `as_of = m0`.

What the data showed (profiled on the full BSS file):
- The churn flag is an event, not a state: a line that churned in month m never churns in m + 1.
- A mobile line can only churn if it was active in the last 30 days of the month before (`flag_30 = 1`).
- A Maxbox can only churn if it was billed the month before (`flag_facturation = 1`).
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.db import connect, write_log

NUM = [  # monthly BSS measures: current value, and for those in TREND lag, 3-month mean and ratio
    "usage_voix", "total_in", "total_contacts", "outgoing_contacts", "incoming_contacts",
    "total_usage_data", "total_option", "total_sos", "total_bonus", "total_transfert", "total_forfait",
    "revenu_op_voix", "revenu_op_data", "revenu_op_2en1", "revenu_conso", "revenu_total", "total_recharge",
    # added 13 December: every remaining BSS measure. On held-out October labels they lift the mobile line
    # from 0.632 to 0.644 average precision (docs/findings.md).
    "outgoing_messages", "incoming_messages", "total_others", "rev_data", "total_rev_rbt", "total_rev_api", "total_rev_vas",
    "montant_achat_sos_data", "montant_achat_sos_voix", "montant_remb_sos_data", "montant_remb_sos_voix",
    "sos_buy", "sos_repay",
]
TREND = ["usage_voix", "total_usage_data", "total_contacts", "total_recharge", "revenu_total", "total_option", "total_in",
         "incoming_messages", "outgoing_messages", "total_bonus", "rev_data", "revenu_op_voix", "revenu_op_data",
         "incoming_contacts", "outgoing_contacts"]
CATS = ["ligne_pdt", "type_offre", "offer_name", "prgname", "entity_type_name", "localisation", "contract_status"]


def build_sql() -> str:
    w = "PARTITION BY msisdn ORDER BY mi"
    cur = ",\n  ".join(f"{c}" for c in NUM)
    raw_measures = ", ".join(f"TRY_CAST(b.{c} AS DOUBLE) AS {c}" for c in NUM if c not in ("sos_buy", "sos_repay"))
    lag1 = ",\n  ".join(f"max({c}) OVER ({w} RANGE BETWEEN 1 PRECEDING AND 1 PRECEDING) AS {c}_lag1" for c in TREND)
    mean3 = ",\n  ".join(f"avg({c}) OVER ({w} RANGE BETWEEN 3 PRECEDING AND 1 PRECEDING) AS {c}_mean3" for c in TREND)
    lag2 = ",\n  ".join(f"max({c}) OVER ({w} RANGE BETWEEN 2 PRECEDING AND 2 PRECEDING) AS {c}_lag2" for c in ("total_usage_data", "total_recharge", "usage_voix", "revenu_total"))
    mean6 = ",\n  ".join(f"avg({c}) OVER ({w} RANGE BETWEEN 6 PRECEDING AND 1 PRECEDING) AS {c}_mean6" for c in ("total_usage_data", "total_recharge", "usage_voix", "total_in"))
    max6 = ",\n  ".join(f"max({c}) OVER ({w} RANGE BETWEEN 6 PRECEDING AND 1 PRECEDING) AS {c}_max6" for c in ("total_usage_data", "total_recharge", "usage_voix"))
    cum = f"OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)"
    last3 = f"OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW)"
    since = {"recharge": "total_recharge > 0", "data": "total_usage_data > 0", "outgoing": "outgoing_contacts > 0",
             "option": "total_option > 0", "incoming": "incoming_contacts > 0", "active": "flag_30 = 1"}
    recency = ",\n  ".join(
        [f"mi - max(CASE WHEN {cond} THEN mi END) {cum} AS ms_{k}" for k, cond in since.items()]
        + [f"sum(total_recharge) {cum} - sum(revenu_total) {cum} AS balance_proxy_all",
           f"sum(total_recharge) {last3} - sum(revenu_total) {last3} AS balance_proxy_3",
           f"avg((coalesce(total_recharge, 0) = 0)::INT) {cum} AS zero_recharge_share",
           f"total_recharge / nullif(median(total_recharge) {cum}, 0) AS recharge_vs_median",
           f"sum((cs_prev IS NOT NULL AND contract_status IS DISTINCT FROM cs_prev)::INT) {cum} AS status_switches",
           f"sum((offer_prev IS NOT NULL AND offer_name IS DISTINCT FROM offer_prev)::INT) {cum} AS offer_switches",
           f"avg((contract_status = 's')::INT) {cum} AS suspended_share",
           f"stddev_samp(total_usage_data) {cum} / nullif(avg(total_usage_data) {cum}, 0) AS data_cv",
           f"stddev_samp(total_recharge) {cum} / nullif(avg(total_recharge) {cum}, 0) AS recharge_cv",
           f"sum(incoming_contacts) {last3} / nullif(sum(incoming_contacts + outgoing_contacts) {last3}, 0) AS incoming_share_3",
           f"max(total_usage_data) {cum} AS data_max_all", f"max(total_recharge) {cum} AS recharge_max_all",
           f"max(usage_voix) {cum} AS voix_max_all", f"sum(total_in) {cum} AS total_in_sum"])
    hist = ",\n  ".join(
        [f"max(churn) OVER ({w} RANGE BETWEEN {k} PRECEDING AND {k} PRECEDING) AS churn_lag{k}" for k in range(1, 6)]
        + [f"max(flag_30) OVER ({w} RANGE BETWEEN {k} PRECEDING AND {k} PRECEDING) AS flag_30_lag{k}" for k in (2, 3, 4)]
        + [f"max(flag_facturation) OVER ({w} RANGE BETWEEN {k} PRECEDING AND {k} PRECEDING) AS flag_fact_lag{k}" for k in (2, 3, 4)]
        + [f"max((contract_status = 's')::INT) OVER ({w} RANGE BETWEEN {k} PRECEDING AND {k} PRECEDING) AS suspended_lag{k}" for k in (1, 2, 3)]
        + [f"sum(churn) OVER ({w} RANGE BETWEEN 5 PRECEDING AND CURRENT ROW) AS churn_events_6",
           f"sum(churn) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS churn_events_3",
           f"sum((flag_facturation = 1)::INT) OVER ({w} RANGE BETWEEN 5 PRECEDING AND CURRENT ROW) AS billed_months_6",
           f"sum((total_recharge > 0)::INT) OVER ({w} RANGE BETWEEN 5 PRECEDING AND CURRENT ROW) AS recharge_months_6"])
    return f"""
WITH comp AS (
  SELECT msisdn, year(creation_date) * 12 + month(creation_date) AS mi,
         count(*) AS n_contacts,
         count(*) FILTER (type_reclamation ILIKE '%technique%') AS n_contacts_tech
  FROM '{paths.SLIM}/complaints_meta.parquet' WHERE creation_date IS NOT NULL GROUP BY 1, 2
), inc AS (
  SELECT site_code, year(d) * 12 + month(d) AS mi, count(*) AS site_incidents,
         sum(least(date_diff('minute', date_debut, coalesce(date_fin, date_debut)), 44640)) AS site_incident_min
  FROM (SELECT site_code, TRY_CAST(date_debut AS TIMESTAMP) AS date_debut, TRY_CAST(date_fin AS TIMESTAMP) AS date_fin,
               TRY_CAST(date_debut AS TIMESTAMP) AS d FROM '{paths.SLIM}/incidents_sites.parquet')
  WHERE d IS NOT NULL GROUP BY 1, 2
), base AS (
  SELECT b.msisdn, b.month AS as_of, (b.month // 100) * 12 + b.month % 100 AS mi,
         b.ligne_pdt, b.type_offre, b.offer_name, b.prgname, b.entity_type_name, b.localisation, b.contract_status,
         b.site AS home_site, b.entity_name AS pdv,
         lag(b.contract_status) OVER (PARTITION BY b.msisdn ORDER BY b.month) AS cs_prev,
         lag(b.offer_name) OVER (PARTITION BY b.msisdn ORDER BY b.month) AS offer_prev,
         -- columns that are empty in one of the two BSS files are read as text there, so cast every measure
         TRY_CAST(b.life_time AS DOUBLE) AS life_time, TRY_CAST(b.flag_30 AS DOUBLE) AS flag_30,
         TRY_CAST(b.flag_facturation AS DOUBLE) AS flag_facturation, TRY_CAST(b.contrat_change AS DOUBLE) AS contrat_change,
         CASE WHEN b.ligne_pdt = 'Mobile' THEN b.churn_mobile ELSE b.churn_max END AS churn,
         {raw_measures},
         coalesce(TRY_CAST(b.montant_achat_sos_data AS DOUBLE), 0) + coalesce(TRY_CAST(b.montant_achat_sos_voix AS DOUBLE), 0) + coalesce(TRY_CAST(b.montant_achat_sos_2en1 AS DOUBLE), 0) AS sos_buy,
         coalesce(TRY_CAST(b.montant_remb_sos_data AS DOUBLE), 0) + coalesce(TRY_CAST(b.montant_remb_sos_voix AS DOUBLE), 0) + coalesce(TRY_CAST(b.montant_remb_sos_2en1 AS DOUBLE), 0) AS sos_repay,
         coalesce(c.n_contacts, 0) AS n_contacts, coalesce(c.n_contacts_tech, 0) AS n_contacts_tech,
         coalesce(i.site_incidents, 0) AS site_incidents, coalesce(i.site_incident_min, 0) AS site_incident_min
  FROM '{paths.SLIM}/bss_month.parquet' b
  LEFT JOIN comp c ON c.msisdn = b.msisdn AND c.mi = (b.month // 100) * 12 + b.month % 100
  LEFT JOIN inc i ON i.site_code = b.site AND i.mi = (b.month // 100) * 12 + b.month % 100
)
SELECT
  msisdn, as_of, mi, home_site,
  {", ".join(CATS)},
  life_time, flag_30, flag_facturation, contrat_change,
  (contract_status = 'a')::INT AS cs_active, (contract_status = 's')::INT AS cs_suspended,
  -- the condition without which churn next month never happens
  CASE WHEN ligne_pdt = 'Mobile' THEN (flag_30 = 1)::INT ELSE (flag_facturation = 1)::INT END AS at_risk,
  churn AS churn_now,
  {cur},
  {lag1},
  {mean3},
  {lag2},
  {mean6},
  {max6},
  -- recency, balance and stability, all from the first month seen up to this month (+0.005 on held-out October labels)
  {recency},
  -- month-by-month history: the flags of each of the last months, so a model can see a pattern such as
  -- "inactive every other month" that a count over the window hides
  {hist},
  max(flag_30) OVER ({w} RANGE BETWEEN 1 PRECEDING AND 1 PRECEDING) AS flag_30_lag1,
  max(flag_facturation) OVER ({w} RANGE BETWEEN 1 PRECEDING AND 1 PRECEDING) AS flag_fact_lag1,
  max(contract_status) OVER ({w} RANGE BETWEEN 1 PRECEDING AND 1 PRECEDING) AS contract_status_lag1,
  sum(flag_30) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS active_months_3,
  sum(flag_30) OVER ({w} RANGE BETWEEN 5 PRECEDING AND CURRENT ROW) AS active_months_6,
  sum((contract_status = 's')::INT) OVER ({w} RANGE BETWEEN 5 PRECEDING AND CURRENT ROW) AS suspended_months_6,
  sum((total_recharge > 0)::INT) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS recharge_months_3,
  sum((total_usage_data > 0)::INT) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS data_months_3,
  sum((total_option > 0)::INT) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS option_months_3,
  sum(churn) OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS churn_events_so_far,
  mi - max(CASE WHEN churn = 1 THEN mi END) OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS months_since_churn,
  count(*) OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS months_observed,
  mi - min(mi) OVER (PARTITION BY msisdn) AS months_since_first_seen,
  n_contacts, n_contacts_tech,
  sum(n_contacts) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS n_contacts_3,
  sum(n_contacts) OVER ({w} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS n_contacts_all,
  site_incidents, site_incident_min,
  sum(site_incident_min) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS site_incident_min_3,
  (offer_name <> max(offer_name) OVER ({w} RANGE BETWEEN 1 PRECEDING AND 1 PRECEDING))::INT AS offer_changed,
  (home_site <> max(home_site) OVER ({w} RANGE BETWEEN 1 PRECEDING AND 1 PRECEDING))::INT AS site_changed,
  -- what the other customers of the same home site and product line did this month
  avg(churn) OVER (PARTITION BY home_site, ligne_pdt, mi) AS site_churn_rate_now,
  count(*) OVER (PARTITION BY home_site, ligne_pdt, mi) AS site_customers,
  avg(flag_30) OVER (PARTITION BY home_site, ligne_pdt, mi) AS site_active_share,
  avg(churn) OVER (PARTITION BY offer_name, mi) AS offer_churn_rate_now,
  -- point of sale: what happened to its OTHER customers over the last six months (this month included, never later)
  count(*) OVER (PARTITION BY pdv, ligne_pdt, mi) AS pdv_customers,
  (sum(churn) OVER (PARTITION BY pdv, ligne_pdt ORDER BY mi RANGE BETWEEN 5 PRECEDING AND CURRENT ROW)
     - sum(churn) OVER ({w} RANGE BETWEEN 5 PRECEDING AND CURRENT ROW) + 0.6)
  / (count(*) OVER (PARTITION BY pdv, ligne_pdt ORDER BY mi RANGE BETWEEN 5 PRECEDING AND CURRENT ROW)
     - count(*) OVER ({w} RANGE BETWEEN 5 PRECEDING AND CURRENT ROW) + 20) AS pdv_churn_rate_others_6,
  avg(flag_30) OVER (PARTITION BY pdv, ligne_pdt, mi) AS pdv_active_share,
  avg((contract_status = 's')::INT) OVER (PARTITION BY pdv, ligne_pdt, mi) AS pdv_suspended_share,
  -- label: churn flag of the next month (NULL when that month is not in the file)
  max(churn) OVER ({w} RANGE BETWEEN 1 FOLLOWING AND 1 FOLLOWING) AS label_next
FROM base
"""


def main() -> None:
    con = connect()
    t0 = time.time()
    out = paths.FEATURES / "features_customer_month.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    dup = con.execute(f"SELECT count(*) - count(DISTINCT (msisdn, month)) FROM '{paths.SLIM}/bss_month.parquet'").fetchone()[0]
    con.execute(f"CREATE TEMP TABLE f AS {build_sql()}")
    ratios = ", ".join(f"{c} / nullif({c}_mean3, 0) AS {c}_ratio3" for c in TREND)
    # Contact typology history. The CRM code is in the complaint file for train and test customers alike
    # (it is blank only for the customers of the T2 test set and for November contacts), so these counts
    # mean the same thing on both sides. Family = first letters of the code: RET technical, REC commercial,
    # RES cancellation. A few codes are counted on their own because they describe the contract itself.
    CODES = {"susp": "REC514", "react": "REC512", "bill": "REC543", "pay": "REC545", "balance": "REC541",
             "res_cancel": "RES773", "res_deact": "RES771", "res_other": "RES761", "fail": "RET632", "slow": "RET634", "disc": "RET633"}
    code_counts = ", ".join(f"count(*) FILTER (code = '{v}') AS k_{k}" for k, v in CODES.items())
    con.execute(f"""
      CREATE TEMP TABLE cm AS
      SELECT msisdn, mi, count(code) AS c_typed, count(*) FILTER (code LIKE 'RET%') AS c_tech,
             count(*) FILTER (code LIKE 'REC%') AS c_com, count(*) FILTER (code LIKE 'RES%') AS c_res,
             count(*) FILTER (code IS NOT NULL AND code NOT LIKE 'RE%') AS c_other,
             count(DISTINCT day) AS c_days, {code_counts}
      FROM (SELECT msisdn, year(creation_date) * 12 + month(creation_date) AS mi, creation_date::DATE AS day,
                   trim(split_part(typologie, '-', 1)) AS code
            FROM '{paths.SLIM}/complaints_meta.parquet' WHERE creation_date IS NOT NULL)
      GROUP BY 1, 2""")
    wf = "PARTITION BY f.msisdn ORDER BY f.mi"
    parts = []
    for col in ["c_typed", "c_tech", "c_com", "c_res", "c_other", "c_days"] + [f"k_{k}" for k in CODES]:
        parts.append(f"coalesce(cm.{col}, 0) AS {col}_now")
        parts.append(f"sum(coalesce(cm.{col}, 0)) OVER ({wf} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS {col}_3")
        parts.append(f"sum(coalesce(cm.{col}, 0)) OVER ({wf} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS {col}_ever")
    for name, col in (("tech", "c_tech"), ("com", "c_com"), ("res", "c_res"), ("susp", "k_susp"), ("react", "k_react"), ("bill", "k_bill")):
        parts.append(f"f.mi - max(CASE WHEN cm.{col} > 0 THEN f.mi END) OVER ({wf} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS months_since_{name}")
    parts.append(f"f.mi - max(CASE WHEN f.n_contacts > 0 THEN f.mi END) OVER ({wf} RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS months_since_contact")
    fam_cols = ", " + ", ".join(parts)
    fam_join = "LEFT JOIN cm ON cm.msisdn = f.msisdn AND cm.mi = f.mi"
    # how close to the end of the month the customer was still calling (month precision hides this)
    con.execute(f"""
      CREATE TEMP TABLE ce AS
      SELECT msisdn, mi, max(es) AS last_es, eom,
             count(*) FILTER (es >= eom - 7 * 86400) AS contacts_last7d,
             count(*) FILTER (es >= eom - 14 * 86400) AS contacts_last14d,
             count(DISTINCT (es // 86400)) AS contact_days
      FROM (SELECT msisdn, year(creation_date) * 12 + month(creation_date) AS mi, epoch(creation_date) AS es,
                   epoch(date_trunc('month', creation_date) + INTERVAL 1 MONTH) AS eom
            FROM '{paths.SLIM}/complaints_meta.parquet' WHERE creation_date IS NOT NULL)
      GROUP BY msisdn, mi, eom""")
    we = "PARTITION BY f.msisdn ORDER BY f.mi RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW"
    rec_cols = (", coalesce(ce.contacts_last7d, 0) AS contacts_last7d, coalesce(ce.contacts_last14d, 0) AS contacts_last14d"
                ", coalesce(ce.contact_days, 0) AS contact_days_now"
                f", (epoch(make_date((f.as_of // 100)::INT, (f.as_of % 100)::INT, 1) + INTERVAL 1 MONTH) - max(ce.last_es) OVER ({we})) / 86400.0 AS days_since_last_contact")
    rec_join = "LEFT JOIN ce ON ce.msisdn = f.msisdn AND ce.mi = f.mi"
    site_file = paths.FEATURES / "site_month.parquet"
    site_join, site_cols = "", ""
    if site_file.exists():
        site_cols = ", sm.* EXCLUDE (site_code, mi)"
        site_join = f"LEFT JOIN '{site_file}' sm ON sm.site_code = f.home_site AND sm.mi = f.mi"
    con.execute(
        f"""COPY (
              SELECT f.*, {ratios},
                     sos_buy / nullif(total_recharge, 0) AS sos_share,
                     total_usage_data / nullif(total_usage_data_max6, 0) AS data_vs_max6,
                     total_recharge / nullif(total_recharge_max6, 0) AS recharge_vs_max6,
                     total_usage_data / nullif(total_usage_data_mean6, 0) AS data_vs_mean6,
                     total_usage_data - total_usage_data_lag2 AS data_delta2
                     {fam_cols} {rec_cols} {site_cols}
              FROM f {fam_join} {rec_join} {site_join}
            ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)"""
    )
    rows, months = con.execute(f"SELECT count(*), count(DISTINCT as_of) FROM '{out}'").fetchone()
    chk = con.execute(
        f"""SELECT ligne_pdt, at_risk, count(*), round(100 * avg(label_next), 3)
            FROM '{out}' WHERE label_next IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2"""
    ).fetchall()
    write_log("features_customer_month", {
        "rows": rows, "months": months, "duplicate_customer_months": dup,
        "label_rate_by_line_and_at_risk": chk, "seconds": round(time.time() - t0, 1),
    })
    print(f"features rows={rows:,} months={months} duplicates={dup} {time.time() - t0:,.0f}s")
    for r in chk:
        print("  ", r)


if __name__ == "__main__":
    main()
