"""D5 · Site → delegation and governorate.

The inventory has ``gouvernorat`` and ``ville`` (275 values) but no delegation, and
its coordinates are rounded. Matching order, recorded per site in ``deleg_match``:

1. ``name``      — ``ville`` equals a delegation name of the same governorate (normalised).
2. ``fuzzy``     — close spelling within the governorate (articles dropped, ratio ≥ 0.82).
3. ``polygon``   — the site's coordinates fall inside a delegation polygon.
4. ``nearest``   — nearest delegation centre in the same governorate.
5. ``unmatched`` — no governorate and no coordinates; kept, never dropped.
"""

from __future__ import annotations

import difflib
import json
import re
import unicodedata

from pipeline.common import paths

ARTICLES = {"el", "le", "la", "les", "de", "du", "des", "d", "l", "ville", "cite"}
GOV_ALIASES = {"manouba": "manubah", "mannouba": "manubah", "sidi bouzid": "sidi bou zid"}


def norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def core(s: str | None) -> str:
    return " ".join(w for w in norm(s).split() if w not in ARTICLES)


def _point_in_ring(x: float, y: float, ring) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def _in_geometry(x: float, y: float, geom: dict) -> bool:
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    for poly in polys:
        if _point_in_ring(x, y, poly[0]) and not any(_point_in_ring(x, y, hole) for hole in poly[1:]):
            return True
    return False


class DelegationMatcher:
    def __init__(self) -> None:
        feats = json.loads((paths.GEO / "tunisia_delegations.geojson").read_text(encoding="utf-8"))["features"]
        self.delegs = []
        for f in feats:
            p = f["properties"]
            xs = [pt[0] for ring in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "Polygon" else [r for poly in f["geometry"]["coordinates"] for r in poly]) for pt in ring]
            ys = [pt[1] for ring in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "Polygon" else [r for poly in f["geometry"]["coordinates"] for r in poly]) for pt in ring]
            self.delegs.append({**p, "geom": f["geometry"], "bbox": (min(xs), min(ys), max(xs), max(ys)),
                                "n": norm(p["deleg_name"]), "c": core(p["deleg_name"])})
        self.gov_by_norm = {}
        for d in self.delegs:
            self.gov_by_norm[norm(d["gov_name"])] = (d["gov_id"], d["gov_name"])

    def gov(self, name: str | None):
        k = norm(name)
        return self.gov_by_norm.get(GOV_ALIASES.get(k, k))

    def match(self, gouvernorat: str | None, ville: str | None, lat: float | None, lon: float | None) -> dict:
        gov = self.gov(gouvernorat)
        cands = [d for d in self.delegs if gov and d["gov_id"] == gov[0]]
        n, c = norm(ville), core(ville)
        if ville and cands:
            for d in cands:
                if d["n"] == n or d["c"] == c:
                    return self._out(d, "name")
            best = max(cands, key=lambda d: max(difflib.SequenceMatcher(None, c, d["c"]).ratio(),
                                                 1.0 if c and (c in d["c"] or d["c"] in c) and min(len(c), len(d["c"])) >= 5 else 0))
            score = max(difflib.SequenceMatcher(None, c, best["c"]).ratio(),
                        1.0 if c and (c in best["c"] or best["c"] in c) and min(len(c), len(best["c"])) >= 5 else 0)
            if score >= 0.82:
                return self._out(best, "fuzzy")
        if lat is not None and lon is not None:
            pool = cands or self.delegs
            for d in pool:
                x0, y0, x1, y1 = d["bbox"]
                if x0 <= lon <= x1 and y0 <= lat <= y1 and _in_geometry(lon, lat, d["geom"]):
                    return self._out(d, "polygon")
            if cands:
                d = min(cands, key=lambda d: (d["center_lat"] - lat) ** 2 + (d["center_lon"] - lon) ** 2)
                return self._out(d, "nearest")
            for d in self.delegs:  # no governorate: try every polygon
                x0, y0, x1, y1 = d["bbox"]
                if x0 <= lon <= x1 and y0 <= lat <= y1 and _in_geometry(lon, lat, d["geom"]):
                    return self._out(d, "polygon")
        if gov:
            return {"gov_id": gov[0], "gov_name": gov[1], "deleg_id": None, "deleg_name": None, "deleg_match": "unmatched"}
        return {"gov_id": None, "gov_name": None, "deleg_id": None, "deleg_name": None, "deleg_match": "unmatched"}

    @staticmethod
    def _out(d: dict, how: str) -> dict:
        return {"gov_id": d["gov_id"], "gov_name": d["gov_name"], "deleg_id": d["deleg_id"],
                "deleg_name": d["deleg_name"], "deleg_match": how}
