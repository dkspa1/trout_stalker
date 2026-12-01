"""Tiny geometry helpers (no external dependencies).

Coordinates are (lon, lat) degrees. Distances use an equirectangular
approximation, accurate to well under 1% at Maine's scale.
"""

from __future__ import annotations

import math

KM_PER_DEG_LAT = 111.32


def _km_xy(lon: float, lat: float, lat0: float) -> tuple[float, float]:
    return lon * KM_PER_DEG_LAT * math.cos(math.radians(lat0)), lat * KM_PER_DEG_LAT


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    x1, y1 = _km_xy(lon1, lat1, (lat1 + lat2) / 2)
    x2, y2 = _km_xy(lon2, lat2, (lat1 + lat2) / 2)
    return math.hypot(x2 - x1, y2 - y1)


def _rings(geom: dict):
    if geom["type"] == "Polygon":
        yield geom["coordinates"]
    elif geom["type"] == "MultiPolygon":
        yield from geom["coordinates"]


def _in_ring(x: float, y: float, ring) -> bool:
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def contains(geom: dict, lon: float, lat: float) -> bool:
    for poly in _rings(geom):
        if poly and _in_ring(lon, lat, poly[0]) and not any(_in_ring(lon, lat, h) for h in poly[1:]):
            return True
    return False


def _seg_dist(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    if dx == dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def km_to_polygon(geom: dict, lon: float, lat: float) -> float:
    """0 if inside, else distance in km to the nearest edge."""
    if contains(geom, lon, lat):
        return 0.0
    px, py = _km_xy(lon, lat, lat)
    best = float("inf")
    for poly in _rings(geom):
        for ring in poly:
            pts = [_km_xy(p[0], p[1], lat) for p in ring]
            for a, b in zip(pts, pts[1:]):
                best = min(best, _seg_dist(px, py, a[0], a[1], b[0], b[1]))
    return best


def bbox(geom: dict) -> tuple[float, float, float, float]:
    xs, ys = [], []
    for poly in _rings(geom):
        for ring in poly:
            for p in ring:
                xs.append(p[0])
                ys.append(p[1])
    return min(xs), min(ys), max(xs), max(ys)
