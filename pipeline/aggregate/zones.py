"""D16. Zone aggregates for the map and the side panels. Every figure is an aggregate of customer_scores.

    python -m pipeline.aggregate.zones

One row per (level, zone, product) with product in mobile / maxbox / all.
Levels: national, governorate, delegation, site. A customer belongs to the site they used most
(session data), else to their home site (BSS). Colour bucket = share of MEASURED customers below 65.
Mobile is a sample: its counts are sample counts, to be shown as rates.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.config import thresholds
from pipeline.common.db import connect, write_log

BUCKET = ("CASE WHEN measured = 0 THEN 'not_evaluated' WHEN share_below_65 < 0.10 THEN 'lt10' "
          "WHEN share_below_65 < 0.20 THEN '10_20' WHEN share_below_65 < 0.35 THEN '20_35' ELSE 'ge35' END")


def main() -> None:
    thr = thresholds()["grid"]["degraded"]
    con = connect()
    t0 = time.time()
    M = paths.MARTS
    con.execute(f"""
      CREATE TEMP TABLE c AS
      SELECT s.*, d.gov_id, d.gov_name, d.deleg_id, d.deleg_name, t.verdict
      FROM '{M}/customer_scores.parquet' s
      LEFT JOIN '{M}/dim_site.parquet' d USING (site_code)
      LEFT JOIN '{M}/triage.parquet' t USING (msisdn)""")
    metrics = f"""
      count(*) AS customers,
      count(*) FILTER (state = 'measured') AS measured,
      count(*) FILTER (state = 'partial') AS partial,
      count(*) FILTER (state = 'measured' AND global < {thr}) AS below_65,
      count(*) FILTER (state = 'measured' AND global < {thr}) * 1.0 / nullif(count(*) FILTER (state = 'measured'), 0) AS share_below_65,
      avg(global) FILTER (state = 'measured') AS mean_score,
      count(qoe) AS qoe_measured,
      count(*) FILTER (qoe < {thr}) AS qoe_below_65,
      count(*) FILTER (qoe < {thr}) * 1.0 / nullif(count(qoe), 0) AS qoe_share_below_65,
      avg(qoe) AS mean_qoe, avg(qos) AS mean_qos, avg(behaviour) AS mean_behaviour,
      avg(qoe_data) AS mean_qoe_data, avg(qoe_video) AS mean_qoe_video, avg(qoe_voice) AS mean_qoe_voice, avg(qoe_access) AS mean_qoe_access,
      count(*) FILTER (verdict = 'network') AS verdict_network, count(*) FILTER (verdict = 'device') AS verdict_device,
      count(*) FILTER (verdict = 'customer_side') AS verdict_customer_side, count(*) FILTER (verdict = 'undetermined') AS verdict_undetermined,
      count(*) FILTER (state = 'measured') * 1.0 / nullif(count(*) FILTER (in_bss = 1), 0) AS coverage"""
    levels = {
        "national": ("'TN'", "'Tunisia'", "NULL", "TRUE"),
        "governorate": ("gov_id", "any_value(gov_name)", "'TN'", "gov_id IS NOT NULL"),
        "delegation": ("deleg_id", "any_value(deleg_name)", "any_value(gov_id)", "deleg_id IS NOT NULL"),
        "site": ("site_code", "site_code", "any_value(deleg_id)", "site_code IS NOT NULL"),
    }
    parts = []
    for level, (zid, name, parent, cond) in levels.items():
        for prod_expr, grp in (("product", ", product"), ("'all'", "")):
            parts.append(f"""SELECT '{level}' AS level, {zid} AS zone_id, {name} AS zone_name, {parent} AS parent_id,
                                    {prod_expr} AS product, {metrics}
                             FROM c WHERE {cond} AND product IS NOT NULL GROUP BY {zid}{grp}""")
    out = paths.mart("agg_zone")
    con.execute(f"COPY (SELECT a.*, {BUCKET} AS bucket FROM ({' UNION ALL '.join(parts)}) a) TO '{out}' (FORMAT parquet, COMPRESSION zstd)")
    res = con.execute(f"SELECT level, product, count(*), sum(measured), round(100 * sum(below_65) / sum(measured), 2) FROM '{out}' GROUP BY 1, 2 ORDER BY 1, 2").fetchall()
    buckets = con.execute(f"SELECT level, bucket, count(*) FROM '{out}' WHERE product = 'all' GROUP BY 1, 2 ORDER BY 1, 3 DESC").fetchall()
    worst = con.execute(f"""SELECT zone_name, measured, round(100 * share_below_65, 1), round(100 * qoe_share_below_65, 1), round(mean_qos, 1)
                            FROM '{out}' WHERE level = 'governorate' AND product = 'all' ORDER BY share_below_65 DESC LIMIT 6""").fetchall()
    # check: the national row must equal a direct count on customer_scores
    direct = con.execute(f"SELECT count(*) FILTER (state = 'measured'), count(*) FILTER (state = 'measured' AND global < {thr}) FROM '{M}/customer_scores.parquet' WHERE product IS NOT NULL").fetchone()
    agg = con.execute(f"SELECT measured, below_65 FROM '{out}' WHERE level = 'national' AND product = 'all'").fetchone()
    assert tuple(direct) == tuple(agg), (direct, agg)
    write_log("agg_zone", {"levels": res, "buckets": buckets, "worst_governorates": worst, "seconds": round(time.time() - t0, 1)})
    print("level, product, zones, measured, % below 65"); [print("  ", r) for r in res]
    print("buckets (all products):", buckets)
    print("worst governorates (name, measured, % global<65, % QoE<65, QoS):", worst)


if __name__ == "__main__":
    main()
