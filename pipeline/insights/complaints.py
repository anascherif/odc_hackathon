"""D11. Complaints table and indicators (brief M5).

    python -m pipeline.insights.complaints

complaints            one row per contact: family, where the family comes from, typology when known, measurement check
complaint_kpi_month   product x month: contacts, typed complaints by family, rate per 1,000 customers,
                      multi-complainers and unresolved customers (the brief's definitions)

Families. The lot has no complaint text. A contact is typed when the organisers typed it (task labels,
CRM columns) or when it belongs to the contact-reason task's test set (family predicted by our model).
Every other contact is "untyped": it is counted in volumes but in no family.
Multi-complainer: 3 or more contacts of the same family in one month.
Unresolved: contacts of the same family (mobile: same typology when known) in two consecutive months.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.db import connect, write_log


def main() -> None:
    con = connect(threads=4)
    t0 = time.time()
    S, M, F = paths.SLIM, paths.MARTS, paths.FEATURES
    con.execute(f"""
      CREATE TEMP TABLE fam AS
      SELECT contact_id, family, CASE family_source WHEN 'model' THEN 'predicted by our model' WHEN 'crm' THEN 'CRM' ELSE 'typed by the organisers' END AS family_source
      FROM '{F}/contact_family.parquet'
      UNION ALL
      SELECT contact_id, CASE WHEN typologie LIKE 'RET%' THEN 'technique' WHEN typologie LIKE 'RES%' THEN 'resiliation' ELSE 'commerciale' END, 'CRM'
      FROM '{S}/task_typology_train.parquet' WHERE contact_id NOT IN (SELECT contact_id FROM '{F}/contact_family.parquet')
      UNION ALL
      SELECT contact_id, 'autre', 'CRM' FROM '{S}/complaints_meta.parquet'
      WHERE type_reclamation = 'autre' AND contact_id NOT IN (SELECT contact_id FROM '{F}/contact_family.parquet')
            AND contact_id NOT IN (SELECT contact_id FROM '{S}/task_typology_train.parquet')""")
    con.execute(f"""
      COPY (
        SELECT c.contact_id, cs.customer_ref, c.msisdn, c.product, c.creation_date, year(c.creation_date) * 100 + month(c.creation_date) AS month,
               coalesce(f.family, 'untyped') AS family, coalesce(f.family_source, 'none') AS family_source,
               coalesce(c.typologie, t.typologie) AS typology, k.check_result, k.confirmed_by,
               cs.site_code, d.gov_id, d.gov_name, d.deleg_id, d.deleg_name
        FROM '{S}/complaints_meta.parquet' c
        LEFT JOIN fam f USING (contact_id)
        LEFT JOIN '{S}/task_typology_train.parquet' t USING (contact_id)
        LEFT JOIN '{M}/complaint_check.parquet' k USING (contact_id)
        LEFT JOIN '{M}/customer_scores.parquet' cs ON cs.msisdn = c.msisdn
        LEFT JOIN '{M}/dim_site.parquet' d ON d.site_code = cs.site_code
        WHERE c.creation_date IS NOT NULL
      ) TO '{M}/complaints.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    # customer x month x family
    con.execute(f"""
      CREATE TEMP TABLE cmf AS
      SELECT msisdn, product, month, (month // 100) * 12 + month % 100 AS mi, family, count(*) AS n
      FROM '{M}/complaints.parquet' WHERE family NOT IN ('untyped', 'autre') GROUP BY 1, 2, 3, 4, 5""")
    con.execute("""
      CREATE TEMP TABLE flags AS
      SELECT a.msisdn, a.product, a.month, max((a.n >= 3)::INT) AS multi_complainer,
             max((b.msisdn IS NOT NULL)::INT) AS unresolved
      FROM cmf a LEFT JOIN cmf b ON b.msisdn = a.msisdn AND b.family = a.family AND b.mi = a.mi - 1
      GROUP BY 1, 2, 3""")
    con.execute(f"COPY flags TO '{M}/complaint_flags.parquet' (FORMAT parquet)")
    con.execute(f"""
      COPY (
        WITH base AS (SELECT CASE WHEN ligne_pdt = 'Mobile' THEN 'mobile' ELSE 'maxbox' END AS product, month, count(*) AS customers
                      FROM '{S}/bss_month.parquet' GROUP BY 1, 2),
        c AS (SELECT product, month, count(*) AS contacts, count(*) FILTER (family NOT IN ('untyped', 'autre')) AS typed_complaints,
                     count(*) FILTER (family = 'technique') AS technical, count(*) FILTER (family = 'commerciale') AS commercial,
                     count(*) FILTER (family = 'resiliation') AS termination, count(*) FILTER (family = 'untyped') AS untyped,
                     count(DISTINCT msisdn) AS customers_contacting
              FROM '{M}/complaints.parquet' GROUP BY 1, 2),
        f AS (SELECT product, month, sum(multi_complainer) AS multi_complainers, sum(unresolved) AS unresolved FROM flags GROUP BY 1, 2)
        SELECT c.*, base.customers, 1000.0 * c.contacts / base.customers AS contacts_per_1000,
               1000.0 * c.technical / base.customers AS technical_per_1000,
               coalesce(f.multi_complainers, 0) AS multi_complainers, coalesce(f.unresolved, 0) AS unresolved
        FROM c LEFT JOIN base USING (product, month) LEFT JOIN f USING (product, month) ORDER BY 1, 2
      ) TO '{M}/complaint_kpi_month.parquet' (FORMAT parquet)""")
    fam = con.execute(f"SELECT product, family, family_source, count(*) FROM '{M}/complaints.parquet' GROUP BY 1, 2, 3 ORDER BY 1, 4 DESC").fetchall()
    kpi = con.execute(f"""SELECT product, month, contacts, typed_complaints, technical, round(contacts_per_1000, 1), round(technical_per_1000, 1), multi_complainers, unresolved
                          FROM '{M}/complaint_kpi_month.parquet' WHERE month >= 202608 ORDER BY 1, 2""").fetchall()
    write_log("complaints", {"families": fam, "kpi_last_months": kpi, "seconds": round(time.time() - t0, 1)})
    print("product, family, source, contacts"); [print("  ", r) for r in fam]
    print("product, month, contacts, typed complaints, technical, contacts per 1,000, technical per 1,000, multi-complainers, unresolved"); [print("  ", r) for r in kpi]


if __name__ == "__main__":
    main()
