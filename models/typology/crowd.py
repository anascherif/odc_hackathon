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


if __name__ == "__main__":
    main()
