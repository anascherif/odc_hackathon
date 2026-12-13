"""D13. Root-cause triage: for each customer with a bad QoE, where the problem most probably sits.

    python -m pipeline.insights.triage

Peer comparison on the cells the customer really used:
    residual = own QoE - QoE of the other customers on the same cells (weighted by the customer's sessions)
Verdicts (always "probable", each with its evidence):
    network        the other customers on those cells are bad too, or the network score there is low
    device         the place is fine, and this device model does worse than same-cell peers across many sites
    customer_side  the place is fine and the device model is fine elsewhere
    undetermined   too few peers to compare with
Comparing with same-cell peers, not with the national mean, keeps a cheap handset that is common
in poorly covered areas from being blamed for the coverage.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, write_log

ACTIONS = {
    "network": ("Radio team", "Curative fix on the site, simulated in the digital twin"),
    "device": ("Commercial", "Device or box replacement offer, configuration help"),
    "customer_side": ("Customer care", "Call back; adapted top-up or plan offer; Maxbox diagnostic visit"),
    "undetermined": (None, None),
}


def main() -> None:
    T = thresholds()["triage"]
    con = connect()
    t0 = time.time()
    M = paths.MARTS
    con.execute(f"""
      CREATE TEMP TABLE cs AS
      SELECT s.msisdn, s.product, s.cell, s.sessions, q.qoe
      FROM '{M}/customer_cell_sessions.parquet' s JOIN '{M}/customer_qoe.parquet' q USING (msisdn) WHERE q.qoe IS NOT NULL""")
    # per cell: customers and session-weighted QoE, so that one customer can be taken out
    con.execute("""
      CREATE TEMP TABLE cell AS
      SELECT product, cell, count(*) AS n, sum(sessions * qoe) AS sq, sum(sessions) AS ss, sum(qoe) AS q_sum,
             sum((qoe < 65)::INT) AS n_bad
      FROM cs GROUP BY 1, 2""")
    con.execute("""
      CREATE TEMP TABLE peer AS
      SELECT cs.msisdn, any_value(cs.product) AS product,
             sum(cs.sessions * (c.q_sum - cs.qoe) / nullif(c.n - 1, 0)) / nullif(sum(cs.sessions) FILTER (c.n > 1), 0) AS peer_qoe,
             sum(cs.sessions * (c.n_bad - (cs.qoe < 65)::INT) * 1.0 / nullif(c.n - 1, 0)) / nullif(sum(cs.sessions) FILTER (c.n > 1), 0) AS peer_bad_share,
             sum(cs.sessions * (c.n - 1)) / sum(cs.sessions) AS peers, any_value(cs.qoe) AS qoe
      FROM cs JOIN cell c USING (product, cell) GROUP BY 1""")
    # device effect: mean gap to same-cell peers, shrunk for small samples
    con.execute(f"""
      CREATE TEMP TABLE dev AS
      SELECT p.product, d.device_model, any_value(d.device_brand) AS device_brand, count(*) AS customers,
             count(DISTINCT s.site_code) AS sites, avg(p.qoe - p.peer_qoe) AS raw_gap,
             sum(p.qoe - p.peer_qoe) / (count(*) + {T['device_shrink']}) AS effect
      FROM peer p JOIN '{M}/customer_device.parquet' d USING (msisdn)
      LEFT JOIN '{M}/customer_scores.parquet' s USING (msisdn)
      WHERE p.peer_qoe IS NOT NULL AND d.device_model IS NOT NULL GROUP BY 1, 2""")
    con.execute(f"""
      COPY (SELECT *, (customers >= {T['device_min_customers']} AND sites >= {T['device_min_sites']} AND effect <= {T['device_effect_below']})::INT AS flagged
            FROM dev) TO '{M}/device_effects.parquet' (FORMAT parquet)""")
    out = paths.mart("triage")
    con.execute(f"""
      COPY (
        WITH j AS (
          SELECT s.msisdn, s.customer_ref, s.product, s.site_code, s.qoe, s.qos, s.qos_source, s.contract_status, s.b_activity, s.b_usage,
                 p.peer_qoe, p.peer_bad_share, p.peers, s.qoe - p.peer_qoe AS residual,
                 d.device_brand, d.device_model, e.effect AS device_effect, e.customers AS device_customers,
                 coalesce(e.flagged, 0) AS device_flagged
          FROM '{M}/customer_scores.parquet' s
          LEFT JOIN peer p USING (msisdn)
          LEFT JOIN '{M}/customer_device.parquet' d ON d.msisdn = s.msisdn AND d.product = s.product
          LEFT JOIN '{M}/device_effects.parquet' e ON e.product = s.product AND e.device_model = d.device_model
          WHERE s.qoe < {T['bad_qoe']}
        )
        SELECT j.*,
          CASE WHEN peers IS NULL OR peers < {T['min_peers']} THEN 'undetermined'
               WHEN peer_qoe < {T['peers_bad_below']} OR qos < {T['qos_bad_below']} OR peer_bad_share >= 0.35 THEN 'network'
               WHEN device_flagged = 1 THEN 'device'
               ELSE 'customer_side' END AS verdict
        FROM j
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    split = con.execute(f"SELECT product, verdict, count(*), round(avg(qoe), 1), round(avg(peer_qoe), 1), round(avg(qos), 1) FROM '{out}' GROUP BY 1, 2 ORDER BY 1, 3 DESC").fetchall()
    flagged = con.execute(f"SELECT product, device_brand, device_model, customers, sites, round(effect, 1) FROM '{M}/device_effects.parquet' WHERE flagged = 1 ORDER BY effect LIMIT 12").fetchall()
    # sanity check: network verdicts should sit on places with a lower network score
    sanity = con.execute(f"SELECT verdict, round(avg(qos), 2), round(avg(peer_bad_share), 3) FROM '{out}' GROUP BY 1").fetchall()
    write_log("triage", {"split": split, "flagged_devices": flagged, "sanity": sanity, "seconds": round(time.time() - t0, 1)})
    print("product, verdict, customers, own QoE, peers' QoE, QoS")
    for r in split:
        print("  ", r)
    print("flagged device models:", flagged)
    print("sanity (verdict, mean QoS, peers' bad share):", sanity)


if __name__ == "__main__":
    main()
