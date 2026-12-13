"""Put each site in the imada that contains it, on the map's own boundaries (Map Tunisia, 2024 census).

An imada (2,083) nests in a delegation (279), a governorate (24), an economic region (7) and a district (5),
so one lookup gives every level. The marts carry the 2014 delegations (264): without this, the 15 created
since would stay empty and border sites would sit in a zone the map draws elsewhere.
Pure Python (bounding box, then even-odd ray casting): no GIS library to deploy, ~2,600 sites in about a second.
"""
import json
from pathlib import Path

GEO = Path(__file__).resolve().parents[2] / "frontend" / "public" / "geo"
LEVEL_KEYS = ("imada_id", "imada_name", "deleg_id", "deleg_name", "gov_id", "gov_name",
              "region_id", "region_name", "district_id", "district_name")


def _zones(geo=GEO):
    zones = []
    for path in sorted((geo / "imadas").glob("*.geojson")):
        for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
            g = f["geometry"]
            polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
            xs = [x for poly in polys for x, _ in poly[0]]
            ys = [y for poly in polys for _, y in poly[0]]
            zones.append((min(xs), min(ys), max(xs), max(ys), polys, f["properties"]))
    return zones


def _inside(x, y, poly):
    """Even-odd rule over the outer ring and its holes."""
    hit = False
    for ring in poly:
        for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
            if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
                hit = not hit
    return hit


def place_sites(rows, geo=GEO):
    """rows: (site_code, lon, lat). Returns {site_code: {imada, delegation, governorate, region, district}}."""
    zones = _zones(geo)
    out = {}
    for code, lon, lat in rows:
        if lon is None or lat is None:
            continue
        for x0, y0, x1, y1, polys, props in zones:
            if x0 <= lon <= x1 and y0 <= lat <= y1 and any(_inside(lon, lat, p) for p in polys):
                out[code] = {k: props.get(k) for k in LEVEL_KEYS}
                break
    return out


def governorate_levels(geo=GEO):
    """gov_id -> its economic region and district, for sites with no coordinates."""
    path = geo / "tunisia_governorates.geojson"
    if not path.exists():
        return {}
    return {f["properties"]["gov_id"]: f["properties"] for f in json.loads(path.read_text(encoding="utf-8"))["features"]}
