"""D13 · Root-cause triage for every measured customer below 65 (plan idea 2). Rule-based, no model.

Peers = customers whose most-used site is the same, with a QoE score; when the site has fewer than
``MIN_PEERS``, the customers of the site's delegation (``peers_level``).
1. undetermined  — fewer than 20 peers on the site (``MIN_PEERS``).
2. network       — peers are bad too (their mean QoE < 65), or the site's QoS over the SmartCare
                   window is < 65, or an incident hit the site in the window. Cause = the site's
                   most frequent probable cause.
3. device        — site fine; the customer's device model has a clearly negative mean residual
                   (own QoE − site peers' mean), measured on ≥ 50 customers over ≥ 10 healthy sites,
                   shrunk towards 0 for small samples: effect × n / (n + 50) ≤ −8 points.
4. customer_side — site and device fine, and a BSS fact explains it (no top-up in November for
                   prepaid, option stopped, line inactive in the last 30 days, Maxbox box unstable).
5. undetermined  — otherwise; the card says which data is missing.
Verdicts are "probable" and carry their evidence. Two sanity checks are logged.
"""

from __future__ import annotations

from pipeline.common import paths
from pipeline.common.db import connect, step, write
from pipeline.scores.global_score import WINDOW

MIN_PEERS, DEVICE_MIN_CUSTOMERS, DEVICE_MIN_SITES, DEVICE_EFFECT, SHRINK = 20, 50, 10, -8.0, 50
OWNERS = {"network": ("Radio team", "Curative fix: simulate it in the digital twin"),
          "device": ("Commercial", "Device or box replacement offer, configuration help"),
          "customer_side": ("Customer care", "Call back with an adapted top-up or plan offer; Maxbox diagnostic visit"),
          "undetermined": (None, "None proposed: not enough data")}


