"""Download reference data about Maine lakes and towns into data/reference/.

Sources:
  Maine DEP Lakes GIS service (keyed by MIDAS, the state's lake ID number)
    layer 0  Pond and Lakes Points: name, county, elevation, lat/lon, water type
    layer 2  Depth Points: individual depth soundings (DEPTHF = feet)
    layer 3  MIDAS Waterbodies: surface acres
  US Census Gazetteer, county subdivisions: lat/lon of each Maine town,
    used to tell apart same-named ponds (there are many Round Ponds).

Runs on GitHub Actions (this sandbox can't reach these hosts). Slow-changing
data, so it refreshes weekly rather than daily.
"""

from __future__ import annotations

import csv
import io
import json
import sys
import time
import zipfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "data" / "reference"

DEP_BASES = [
    "https://gis.maine.gov/mapservices/rest/services/dep/MaineDEP_Lakes_Data/MapServer",
    "https://gis.maine.gov/arcgis/rest/services/dep/MaineDEP_Lakes_Data/MapServer",
]
GAZ_URLS = [
    f"https://www2.census.gov/geo/docs/maps-data/data/gazetteer/{y}_Gazetteer/{y}_Gaz_cousubs_national.zip"
    for y in (2025, 2024, 2023, 2022)
]
COUNTY_POLY_URLS = [
    "https://services1.arcgis.com/RbMX0mRVOFNTdLzd/ArcGIS/rest/services/Maine_County_Boundary_Polygons/FeatureServer/0/query",
]
TOWN_POLY_URLS = [
    "https://services1.arcgis.com/RbMX0mRVOFNTdLzd/ArcGIS/rest/services/Maine_Towns_Dissolved/FeatureServer/0/query",
    "https://services1.arcgis.com/RbMX0mRVOFNTdLzd/ArcGIS/rest/services/METWP_dissolved/FeatureServer/0/query",
]
UA = {"User-Agent": "trout_stalker (github.com/dkspa1/trout_stalker)"}


def get_json(url: str, params: dict) -> dict:
    last = None
    for attempt in range(4):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=120)
            r.raise_for_status()
            d = r.json()
            if "error" in d:
                raise RuntimeError(d["error"])
            return d
        except Exception as e:
            last = e
            time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"{url} failed: {last}")


def dep_query(layer: int, params: dict) -> dict:
    last = None
    for base in DEP_BASES:
        try:
            return get_json(f"{base}/{layer}/query", {"f": "json", **params})
        except Exception as e:
            last = e
    raise RuntimeError(str(last))


def dep_all(layer: int, fields: str, page: int = 1000) -> list[dict]:
    """Page through a layer by MIDAS/OBJECTID ranges (works even without pagination support)."""
    out: list[dict] = []
    last_oid = -1
    while True:
        d = dep_query(
            layer,
            {
                "where": f"OBJECTID > {last_oid}",
                "outFields": fields + ",OBJECTID",
                "orderByFields": "OBJECTID ASC",
                "returnGeometry": "false",
                "resultRecordCount": page,
            },
        )
        feats = [f["attributes"] for f in d.get("features", [])]
        if not feats:
            break
        out.extend(feats)
        last_oid = max(f["OBJECTID"] for f in feats)
        if len(feats) < page and not d.get("exceededTransferLimit"):
            break
    return out


def max_depths() -> dict[int, dict]:
    """Deepest sounding per lake, via server-side statistics in MIDAS ranges."""
    stats = json.dumps(
        [
            {"statisticType": "max", "onStatisticField": "DEPTHF", "outStatisticFieldName": "max_depth_ft"},
            {"statisticType": "count", "onStatisticField": "DEPTHF", "outStatisticFieldName": "n_points"},
        ]
    )
    out: dict[int, dict] = {}
    step = 250
    for lo in range(0, 20000, step):
        d = dep_query(
            2,
            {
                "where": f"MIDAS >= {lo} AND MIDAS < {lo + step} AND DEPTHF IS NOT NULL",
                "outStatistics": stats,
                "groupByFieldsForStatistics": "MIDAS",
            },
        )
        for f in d.get("features", []):
            a = f["attributes"]
            # Field-name case varies by server version.
            a = {k.lower(): v for k, v in a.items()}
            if a.get("midas") is not None:
                out[int(a["midas"])] = {"max_depth_ft": a.get("max_depth_ft"), "n_points": a.get("n_points")}
    return out


def gazetteer_maine() -> list[dict]:
    for url in GAZ_URLS:
        try:
            r = requests.get(url, headers=UA, timeout=120)
            if r.status_code != 200:
                continue
            z = zipfile.ZipFile(io.BytesIO(r.content))
            name = next(n for n in z.namelist() if n.endswith(".txt"))
            text = z.read(name).decode("latin-1")
            rows = list(csv.DictReader(io.StringIO(text), delimiter="\t"))
            rows = [{k.strip(): (v or "").strip() for k, v in row.items()} for row in rows]
            me = [r for r in rows if r.get("USPS") == "ME"]
            if me:
                print(f"gazetteer: {url} -> {len(me)} Maine places")
                return me
        except Exception as e:
            print(f"gazetteer {url}: {e}")
    return []


