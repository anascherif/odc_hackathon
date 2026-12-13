"""Rebuild the map boundaries from Map Tunisia (OpenStreetMap, 2024 census: 24 governorates, 279 delegations).

    git clone --depth 1 https://github.com/Alaa-Taieb/map-tunisia <dir>
    python scripts/build_boundaries.py <dir>

Writes frontend/public/geo/tunisia_governorates.geojson and tunisia_delegations.geojson with the properties the
map and the backend read (gov_id TNxx and deleg_id TNxxxx = "TN" + INS code, names, centre, area).
Governorate names and regions are kept from admin_registry.json so they match the data; delegation names
come from Map Tunisia (INS spelling), which also adds the 15 delegations created since 2014.

Data: (c) OpenStreetMap contributors, ODbL 1.0 - Map Tunisia by Alaa Taieb. The map shows this credit.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "public" / "geo"
LOD = "high"  # ~20 m tolerance: zoomable web maps


def rings(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    return geom["coordinates"]


def centre(geom):
    """Area-weighted centroid of the outer rings (the largest part dominates, as on the old files)."""
    ax = ay = at = 0.0
    for poly in rings(geom):
        ring = poly[0]
        a = cx = cy = 0.0
        for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
            c = x0 * y1 - x1 * y0
            a += c
            cx += (x0 + x1) * c
            cy += (y0 + y1) * c
        if a:
            ax += cx / 3
            ay += cy / 3
            at += a
    return round(ax / at, 6), round(ay / at, 6)


def main(src):
    dist = Path(src) / "dist" / "geojson"
    # names and regions from the registry, which this script never rewrites (so a second run gives the same files)
    registry = json.loads((OUT / "admin_registry.json").read_text(encoding="utf-8"))
    keep = {g["gov_id"]: g for g in registry["governorates"]}

    gov = json.loads((dist / f"tunisia-governorates-{LOD}.geojson").read_text(encoding="utf-8"))
    feats = []
    for f in gov["features"]:
        p = f["properties"]
        gid = "TN" + p["ins_code"]  # INS code, as in the data (p["id"] is ISO 3166-2: Nabeul is TN-21 there, TN15 here)
        k = keep.get(gid, {})
        name = k.get("gov_name") or p["name_fr"]
        lon, lat = centre(f["geometry"])
        feats.append({"type": "Feature", "geometry": f["geometry"], "properties": {
            "gov_id": gid, "gov_name": name, "gov_name_ar": p["name_ar"],
            "region_id": k.get("region_id"), "region_name": k.get("region_name"),
            "source_level": "Map Tunisia (OSM)", "area_sqkm": p["area_km2"],
            "population_2024": int(p["population_2024"]) if p.get("population_2024") else None,
            "center_lon": lon, "center_lat": lat,
            "display_name": name, "display_label": f"{name} — Governorate"}})
    assert len(feats) == 24, len(feats)
    names = {f["properties"]["gov_id"]: f["properties"] for f in feats}
    (OUT / "tunisia_governorates.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False), encoding="utf-8")

    dele = json.loads((dist / f"tunisia-delegations-{LOD}.geojson").read_text(encoding="utf-8"))
    feats = []
    for f in dele["features"]:
        p = f["properties"]
        gid = "TN" + p["ins_code"][:2]  # the INS governorate code starts the delegation's code
        g = names[gid]
        name = p["name_fr"]
        lon, lat = centre(f["geometry"])
        feats.append({"type": "Feature", "geometry": f["geometry"], "properties": {
            "deleg_id": "TN" + p["ins_code"], "deleg_name": name, "deleg_name_ar": p["name_ar"],
            "gov_id": gid, "gov_name": g["gov_name"], "region_id": g["region_id"], "region_name": g["region_name"],
            "source_level": "Map Tunisia (OSM)", "area_sqkm": p["area_km2"],
            "population_2024": int(p["population_2024"]) if p.get("population_2024") else None,
            "center_lon": lon, "center_lat": lat,
            "display_name": name, "display_label": f"{name} — Delegation, {g['gov_name']}"}})
    assert len(feats) == 279, len(feats)
    (OUT / "tunisia_delegations.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False), encoding="utf-8")
    print("24 governorates, 279 delegations written to", OUT)


if __name__ == "__main__":
    main(sys.argv[1])
