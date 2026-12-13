"""Rebuild the map boundaries from Map Tunisia (OpenStreetMap, 2024 census), every nested level:
7 economic regions, 5 districts (2023), 24 governorates, 279 delegations, 2,083 imadas (sectors).

    git clone --depth 1 https://github.com/Alaa-Taieb/map-tunisia <dir>
    python scripts/build_boundaries.py <dir>

Writes into frontend/public/geo, with the properties the map and the backend read:
  tunisia_regions.geojson      region_id (centre-est ...), region_name
  tunisia_districts.geojson    district_id (district-1 ...), district_name
  tunisia_governorates.geojson gov_id TNxx (INS code, as in the data), + its region and district
  tunisia_delegations.geojson  deleg_id TNxxxx ("TN" + INS code)
  imadas/TNxx.geojson          imada_id TNxxxxxx, one file per governorate (loaded when it is opened)
Governorate names are kept from admin_registry.json so they match the data; the others are Map Tunisia's
(INS spelling). A second run gives the same files.

Data: (c) OpenStreetMap contributors, ODbL 1.0 - Map Tunisia by Alaa Taieb. The map shows this credit.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "public" / "geo"
LOD = "high"         # ~20 m tolerance: zoomable web maps
LOD_IMADA = "medium"  # ~100 m: 2,083 shapes, viewed one delegation at a time


def rings(geom):
    return [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]


def centre(geom):
    """Area-weighted centroid of the outer rings."""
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


def pop(p):
    return int(p["population_2024"]) if p.get("population_2024") else None


def write(name, feats):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False), encoding="utf-8")


def feature(f, props):
    lon, lat = centre(f["geometry"])
    return {"type": "Feature", "geometry": f["geometry"], "properties": {
        **props, "source_level": "Map Tunisia (OSM)", "area_sqkm": f["properties"]["area_km2"],
        "population_2024": pop(f["properties"]), "center_lon": lon, "center_lat": lat}}


def main(src):
    dist = Path(src) / "dist" / "geojson"
    load = lambda part, lod=LOD: json.loads((dist / f"tunisia-{part}-{lod}.geojson").read_text(encoding="utf-8"))["features"]
    registry = json.loads((OUT / "admin_registry.json").read_text(encoding="utf-8"))
    gov_names = {g["gov_id"]: g["gov_name"] for g in registry["governorates"]}

    regions = {}
    feats = []
    for f in load("regions", "medium"):  # drawn at country zoom only
        p = f["properties"]
        regions[p["id"]] = p["name_en"]
        feats.append(feature(f, {"region_id": p["id"], "region_name": p["name_en"], "region_name_ar": p["name_ar"],
                                 "display_name": p["name_en"], "display_label": f"{p['name_en']} — Economic region"}))
    assert len(feats) == 7, len(feats)
    write("tunisia_regions.geojson", feats)

    districts = {}
    feats = []
    for f in load("districts", "medium"):
        p = f["properties"]
        districts[p["id"]] = p["name_en"]
        feats.append(feature(f, {"district_id": p["id"], "district_name": p["name_en"], "district_name_ar": p["name_ar"],
                                 "display_name": p["name_en"], "display_label": f"{p['name_en']} — District (2023)"}))
    assert len(feats) == 5, len(feats)
    write("tunisia_districts.geojson", feats)

    govs = {}
    feats = []
    for f in load("governorates"):
        p = f["properties"]
        gid = "TN" + p["ins_code"]  # INS code, as in the data (p["id"] is ISO 3166-2: Nabeul is TN-21 there, TN15 here)
        name = gov_names.get(gid) or p["name_fr"]
        up = {"gov_id": gid, "gov_name": name, "region_id": p["region"], "region_name": regions[p["region"]],
              "district_id": p["district"], "district_name": districts[p["district"]]}
        govs[gid] = up
        feats.append(feature(f, {**up, "gov_name_ar": p["name_ar"], "display_name": name, "display_label": f"{name} — Governorate"}))
    assert len(feats) == 24, len(feats)
    write("tunisia_governorates.geojson", feats)

    delegs = {}
    feats = []
    for f in load("delegations"):
        p = f["properties"]
        g = govs["TN" + p["ins_code"][:2]]  # the INS governorate code starts the delegation's code
        did, name = "TN" + p["ins_code"], p["name_fr"]
        delegs[did] = name
        feats.append(feature(f, {"deleg_id": did, "deleg_name": name, "deleg_name_ar": p["name_ar"], **g,
                                 "display_name": name, "display_label": f"{name} — Delegation, {g['gov_name']}"}))
    assert len(feats) == 279, len(feats)
    write("tunisia_delegations.geojson", feats)

    by_gov = {}
    for f in load("sectors", LOD_IMADA):
        p = f["properties"]
        did = "TN" + p["delegation"].split("-")[1]  # delegation-3466 -> TN3466 (one imada has no INS code)
        g = govs[did[:4]]
        iid = "TN" + p["ins_code"] if p["ins_code"] else f"{did}-osm{p['osm_relation']}"
        name = p["name_fr"] if not p["name_fr"].strip().isdigit() else f"Imada {p['name_fr'].strip()}"  # some are numbered
        by_gov.setdefault(g["gov_id"], []).append(feature(f, {
            "imada_id": iid, "imada_name": name, "imada_name_ar": p["name_ar"],
            "deleg_id": did, "deleg_name": delegs[did], **g,
            "display_name": name, "display_label": f"{name} — Imada, {delegs[did]}"}))
    assert sum(map(len, by_gov.values())) == 2083
    for gid, feats in by_gov.items():
        write(f"imadas/{gid}.geojson", feats)
    print("7 regions, 5 districts, 24 governorates, 279 delegations, 2,083 imadas written to", OUT)


if __name__ == "__main__":
    main(sys.argv[1])
