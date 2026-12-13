"""D10. Behaviour score per customer and month (plan Part F3), from BSS and contacts.

    python -m pipeline.scores.behaviour

100 = an active, stable customer who keeps buying and does not need to call.
Each component is classed good (100), degraded (50) or bad (0). A component that cannot be
measured (for example no baseline yet) gives its weight to the others.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, write_log


def cls(expr: str, good: float, degraded: float, higher: bool = True) -> str:
    if higher:
        return f"CASE WHEN {expr} IS NULL THEN NULL WHEN {expr} >= {good} THEN 100.0 WHEN {expr} >= {degraded} THEN 50.0 ELSE 0.0 END"
    return f"CASE WHEN {expr} IS NULL THEN NULL WHEN {expr} <= {good} THEN 100.0 WHEN {expr} <= {degraded} THEN 50.0 ELSE 0.0 END"


def weighted(weights: dict[str, float]) -> str:
    num = " + ".join(f"coalesce(b_{k} * {w}, 0)" for k, w in weights.items())
    den = " + ".join(f"(CASE WHEN b_{k} IS NOT NULL THEN {w} ELSE 0 END)" for k, w in weights.items())
    return f"({num}) / nullif({den}, 0)"


def main() -> None:
    B = thresholds()["behaviour"]
    tr, sos = B["trend_ratio"], B["sos_share"]
    con = connect()
    t0 = time.time()
    w = "PARTITION BY msisdn ORDER BY mi"
    last3 = lambda c: f"avg({c}) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW)"
    prev3 = lambda c: f"avg({c}) OVER ({w} RANGE BETWEEN 5 PRECEDING AND 3 PRECEDING)"
    sum3 = lambda c: f"sum({c}) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW)"
    con.execute(f"""
      CREATE TEMP TABLE cm AS
      SELECT msisdn, year(creation_date) * 12 + month(creation_date) AS mi, count(*) AS n
      FROM '{paths.SLIM}/complaints_meta.parquet' WHERE creation_date IS NOT NULL GROUP BY 1, 2""")
    con.execute(f"""
      CREATE TEMP TABLE b AS
      SELECT b.msisdn, b.month, (b.month // 100) * 12 + b.month % 100 AS mi, b.ligne_pdt, b.type_offre,
             TRY_CAST(b.flag_30 AS DOUBLE) AS f30, TRY_CAST(b.flag_facturation AS DOUBLE) AS ff, b.contract_status AS cs,
             CASE WHEN b.ligne_pdt = 'Mobile' THEN b.churn_mobile ELSE b.churn_max END AS churn,
             TRY_CAST(b.total_usage_data AS DOUBLE) AS du, TRY_CAST(b.usage_voix AS DOUBLE) AS uv,
             TRY_CAST(b.total_recharge AS DOUBLE) AS rc, TRY_CAST(b.revenu_total AS DOUBLE) AS rev,
             TRY_CAST(b.total_option AS DOUBLE) AS opt,
             coalesce(TRY_CAST(b.montant_achat_sos_data AS DOUBLE), 0) + coalesce(TRY_CAST(b.montant_achat_sos_voix AS DOUBLE), 0)
               + coalesce(TRY_CAST(b.montant_achat_sos_2en1 AS DOUBLE), 0) AS sos,
             coalesce(cm.n, 0) AS contacts
      FROM '{paths.SLIM}/bss_month.parquet' b
      LEFT JOIN cm ON cm.msisdn = b.msisdn AND cm.mi = (b.month // 100) * 12 + b.month % 100""")
    con.execute(f"""
      CREATE TEMP TABLE x AS
      SELECT *,
        {sum3("(CASE WHEN ligne_pdt = 'Mobile' THEN (f30 = 1 AND cs = 'a') ELSE (cs = 'a' AND ff = 1 AND churn = 0) END)::INT")} AS active_3,
        count(*) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS months_3,
        {last3('du')} / nullif({prev3('du')}, 0) AS r_data, {last3('uv')} / nullif({prev3('uv')}, 0) AS r_voice,
        {last3("CASE WHEN type_offre = 'PREPAYE' THEN rc ELSE rev END")} / nullif({prev3("CASE WHEN type_offre = 'PREPAYE' THEN rc ELSE rev END")}, 0) AS r_money,
        {sum3('sos')} AS sos_3, {sum3('rc')} AS rc_3, {sum3('(opt > 0)::INT')} AS option_months_3,
        sum((opt > 0)::INT) OVER ({w} RANGE BETWEEN 5 PRECEDING AND CURRENT ROW) AS option_months_6,
        {sum3('contacts')} AS contacts_3, max(contacts) OVER ({w} RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS contacts_max_month,
        {sum3('(contacts > 0)::INT')} AS contact_months_3,
        -- break: usage or top-up falls under half of the trailing 3-month median and stays there the next month
        (du < 0.5 * median(du) OVER ({w} RANGE BETWEEN 3 PRECEDING AND 1 PRECEDING)
           AND max(du) OVER ({w} RANGE BETWEEN 1 FOLLOWING AND 1 FOLLOWING) < 0.5 * median(du) OVER ({w} RANGE BETWEEN 3 PRECEDING AND 1 PRECEDING))::INT AS break_data
      FROM b""")
    mob, mbx = B["mobile_weights"], B["maxbox_weights"]
    out = paths.mart("behaviour_month")
    con.execute(f"""
      COPY (
        WITH c AS (
          SELECT msisdn, month, mi, ligne_pdt, months_3,
            CASE WHEN active_3 >= 3 THEN 100.0 WHEN active_3 = 2 THEN 50.0 ELSE 0.0 END AS b_activity,
            {cls("CASE WHEN ligne_pdt = 'Mobile' THEN (coalesce(r_data, r_voice) + coalesce(r_voice, r_data)) / 2 ELSE r_data END", tr['good'], tr['degraded'])} AS b_usage,
            CASE WHEN ligne_pdt = 'Mobile' THEN {cls('r_money', tr['good'], tr['degraded'])} END AS b_recharge,
            CASE WHEN ligne_pdt = 'Mobile' AND rc_3 > 0 THEN {cls('sos_3 / rc_3', sos['good'], sos['degraded'], False)} END AS b_sos,
            -- option repurchase is judged only for customers who bought an option in the last 6 months
            CASE WHEN ligne_pdt = 'Mobile' AND option_months_6 > 0 THEN (CASE WHEN option_months_3 >= 2 THEN 100.0 WHEN option_months_3 = 1 THEN 50.0 ELSE 0.0 END) END AS b_options,
            CASE WHEN contacts_3 = 0 THEN 100.0
                 WHEN contacts_max_month >= {B['multi_complainer_contacts']} OR contact_months_3 >= 2 THEN 0.0 ELSE 50.0 END AS b_complaints,
            (contacts_max_month >= {B['multi_complainer_contacts']})::INT AS multi_complainer,
            (contact_months_3 >= 2)::INT AS repeat_months, break_data, contacts_3
          FROM x
        )
        SELECT c.*, CASE WHEN ligne_pdt = 'Mobile' THEN {weighted(mob)} ELSE {weighted(mbx)} END AS behaviour
        FROM c
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    res = con.execute(f"""SELECT ligne_pdt, count(*), round(avg(behaviour), 1), round(median(behaviour), 1),
                                 round(100 * avg((behaviour < 65)::INT), 1), round(avg(b_activity), 1), round(avg(b_usage), 1),
                                 round(avg(b_recharge), 1), round(avg(b_sos), 1), round(avg(b_options), 1), round(avg(b_complaints), 1)
                          FROM '{out}' WHERE month = 202611 GROUP BY 1 ORDER BY 1""").fetchall()
    write_log("behaviour", {"november": res, "seconds": round(time.time() - t0, 1)})
    print("November: line, customers, mean, median, % under 65, activity, usage, recharge, sos, options, complaints")
    for r in res:
        print("  ", r)


if __name__ == "__main__":
    main()
