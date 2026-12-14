"""Put each site in the imada that contains it, on the map's own boundaries (Map Tunisia, 2024 census).

An imada (2,083) nests in a delegation (279), a governorate (24), an economic region (7) and a district (5),
so one lookup gives every level. The marts carry the 2014 delegations (264): without this, the 15 created
since would stay empty and border sites would sit in a zone the map draws elsewhere.
Pure Python (bounding box, then even-odd ray casting): no GIS library to deploy, ~2,600 sites in about a second.
"""
import json
import math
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


def _km_to_polygon(lon, lat, polys):
    """Distance in km from a point to a (multi)polygon: 0 inside, else to the nearest edge (local flat projection)."""
    if any(_inside(lon, lat, p) for p in polys):
        return 0.0
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.57
    best = float("inf")
    for poly in polys:
        for ring in poly:
            for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
                ax, ay, bx, by = (x0 - lon) * kx, (y0 - lat) * ky, (x1 - lon) * kx, (y1 - lat) * ky
                dx, dy = bx - ax, by - ay
                t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
                best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


def served_by(imada_ids, sites, max_km=15.0, k=3, geo=GEO):
    """For imadas with no measured customer of their own: the nearest sites that serve them.

    imada_ids: the imadas to fill. sites: (site_code, lon, lat) of the sites that have measured customers.
    Returns {imada_id: {"props": imada properties, "sites": [(site_code, km), ...] nearest first}}; the list is
    empty when no such site lies within max_km of the imada's border (real coverage gap, e.g. the deep south).
    """
    want = set(imada_ids)
    pad = max_km / 100.0  # degrees, generous at Tunisia's latitudes
    out = {}
    for x0, y0, x1, y1, polys, props in _zones(geo):
        iid = props.get("imada_id")
        if iid not in want:
            continue
        near = [(code, _km_to_polygon(lon, lat, polys)) for code, lon, lat in sites
                if x0 - pad <= lon <= x1 + pad and y0 - pad <= lat <= y1 + pad]
        near = sorted((c, round(d, 1)) for c, d in near if d <= max_km)
        near.sort(key=lambda cd: cd[1])
        out[iid] = {"props": {k2: props.get(k2) for k2 in LEVEL_KEYS}, "sites": near[:k]}
    return out


def all_imadas(geo=GEO):
    return [props.get("imada_id") for *_, props in _zones(geo)]


def governorate_levels(geo=GEO):
    """gov_id -> its economic region and district, for sites with no coordinates."""
    path = geo / "tunisia_governorates.geojson"
    if not path.exists():
        return {}
    return {f["properties"]["gov_id"]: f["properties"] for f in json.loads(path.read_text(encoding="utf-8"))["features"]}
