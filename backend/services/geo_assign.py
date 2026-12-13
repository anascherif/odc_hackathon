"""Put each site in the delegation that contains it, on the map's own boundaries (Map Tunisia, 279 delegations).

The marts carry the 2014 delegation of each site (264 delegations); the 15 created since then would stay empty
and some border sites would sit in a zone the map draws elsewhere. Pure Python (bounding box, then even-odd
ray casting), so the deployment needs no GIS library: ~2,600 sites take well under a second.
"""
import json
import logging
from pathlib import Path

log = logging.getLogger("netvision")
GEO = Path(__file__).resolve().parents[2] / "frontend" / "public" / "geo" / "tunisia_delegations.geojson"


def _load(path=GEO):
    zones = []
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


def assign_sites(rows, path=GEO):
    """rows: (site_code, lon, lat). Returns {site_code: properties of the delegation that contains it}."""
    if not path.exists():
        return {}
    zones = _load(path)
    out = {}
    for code, lon, lat in rows:
        if lon is None or lat is None:
            continue
        for x0, y0, x1, y1, polys, props in zones:
            if x0 <= lon <= x1 and y0 <= lat <= y1 and any(_inside(lon, lat, p) for p in polys):
                out[code] = props
                break
    return out
