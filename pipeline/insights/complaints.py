"""D11 · Complaint families and the brief's two indicators.

Family of each contact (technical / commercial / termination / other), from the best
source available, recorded in ``label_source``:

1. ``crm``   — ``type_reclamation`` filled in the CRM (about 2 % of contacts).
2. ``task``  — label of the contact-reason task file (``t3_contact_reason/train.csv``).
3. ``model`` — prediction of the team's complaint classifier, when ``data/slim/complaint_predictions.parquet``
               exists (AI track, task M3/M4).
4. ``rule``  — explicit keyword rules on ``motif`` (no model, no LLM; listed in ``MOTIF_RULES``).
5. ``unclassified`` otherwise.

Indicators (brief, section 8):
- multi-complainer: 3 or more contacts of the same family in the same month;
- unresolved: contacts with the same typology (family when typology is empty) in 2 or more consecutive months.
No text column is written to the marts.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, step, write

# First matching rule wins. Patterns are matched on lower-case, accent-stripped motif.
MOTIF_RULES = [
    ("termination", ["resiliation", "resilier", "retention"]),
    ("technical", ["connexion", "lenteur", "deconnexion", "navigation", "reseau", "couverture", "debit internet",
                   "signal", "coupure", "echec reception", "echec emission", "appel", "sms", "flybox", "fixbox",
                   "assistance internet", "installation", "4g", "5g box", "panne"]),
    ("commercial", ["solde", "facture", "recharge", "offre", "option", "paiement", "service", "isms", "blacklist",
                    "carte", "puk", "migrer", "migration", "promesse", "roaming", "bonus", "forfait", "debite"]),
    ("other", ["information", "info", "suggestion", "reclamation fondee"]),
]


def _rules_sql(col: str) -> str:
    whens = []
    for family, words in MOTIF_RULES:
        cond = " OR ".join(f"{col} LIKE '%{w}%'" for w in words)
        whens.append(f"WHEN {cond} THEN '{family}'")
    return "CASE " + " ".join(whens) + " ELSE NULL END"


def main() -> dict[str, int]:
    con = connect()
    t = thresholds()["complaints"]
    pred = paths.slim("complaint_predictions")
    pred_join = (f"LEFT JOIN read_parquet('{pred}') p USING (contact_id)" if pred.exists()
                 else "LEFT JOIN (SELECT NULL::VARCHAR AS contact_id, NULL::VARCHAR AS family, NULL::VARCHAR AS category) p USING (contact_id)")
    motif = "lower(strip_accents(coalesce(c.motif, '')))"
    out = {}
    with step("marts/complaints"):
        out["complaints"] = write(con, f"""
            WITH base AS (
                SELECT c.contact_id, c.msisdn, c.creation_date, c.product, c.typologie, c.type_reclamation,
                       c.plusieurs_lignes, c.site_mentionne,
                       CASE c.type_reclamation WHEN 'Réclamation technique' THEN 'technical'
                            WHEN 'Réclamation commerciale' THEN 'commercial' WHEN 'Résiliation' THEN 'termination'
                            WHEN 'autre' THEN 'other' END AS f_crm,
                       CASE t.type_reclamation WHEN 'technique' THEN 'technical' WHEN 'commerciale' THEN 'commercial'
                            WHEN 'resiliation' THEN 'termination' WHEN 'autre' THEN 'other' END AS f_task,
                       t.label_source AS task_label_source,
                       p.family AS f_model, p.category,
                       {_rules_sql(motif)} AS f_rule
                FROM read_parquet('{paths.slim('complaints_meta')}') c
                LEFT JOIN read_parquet('{paths.slim('task_contact_train')}') t USING (contact_id)
                {pred_join})
            SELECT contact_id, msisdn, creation_date, CAST(creation_date AS DATE) AS day,
                   strftime(creation_date, '%Y-%m') AS month, product, typologie,
                   plusieurs_lignes, site_mentionne, category,
                   coalesce(f_crm, f_task, f_model, f_rule, 'unclassified') AS family,
                   CASE WHEN f_crm IS NOT NULL THEN 'crm' WHEN f_task IS NOT NULL THEN 'task'
                        WHEN f_model IS NOT NULL THEN 'model' WHEN f_rule IS NOT NULL THEN 'rule'
                        ELSE 'unclassified' END AS label_source
            FROM base""", paths.mart("complaints"))
    with step("marts/complaint_flags"):
        out["complaint_flags"] = write(con, f"""
            WITH c AS (SELECT * FROM read_parquet('{paths.mart('complaints')}')),
            fam_month AS (SELECT msisdn, month, family, count(*) AS n FROM c GROUP BY ALL),
            typo AS (SELECT msisdn, month, coalesce(typologie, family) AS typ FROM c WHERE coalesce(typologie, family) <> 'unclassified' GROUP BY ALL),
            streak AS (
                SELECT msisdn, month, typ,
                       lag(month) OVER (PARTITION BY msisdn, typ ORDER BY month) AS prev_month FROM typo),
            unresolved AS (
                SELECT msisdn, month, true AS unresolved FROM streak
                WHERE prev_month IS NOT NULL
                  AND strptime(month || '-01', '%Y-%m-%d') = strptime(prev_month || '-01', '%Y-%m-%d') + INTERVAL 1 MONTH
                GROUP BY ALL)
            SELECT m.msisdn, m.month,
                   sum(m.n) AS contacts,
                   sum(m.n) FILTER (WHERE family = 'technical') AS technical,
                   coalesce(max(m.n) FILTER (WHERE m.family <> 'unclassified'), 0) >= {t['multi_complainer_contacts_same_type_month']['value']} AS multi_complainer,
                   coalesce(any_value(u.unresolved), false) AS unresolved
            FROM fam_month m LEFT JOIN unresolved u USING (msisdn, month)
            GROUP BY m.msisdn, m.month""", paths.mart("complaint_flags"))
    print(con.execute(f"SELECT label_source, family, count(*) FROM read_parquet('{paths.mart('complaints')}') GROUP BY ALL ORDER BY 1, 3 DESC").df().to_string())
    print(con.execute(f"SELECT count_if(multi_complainer), count_if(unresolved), count(*) FROM read_parquet('{paths.mart('complaint_flags')}')").fetchall())
    return out


if __name__ == "__main__":
    main()
