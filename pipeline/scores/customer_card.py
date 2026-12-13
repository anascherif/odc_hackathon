"""One row per customer with everything the scorecard shows, so a screen needs a single read.

    python -m pipeline.scores.customer_card

customer_card = customer_scores + triage verdict + December churn risk and reasons + priority in dinars
              + segment (task T4) + trajectory profile and break month + bad-start flag + silent-sufferer flag.
"""
from __future__ import annotations

import time

import yaml

from pipeline.common import paths
from pipeline.common.db import connect, write_log


def main() -> None:
    con = connect(threads=4)
    t0 = time.time()
    M, F = paths.MARTS, paths.FEATURES
    seg = yaml.safe_load((paths.REPO / "models" / "segmentation" / "segments.yaml").read_text())["segments"]
    con.execute("CREATE TEMP TABLE segdef (segment VARCHAR, segment_who VARCHAR, segment_action VARCHAR)")
    con.executemany("INSERT INTO segdef VALUES (?, ?, ?)", [(k, v["who"], v["action"]) for k, v in seg.items()])
    out = paths.mart("customer_card")
    con.execute(f"""
      COPY (
        SELECT s.*, d.gov_id, d.gov_name, d.deleg_id, d.deleg_name,
               t.verdict, t.peer_qoe, t.peers, t.residual AS gap_to_peers, t.device_brand, t.device_model, t.device_flagged,
               CASE t.verdict WHEN 'network' THEN 'Radio team' WHEN 'device' THEN 'Commercial' WHEN 'customer_side' THEN 'Customer care' END AS owner,
               CASE t.verdict WHEN 'network' THEN 'Curative fix on the site, simulated in the digital twin'
                              WHEN 'device' THEN 'Device or box replacement offer, configuration help'
                              WHEN 'customer_side' THEN 'Call back; adapted top-up or plan offer; Maxbox diagnostic visit' END AS recommended_action,
               c.churn_p, c.at_risk AS can_churn_next_month, c.churn_reasons, c.churn_rank_pct,
               p.value_month_tnd, p.value_is_assumed, p.gravity, p.priority_tnd,
               g.segment, sd.segment_who, sd.segment_action, g.risk AS complaint_risk_rank,
               tr.profile AS trajectory, tr.break_month,
               coalesce(b.bad_start, 0) AS bad_start, b.reasons AS bad_start_reasons,
               (ss.msisdn IS NOT NULL)::INT AS silent_sufferer
        FROM '{M}/customer_scores.parquet' s
        LEFT JOIN '{M}/dim_site.parquet' d USING (site_code)
        LEFT JOIN '{M}/triage.parquet' t USING (msisdn)
        LEFT JOIN '{M}/churn_scores.parquet' c USING (msisdn)
        LEFT JOIN '{M}/priority_customers.parquet' p USING (msisdn)
        LEFT JOIN '{F}/segment_risk.parquet' g USING (msisdn)
        LEFT JOIN segdef sd USING (segment)
        LEFT JOIN '{M}/trajectories.parquet' tr USING (msisdn)
        LEFT JOIN '{M}/bad_starts.parquet' b USING (msisdn)
        LEFT JOIN '{M}/silent_sufferers.parquet' ss USING (msisdn)
      ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
    n, dup = con.execute(f"SELECT count(*), count(*) - count(DISTINCT msisdn) FROM '{out}'").fetchone()
    cov = con.execute(f"""SELECT product, count(*), count(segment), count(trajectory), sum(bad_start), sum(silent_sufferer), count(churn_p), count(verdict)
                          FROM '{out}' WHERE in_bss = 1 GROUP BY 1 ORDER BY 1""").fetchall()
    write_log("customer_card", {"rows": n, "duplicates": dup, "coverage": cov, "seconds": round(time.time() - t0, 1)})
    print(f"customer_card rows={n:,} duplicates={dup}")
    print("product, BSS customers, with segment, with trajectory, bad starts, silent sufferers, with churn risk, with verdict"); [print("  ", r) for r in cov]


if __name__ == "__main__":
    main()
