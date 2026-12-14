"""What OTHER customers called about just before each contact (task T2).

    python -m models.typology.crowd

One row per contact of the T2 files. For each contact: among the labelled contacts of other customers
dated strictly before it, the number and the share of the main codes
  - on the same home site, over the last 1, 3, 7, 30 days and since January;
  - for the same product in the whole country, over the last 1, 3 and 7 days.
An outage or a billing run makes many customers call for the same reason within hours.

Only training labels are used, never the customer's own contacts, never a later contact. A test
customer and a training customer therefore see the same thing: the labels of the other training customers.
"""
from __future__ import annotations

import time

from pipeline.common import paths
from pipeline.common.db import connect, write_log

CODES = ["RET632", "RET634", "RET633", "RET635", "RET663", "RES761", "RES773", "REC543", "REC5101", "REC541", "REC545", "REC572"]
SITE_WINDOWS = {"1d": 86400, "3d": 3 * 86400, "7d": 7 * 86400, "30d": 30 * 86400, "all": None}
PRODUCT_WINDOWS = {"1d": 86400, "3d": 3 * 86400, "7d": 7 * 86400}


def main() -> None:
    con = connect()
    t0 = time.time()
    S, F = paths.SLIM, paths.FEATURES
    con.execute(f"""
      CREATE TEMP TABLE c AS
      SELECT x.contact_id, x.msisdn, x.product, x.es, x.home_site,
             trim(split_part(t.typologie, '-', 1)) AS code
      FROM '{F}/contact_context.parquet' x
      LEFT JOIN '{S}/task_typology_train.parquet' t USING (contact_id)
      WHERE x.in_task = 1""")
    ind = {"lab": "(code IS NOT NULL)::INT", "fam_ret": "coalesce(code LIKE 'RET%', false)::INT",
           "fam_rec": "coalesce(code LIKE 'REC%', false)::INT", "fam_res": "coalesce(code LIKE 'RES%', false)::INT"}
    ind.update({c: f"coalesce(code = '{c}', false)::INT" for c in CODES})
    con.execute("CREATE TEMP TABLE i AS SELECT contact_id, msisdn, product, es, home_site, "
                + ", ".join(f"{expr} AS i_{k}" for k, expr in ind.items()) + " FROM c")

    def block(scope: str, part: str, windows: dict) -> list[str]:
        cols = []
        for wname, secs in windows.items():
            frame = f"RANGE BETWEEN {secs} PRECEDING AND 1 PRECEDING" if secs else "RANGE BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING"
            for k in ind:
                others = (f"coalesce(sum(i_{k}) OVER (PARTITION BY {part} ORDER BY es {frame}), 0)"
                          f" - coalesce(sum(i_{k}) OVER (PARTITION BY {part}, msisdn ORDER BY es {frame}), 0)")
                cols.append(f"{others} AS n_{scope}_{wname}_{k}")
        return cols

    con.execute("CREATE TEMP TABLE n AS SELECT contact_id, " + ", ".join(block("site", "home_site", SITE_WINDOWS) + block("prod", "product", PRODUCT_WINDOWS)) + " FROM i")
    sel = ["contact_id"]
    for scope, windows in (("site", SITE_WINDOWS), ("prod", PRODUCT_WINDOWS)):
        for w in windows:
            sel.append(f"n_{scope}_{w}_lab AS cr_{scope}_{w}_n")
            for k in ind:
                if k != "lab":
                    sel.append(f"n_{scope}_{w}_{k} / nullif(n_{scope}_{w}_lab, 0) AS cr_{scope}_{w}_{k}")
    out = F / "typology_crowd.parquet"
    con.execute(f"COPY (SELECT {', '.join(sel)} FROM n) TO '{out}' (FORMAT parquet, COMPRESSION zstd)")
    rows, cols = con.execute(f"SELECT count(*) FROM '{out}'").fetchone()[0], len(sel) - 1
    write_log("typology_crowd", {"rows": rows, "columns": cols, "seconds": round(time.time() - t0, 1)})
    print(f"typology_crowd rows={rows:,} columns={cols} {time.time() - t0:,.0f}s")


def symmetric() -> None:
    """Second table: the same idea in a tight window on BOTH sides of the contact (10 minutes, 1 hour, 6 hours for
    the product; 1, 3, 7 days and the whole year for the home site). Uses codes of contacts dated after the contact,
    so it is only for the `--max2 --crowd2` variant. Still other customers only, and training labels only.
    """
    con = connect()
    t0 = time.time()
    S, F = paths.SLIM, paths.FEATURES
    con.execute(f"""
      CREATE TEMP TABLE c AS
      SELECT x.contact_id, x.msisdn, x.product, x.es, x.home_site, trim(split_part(t.typologie, '-', 1)) AS code
      FROM '{F}/contact_context.parquet' x LEFT JOIN '{S}/task_typology_train.parquet' t USING (contact_id) WHERE x.in_task = 1""")
    ind = {"lab": "(code IS NOT NULL)::INT", "fam_ret": "coalesce(code LIKE 'RET%', false)::INT",
           "fam_rec": "coalesce(code LIKE 'REC%', false)::INT", "fam_res": "coalesce(code LIKE 'RES%', false)::INT"}
    ind.update({c: f"coalesce(code = '{c}', false)::INT" for c in CODES})
    con.execute("CREATE TEMP TABLE i AS SELECT contact_id, msisdn, product, es, home_site, "
                + ", ".join(f"{expr} AS i_{k}" for k, expr in ind.items()) + " FROM c")
    cols = []
    for scope, part, windows in (("prod", "product", {"10m": 600, "1h": 3600, "6h": 21600}),
                                 ("site", "home_site", {"1d": 86400, "3d": 3 * 86400, "7d": 7 * 86400, "year": None})):
        for wname, secs in windows.items():
            for k in ind:
                if secs:
                    fr = f"ORDER BY es RANGE BETWEEN {secs} PRECEDING AND {secs} FOLLOWING"
                    expr = (f"coalesce(sum(i_{k}) OVER (PARTITION BY {part} {fr}), 0)"
                            f" - coalesce(sum(i_{k}) OVER (PARTITION BY {part}, msisdn {fr}), 0)")
                else:
                    expr = f"coalesce(sum(i_{k}) OVER (PARTITION BY {part}), 0) - coalesce(sum(i_{k}) OVER (PARTITION BY {part}, msisdn), 0)"
                cols.append((scope, wname, k, expr))
    con.execute("CREATE TEMP TABLE n AS SELECT contact_id, " + ", ".join(f"{e} AS n_{s}_{w}_{k}" for s, w, k, e in cols) + " FROM i")
    sel = ["contact_id"]
    for s, w in sorted({(s, w) for s, w, _, _ in cols}):
        sel.append(f"n_{s}_{w}_lab AS c2_{s}_{w}_n")
        sel += [f"n_{s}_{w}_{k} / nullif(n_{s}_{w}_lab, 0) AS c2_{s}_{w}_{k}" for k in ind if k != "lab"]
    out = F / "typology_crowd2.parquet"
    con.execute(f"COPY (SELECT {', '.join(sel)} FROM n) TO '{out}' (FORMAT parquet, COMPRESSION zstd)")
    rows = con.execute(f"SELECT count(*) FROM '{out}'").fetchone()[0]
    write_log("typology_crowd2", {"rows": rows, "columns": len(sel) - 1, "seconds": round(time.time() - t0, 1)})
    print(f"typology_crowd2 rows={rows:,} columns={len(sel) - 1} {time.time() - t0:,.0f}s")


if __name__ == "__main__":
    import sys
    symmetric() if "--symmetric" in sys.argv else main()