def county_polygons() -> dict | None:
    """Maine's 16 county boundaries (simplified), for the map."""
    for url in COUNTY_POLY_URLS:
        try:
            r = requests.get(url, params={"where": "1=1", "outFields": "*", "f": "geojson", "outSR": 4326,
                                          "geometryPrecision": 4, "maxAllowableOffset": 0.003}, headers=UA, timeout=180)
            r.raise_for_status()
            d = r.json()
            if d.get("features"):
                print(f"county polygons: {url} -> {len(d['features'])}")
                return {"type": "FeatureCollection", "source": url, "features": d["features"]}
        except Exception as e:
            print(f"county polygons {url}: {e}")
    return None


def town_polygons() -> dict | None:
    """Boundaries of every organized town and unorganized township (simplified)."""
    for url in TOWN_POLY_URLS:
        try:
            feats, offset = [], 0
            while True:
                r = requests.get(
                    url,
                    params={
                        "where": "1=1", "outFields": "*", "f": "geojson", "outSR": 4326,
                        "geometryPrecision": 5, "maxAllowableOffset": 0.0003,
                        "resultOffset": offset, "resultRecordCount": 500,
                    },
                    headers=UA, timeout=180,
                )
                r.raise_for_status()
                d = r.json()
                batch = d.get("features", [])
                feats += batch
                if len(batch) < 500:
                    break
                offset += 500
            if feats:
                print(f"town polygons: {url} -> {len(feats)}")
                return {"type": "FeatureCollection", "source": url, "features": feats}
        except Exception as e:
            print(f"town polygons {url}: {e}")
    return None


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    REF.mkdir(parents=True, exist_ok=True)
    report = {}

    points = dep_all(
        0,
        "MIDAS_NUMB,LAKENAME,GNIS_NAME,ELEVATION,WATER_TYPE,LONGITUDE,LATITUDE,COUNTY,RETIRED,NAME_NOTES",
    )
    report["lake_points"] = len(points)

    polys = dep_all(3, "MIDAS_NUM,LAKENAME,GNIS_NAME,ACRES")
    acres: dict[int, float] = {}
    for p in polys:
        m, a = p.get("MIDAS_NUM"), p.get("ACRES")
        if m is not None and a is not None:
            acres[int(m)] = acres.get(int(m), 0.0) + float(a)  # some lakes are multi-part
    report["lake_polygons"] = len(polys)

    depths = max_depths()
    report["lakes_with_depth_points"] = len(depths)

    lakes = []
    for p in points:
        m = p.get("MIDAS_NUMB")
        if m is None:
            continue
        m = int(m)
        lakes.append(
            {
                "midas": m,
                "name": p.get("LAKENAME") or "",
                "gnis_name": p.get("GNIS_NAME") or "",
                "county": p.get("COUNTY") or "",
                "lat": p.get("LATITUDE"),
                "lon": p.get("LONGITUDE"),
                "elevation_ft": p.get("ELEVATION"),
                "water_type": p.get("WATER_TYPE") or "",
                "retired": p.get("RETIRED") or "",
                "name_notes": p.get("NAME_NOTES") or "",
                "acres": round(acres[m], 1) if m in acres else "",
                "max_depth_ft": depths.get(m, {}).get("max_depth_ft", ""),
                "depth_points": depths.get(m, {}).get("n_points", ""),
            }
        )
    lakes.sort(key=lambda r: r["midas"])
    write_csv(REF / "lakes_dep.csv", lakes, list(lakes[0].keys()))
    report["lakes_written"] = len(lakes)
    report["lakes_with_acres"] = sum(1 for r in lakes if r["acres"] != "")
    report["lakes_with_max_depth"] = sum(1 for r in lakes if r["max_depth_ft"] not in ("", None))

    towns = gazetteer_maine()
    if towns:
        write_csv(
            REF / "towns_census.csv",
            towns,
            [k for k in ("GEOID", "NAME", "INTPTLAT", "INTPTLONG", "ALAND_SQMI") if k in towns[0]],
        )
    report["towns"] = len(towns)

    cty = county_polygons()
    if cty:
        (REF / "counties.geojson").write_text(json.dumps(cty, separators=(",", ":")))
        report["county_polygons"] = len(cty["features"])
        report["county_polygon_fields"] = sorted(cty["features"][0].get("properties", {}).keys())

    polys_geo = town_polygons()
    if polys_geo:
        (REF / "towns.geojson").write_text(json.dumps(polys_geo, separators=(",", ":")))
        report["town_polygons"] = len(polys_geo["features"])
        report["town_polygon_fields"] = sorted(polys_geo["features"][0].get("properties", {}).keys())

    # Raw samples, to make field formats easy to check.
    (REF / "samples.json").write_text(
        json.dumps({"point": points[:3], "polygon": polys[:3], "depth": list(depths.items())[:3]}, indent=2, default=str)
    )
    (REF / "refresh_log.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if lakes else 1


if __name__ == "__main__":
    sys.exit(main())
