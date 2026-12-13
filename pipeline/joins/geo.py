"""D5a. Attach every site to a governorate and a delegation of the map.

    python -m pipeline.joins.geo

The inventory has `gouvernorat` and `ville` but no delegation, and its coordinates are rounded.
Matching order, with the method recorded per site:
  1. name     : `ville` equals a delegation name of the same governorate, after normalising
  2. fuzzy    : closest delegation name in the same governorate
  3. spatial  : the delegation polygon that contains the site's point
  4. nearest  : the closest delegation centre in the same governorate
  5. none     : kept, marked, shown as "not evaluated" on the delegation level
"""
from __future__ import annotations

import difflib
import json
import re
import time
import unicodedata

import pandas as pd

from pipeline.common import paths
from pipeline.common.db import write_log

GEO = paths.REPO / "frontend" / "public" / "geo"
STOP = {"el", "la", "le", "les", "al", "cite", "ville", "medina", "de", "du"}


def norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def core(s: str) -> str:
    return " ".join(t for t in norm(s).split() if t not in STOP) or norm(s)


def _rings(geom: dict) -> list[list[list[float]]]:
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return [poly[0] for poly in polys]          # outer rings are enough at this precision


def _inside(x: float, y: float, ring: list[list[float]]) -> bool:
    hit, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi, xj, yj = ring[i][0], ring[i][1], ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            hit = not hit
        j = i
    return hit


def main() -> None:
    t0 = time.time()
    reg = json.load(open(GEO / "admin_registry.json"))
    shapes = json.load(open(GEO / "tunisia_delegations.geojson"))["features"]
    rings = {f["properties"]["deleg_id"]: _rings(f["geometry"]) for f in shapes}
    govs = {norm(g["gov_name"]): g for g in reg["governorates"]}
    by_gov: dict[str, list[dict]] = {}
    for d in reg["delegations"]:
        by_gov.setdefault(d["gov_id"], []).append(d)

    sites = pd.read_parquet(paths.SLIM / "inv_sites.parquet")
    rows = []
    for s in sites.itertuples():
        gov, method, deleg = None, "none", None
        if isinstance(s.gouvernorat, str):
            key = norm(s.gouvernorat)
            gov = govs.get(key)
            if gov is None:
                close = difflib.get_close_matches(key, list(govs), n=1, cutoff=0.7)
                gov = govs[close[0]] if close else None
        cands = by_gov.get(gov["gov_id"], []) if gov else reg["delegations"]
        if isinstance(s.ville, str) and gov:
            exact = {norm(d["deleg_name"]): d for d in cands}
            if norm(s.ville) in exact:
                deleg, method = exact[norm(s.ville)], "name"
            else:
                cores = {core(d["deleg_name"]): d for d in cands}
                close = difflib.get_close_matches(core(s.ville), list(cores), n=1, cutoff=0.8)
                if close:
                    deleg, method = cores[close[0]], "fuzzy"
        has_xy = pd.notna(s.latitude) and pd.notna(s.longitude)
        if deleg is None and has_xy:
            for d in cands:
                if any(_inside(s.longitude, s.latitude, r) for r in rings.get(d["deleg_id"], [])):
                    deleg, method = d, "spatial"
                    break
        if deleg is None and has_xy and cands:
            deleg = min(cands, key=lambda d: (d["center_lon"] - s.longitude) ** 2 + (d["center_lat"] - s.latitude) ** 2)
            method = "nearest"
        if gov is None and deleg is not None:
            gov = next(g for g in reg["governorates"] if g["gov_id"] == deleg["gov_id"])
        rows.append({
            "site_code": s.site_code, "gouvernorat": s.gouvernorat, "ville": s.ville,
            "latitude": s.latitude, "longitude": s.longitude, "technos": s.technos,
            "cellules_2g": s.cellules_2g, "cellules_3g": s.cellules_3g, "cellules_4g": s.cellules_4g, "cellules_5g": s.cellules_5g,
            "gov_id": gov["gov_id"] if gov else None, "gov_name": gov["gov_name"] if gov else None,
            "deleg_id": deleg["deleg_id"] if deleg else None, "deleg_name": deleg["deleg_name"] if deleg else None,
            "geo_method": method,
        })
    out = pd.DataFrame(rows)
    # sites that share one rounded point are spread on a small circle so they can all be clicked on the map
    out["map_lon"], out["map_lat"] = out["longitude"], out["latitude"]
    grp = out.groupby(["latitude", "longitude"], dropna=True)
    k, n = grp.cumcount(), grp["site_code"].transform("size")
    import numpy as np
    ang = 2 * np.pi * k / n.where(n > 0, 1)
    spread = np.where(n > 1, 0.004, 0.0)
    out["map_lon"] = out["longitude"] + spread * np.cos(ang)
    out["map_lat"] = out["latitude"] + spread * np.sin(ang)
    paths.MARTS.mkdir(parents=True, exist_ok=True)
    out.to_parquet(paths.mart("dim_site"), index=False)
    methods = out["geo_method"].value_counts().to_dict()
    write_log("geo", {"sites": len(out), "methods": methods, "with_governorate": int(out["gov_id"].notna().sum()),
                      "delegations_with_sites": int(out["deleg_id"].nunique()), "seconds": round(time.time() - t0, 1)})
    print(f"dim_site rows={len(out):,} methods={methods} governorates={out['gov_id'].nunique()} delegations={out['deleg_id'].nunique()}")


if __name__ == "__main__":
    main()
