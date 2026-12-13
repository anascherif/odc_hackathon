"""D10 · Behaviour score per customer and month (plan Part F3), value and value segment.

100 = an active, stable customer who keeps buying and does not need to call. For month t,
"last 3" is t-2..t and "previous 3" is t-5..t-3 of the same customer. A component with
no evidence is left out and the weights are renormalised over the others.

Option repurchase is scored only for customers who bought an option in the previous
3 months (otherwise a customer who never buys options would be penalised).

New customers (lifetime ≤ 3) have no own baseline: their trend components are left out
and ``is_new`` is set (plan idea 9 compares them with cohorts; that is a later stage).
The behaviour score is not a churn feature (plan F3).
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.config import band_sql, thresholds
from pipeline.common.db import connect, step, write


def main() -> dict[str, int]:
    con = connect()
    cfg = thresholds()["behaviour"]
    tr, sos = cfg["trend_ratio"], cfg["sos_share"]
    wm, wx = cfg["mobile_weights"], cfg["maxbox_weights"]
    new_max = cfg["new_customer_max_lifetime"]["value"]

    def ratio(col: str) -> str:
        return f"CASE WHEN prev_{col} > 0 THEN last_{col} / prev_{col} END"

    def count_band(expr: str, good: int, degraded: int) -> str:
        return f"CASE WHEN ({expr}) >= {good} THEN 1.0 WHEN ({expr}) >= {degraded} THEN 0.5 ELSE 0.0 END"

    out = {}
    with step("marts/behaviour_month"):
        out["behaviour_month"] = write(con, f"""
        WITH b AS (
            SELECT msisdn, product, type_offre, month, life_time,
                   (month // 100) * 12 + (month % 100) AS mi,
                   (flag_30 = 1 AND contract_status = 'a')::INT AS active_m,
                   (contract_status = 'a' AND flag_facturation = 1 AND coalesce(churn_max, 0) = 0)::INT AS billing_m,
                   coalesce(total_usage_data, 0) AS data, coalesce(usage_voix, 0) AS voice,
                   CASE WHEN type_offre = 'PREPAYE' THEN coalesce(total_recharge, 0) ELSE coalesce(revenu_total, 0) END AS topup,
                   coalesce(montant_achat_sos_data, 0) + coalesce(montant_achat_sos_voix, 0) + coalesce(montant_achat_sos_2en1, 0) AS sos,
                   coalesce(total_recharge, 0) AS recharge,
                   (coalesce(total_option, 0) > 0)::INT AS option_m
            FROM read_parquet('{paths.slim('bss_month')}')),
        flags AS (
            SELECT msisdn, (CAST(left(month, 4) AS INT)) * 12 + CAST(right(month, 2) AS INT) AS mi,
                   contacts, multi_complainer OR unresolved AS hard
            FROM read_parquet('{paths.mart('complaint_flags')}')),
        w AS (
            SELECT b.*,
              sum(active_m) OVER w3 AS active3, sum(billing_m) OVER w3 AS billing3, sum(option_m) OVER w3 AS option3,
              sum(option_m) OVER p3 AS option_prev3,
              sum(data) OVER w3 AS last_data, sum(data) OVER p3 AS prev_data,
              sum(voice) OVER w3 AS last_voice, sum(voice) OVER p3 AS prev_voice,
              sum(topup) OVER w3 AS last_topup, sum(topup) OVER p3 AS prev_topup,
              sum(sos) OVER w3 AS sos3, sum(recharge) OVER w3 AS recharge3,
              count(*) OVER p3 AS prev_months
            FROM b
            WINDOW w3 AS (PARTITION BY msisdn ORDER BY mi RANGE BETWEEN 2 PRECEDING AND CURRENT ROW),
                   p3 AS (PARTITION BY msisdn ORDER BY mi RANGE BETWEEN 5 PRECEDING AND 3 PRECEDING)),
        c AS (
            SELECT w.*,
              (SELECT coalesce(sum(f.contacts), 0) FROM flags f WHERE f.msisdn = w.msisdn AND f.mi BETWEEN w.mi - 2 AND w.mi) AS contacts3,
              (SELECT coalesce(bool_or(f.hard), false) FROM flags f WHERE f.msisdn = w.msisdn AND f.mi BETWEEN w.mi - 2 AND w.mi) AS hard3
            FROM w),
        notes AS (
            SELECT msisdn, product, month, life_time, life_time <= {new_max} AS is_new,
              active3, contacts3, hard3,
              {count_band('active3', 3, 2)} AS n_activity,
              {count_band('billing3', 3, 2)} AS n_activity_billing,
              CASE WHEN life_time <= {new_max} OR prev_months = 0 THEN NULL ELSE
                {band_sql(f"CASE WHEN product = 'maxbox' THEN {ratio('data')} ELSE (coalesce({ratio('data')}, {ratio('voice')}) + coalesce({ratio('voice')}, {ratio('data')})) / 2 END", tr)} END AS n_usage_trend,
              CASE WHEN life_time <= {new_max} OR prev_months = 0 THEN NULL ELSE {band_sql(ratio('topup'), tr)} END AS n_topup_trend,
              CASE WHEN recharge3 > 0 THEN {band_sql('sos3 / recharge3', sos)} WHEN sos3 > 0 THEN 0.0 END AS n_sos,
              -- repurchase is measured only for customers who bought options in the previous 3 months
              CASE WHEN coalesce(option_prev3, 0) > 0 THEN {count_band('option3', 2, 1)} END AS n_option,
              CASE WHEN hard3 THEN 0.0 WHEN contacts3 > 0 THEN 0.5 ELSE 1.0 END AS n_complaint
            FROM c)
        SELECT *,
          round(100 * CASE WHEN product = 'maxbox' THEN
              (coalesce({wx['activity_billing']} * n_activity_billing, 0) + coalesce({wx['usage_trend']} * n_usage_trend, 0) + coalesce({wx['complaint_pressure']} * n_complaint, 0))
              / nullif(({wx['activity_billing']} * (n_activity_billing IS NOT NULL)::INT + {wx['usage_trend']} * (n_usage_trend IS NOT NULL)::INT + {wx['complaint_pressure']} * (n_complaint IS NOT NULL)::INT), 0)
            ELSE
              (coalesce({wm['activity']} * n_activity, 0) + coalesce({wm['usage_trend']} * n_usage_trend, 0) + coalesce({wm['topup_trend']} * n_topup_trend, 0)
               + coalesce({wm['sos_dependence']} * n_sos, 0) + coalesce({wm['option_repurchase']} * n_option, 0) + coalesce({wm['complaint_pressure']} * n_complaint, 0))
              / nullif(({wm['activity']} * (n_activity IS NOT NULL)::INT + {wm['usage_trend']} * (n_usage_trend IS NOT NULL)::INT + {wm['topup_trend']} * (n_topup_trend IS NOT NULL)::INT
               + {wm['sos_dependence']} * (n_sos IS NOT NULL)::INT + {wm['option_repurchase']} * (n_option IS NOT NULL)::INT + {wm['complaint_pressure']} * (n_complaint IS NOT NULL)::INT), 0)
          END, 1) AS behaviour
        FROM notes""", paths.mart("behaviour_month"))

    prices = thresholds()["maxbox_monthly_price_tnd"]
    price_case = " ".join(f"WHEN '{k}' THEN {v['value']}" for k, v in prices.items() if k != "default")
    with step("marts/customer_value"):
        out["customer_value"] = write(con, f"""
        WITH b AS (SELECT * FROM read_parquet('{paths.slim('bss_month')}')),
        mob AS (
            SELECT msisdn, avg(revenu_total) AS value_month FROM (
                SELECT msisdn, revenu_total, row_number() OVER (PARTITION BY msisdn ORDER BY month DESC) AS r
                FROM b WHERE product = 'mobile' AND contract_status = 'a') WHERE r <= 3 GROUP BY 1),
        last AS (SELECT * FROM b QUALIFY row_number() OVER (PARTITION BY msisdn ORDER BY month DESC) = 1),
        v AS (
            SELECT l.msisdn, l.product,
                   CASE WHEN l.product = 'maxbox' THEN CASE l.offer_name {price_case} ELSE {prices['default']['value']} END
                        ELSE coalesce(m.value_month, 0) END AS value_month,
                   CASE WHEN l.product = 'maxbox' THEN 'offer_price_assumption' ELSE 'revenu_total_last3_active' END AS value_source
            FROM last l LEFT JOIN mob m USING (msisdn))
        SELECT *, CASE ntile(3) OVER (PARTITION BY product ORDER BY value_month, msisdn) WHEN 1 THEN 'low' WHEN 2 THEN 'medium' ELSE 'high' END AS value_segment
        FROM v""", paths.mart("customer_value"))

    print(con.execute(f"""SELECT product, month, count(*) n, round(avg(behaviour),1) mean, round(quantile_cont(behaviour, 0.1),1) p10,
        count_if(behaviour < 65) / count(*) AS share_below_65 FROM read_parquet('{paths.mart('behaviour_month')}')
        WHERE month >= 202609 GROUP BY ALL ORDER BY 1, 2""").df().to_string())
    return out


if __name__ == "__main__":
    main()