def main() -> dict[str, int]:
    con = connect()
    up = paths.SLIM / "up_agg"
    vo = paths.SLIM / "voice_agg"
    owner_case = " ".join(f"WHEN '{k}' THEN {('NULL' if o is None else repr(o))}" for k, (o, _) in OWNERS.items())
    action_case = " ".join(f"WHEN '{k}' THEN {a!r}" for k, (_, a) in OWNERS.items())
    out = {}
    with step("marts/triage"):
        out["triage"] = write(con, f"""
        WITH cs AS (SELECT * FROM read_parquet('{paths.mart('customer_scores')}')),
        top AS (
            SELECT msisdn, site_code AS top_site FROM read_parquet('{paths.mart('customer_cells')}') WHERE site_code IS NOT NULL
            GROUP BY 1, 2 QUALIFY row_number() OVER (PARTITION BY msisdn ORDER BY sum(usage_share) DESC) = 1),
        q AS (SELECT cs.msisdn, cs.qoe, t.top_site FROM cs JOIN top t USING (msisdn) WHERE cs.qoe IS NOT NULL),
        sp AS (SELECT top_site, count(*) AS n, avg(qoe) AS m FROM q GROUP BY 1),
        dl AS (SELECT ds.deleg_id, count(*) AS n, avg(q.qoe) AS m FROM q JOIN read_parquet('{paths.mart('dim_site')}') ds ON ds.site_code = q.top_site GROUP BY 1),
        site_peers AS (
            SELECT sp.top_site,
                   CASE WHEN sp.n >= {MIN_PEERS} OR dl.n IS NULL THEN sp.n ELSE dl.n END AS peers,
                   CASE WHEN sp.n >= {MIN_PEERS} OR dl.n IS NULL THEN sp.m ELSE dl.m END AS peers_qoe,
                   CASE WHEN sp.n >= {MIN_PEERS} OR dl.n IS NULL THEN 'site' ELSE 'delegation' END AS peers_level
            FROM sp LEFT JOIN read_parquet('{paths.mart('dim_site')}') ds ON ds.site_code = sp.top_site LEFT JOIN dl ON dl.deleg_id = ds.deleg_id),
        site_qos AS (
            SELECT site_code AS top_site, avg(qos) AS site_qos, mode(probable_cause) FILTER (WHERE probable_cause <> 'none') AS cause,
                   sum(incident_minutes) AS incident_minutes
            FROM read_parquet('{paths.mart('qos_site_day')}') WHERE date BETWEEN DATE '{WINDOW[0]}' AND DATE '{WINDOW[1]}' GROUP BY 1),
        device AS (
            SELECT msisdn, arg_max(device_model, n) AS device_model FROM (
                SELECT msisdn, device_model, sum(sessions) AS n FROM read_parquet('{up}/up_device/*/*.parquet', hive_partitioning = true) GROUP BY 1, 2
                UNION ALL SELECT msisdn, device_model, sum(calls) FROM read_parquet('{vo}/voice_device.parquet') GROUP BY 1, 2)
            WHERE device_model IS NOT NULL GROUP BY 1),
        resid AS (
            SELECT q.msisdn, q.qoe - p.peers_qoe AS residual, d.device_model, q.top_site,
                   (p.peers_qoe >= 65 AND coalesce(s.site_qos, 100) >= 65 AND coalesce(s.incident_minutes, 0) = 0) AS healthy_site
            FROM q JOIN site_peers p USING (top_site) LEFT JOIN site_qos s USING (top_site) LEFT JOIN device d USING (msisdn)),
        dev_effect AS (
            SELECT device_model, count(*) AS n, count(DISTINCT top_site) AS sites, avg(residual) AS mean_residual,
                   avg(residual) * count(*) / (count(*) + {SHRINK}) AS shrunk
            FROM resid WHERE healthy_site AND device_model IS NOT NULL GROUP BY 1),
        bss AS (
            SELECT msisdn, type_offre, coalesce(total_recharge, 0) AS recharge, coalesce(total_option, 0) AS opt, flag_30
            FROM read_parquet('{paths.slim('bss_month')}') WHERE month = 202611),
        opt_prev AS (SELECT msisdn, max(coalesce(total_option, 0)) AS opt_prev FROM read_parquet('{paths.slim('bss_month')}') WHERE month BETWEEN 202608 AND 202610 GROUP BY 1),
        low AS (
            SELECT cs.msisdn, cs.product, cs.qoe, cs.global, cs.access_stability, t.top_site,
                   p.peers, p.peers_qoe, p.peers_level, s.site_qos, s.cause, s.incident_minutes, r.residual, r.device_model,
                   de.n AS device_n, de.sites AS device_sites, de.mean_residual AS device_mean_residual, de.shrunk AS device_effect,
                   b.type_offre, b.recharge, b.opt, b.flag_30, op.opt_prev
            FROM cs LEFT JOIN top t USING (msisdn) LEFT JOIN site_peers p ON p.top_site = t.top_site
            LEFT JOIN site_qos s ON s.top_site = t.top_site LEFT JOIN resid r USING (msisdn)
            LEFT JOIN dev_effect de ON de.device_model = r.device_model
            LEFT JOIN bss b USING (msisdn) LEFT JOIN opt_prev op USING (msisdn)
            WHERE cs.state = 'measured' AND cs.global < 65),
        v AS (
            SELECT *,
              CASE
                WHEN coalesce(peers, 0) < {MIN_PEERS} THEN 'undetermined'
                WHEN peers_qoe < 65 OR coalesce(site_qos, 100) < 65 OR coalesce(incident_minutes, 0) > 0 THEN 'network'
                WHEN device_n >= {DEVICE_MIN_CUSTOMERS} AND device_sites >= {DEVICE_MIN_SITES} AND device_effect <= {DEVICE_EFFECT} THEN 'device'
                WHEN (type_offre = 'PREPAYE' AND recharge = 0) OR (coalesce(opt_prev, 0) > 0 AND opt = 0) OR flag_30 = 0
                     OR (product = 'maxbox' AND access_stability < 65) THEN 'customer_side'
                ELSE 'undetermined' END AS verdict
            FROM low)
        SELECT msisdn, verdict, CASE verdict {owner_case} END AS owner, CASE verdict {action_case} END AS action,
               CASE WHEN verdict = 'network' THEN coalesce(cause, 'none') END AS network_cause,
               top_site, peers, round(peers_qoe, 1) AS peers_qoe, peers_level, round(site_qos, 1) AS site_qos, incident_minutes,
               round(residual, 1) AS residual, device_model, device_n, round(device_effect, 1) AS device_effect,
               CASE WHEN verdict = 'customer_side' THEN
                   concat_ws('; ',
                     CASE WHEN type_offre = 'PREPAYE' AND recharge = 0 THEN 'no top-up in November' END,
                     CASE WHEN coalesce(opt_prev, 0) > 0 AND opt = 0 THEN 'option bought in Aug–Oct, none in November' END,
                     CASE WHEN flag_30 = 0 THEN 'line inactive in the last 30 days' END,
                     CASE WHEN product = 'maxbox' AND access_stability < 65 THEN 'box serving cell unstable' END) END AS bss_fact,
               CASE WHEN verdict = 'undetermined' AND coalesce(peers, 0) < {MIN_PEERS} THEN 'fewer than {MIN_PEERS} measured peers on the most-used site and its delegation'
                    WHEN verdict = 'undetermined' THEN 'site and device fine, no BSS reason found' END AS missing
        FROM v""", paths.mart("triage"))
    print(con.execute(f"SELECT verdict, count(*), round(avg(site_qos),1), round(avg(peers_qoe),1) FROM read_parquet('{paths.mart('triage')}') GROUP BY 1 ORDER BY 2 DESC").fetchall())
    # Sanity check 2 (plan idea 2): technical complaints in the window should be more frequent among network verdicts.
    print(con.execute(f"""SELECT t.verdict, round(avg((c.n > 0)::INT), 3) AS share_with_technical_complaint
        FROM read_parquet('{paths.mart('triage')}') t LEFT JOIN (
            SELECT msisdn, count(*) n FROM read_parquet('{paths.mart('complaints')}') WHERE family = 'technical' AND creation_date >= TIMESTAMP '2026-10-01' GROUP BY 1) c USING (msisdn)
        GROUP BY 1 ORDER BY 2 DESC""").fetchall())
    return out


if __name__ == "__main__":
    main()
