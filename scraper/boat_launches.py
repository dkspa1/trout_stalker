"""Public boat launches for each stocked water.

Source: Maine Bureau of Parks and Lands, Boating Facilities Division —
state-run and state-assisted public launches (Maine GeoLibrary layer
"Maine_Boat_Launches_GeoLibrary"). Town-only and private launches are not in it.

Run directly (GitHub Actions, weekly in lakes.yml) to download
data/reference/boat_launches.csv. site/build_site.py imports match() to attach
launches to water pages, so no separate matched file is kept in the repo.

Matching is deliberately strict: a launch only shows on a page when its
water-body name matches the page's water AND it is close enough (lakes: within
the lake's own size plus a margin; rivers and streams: same town).
"""

from __future__ import annotations

import csv
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "data" / "reference"
OUT = REF / "boat_launches.csv"
URL = "https://services1.arcgis.com/RbMX0mRVOFNTdLzd/ArcGIS/rest/services/MaineStructureGeolibrary/FeatureServer/1/query"
FIELDS = [
    "FILE_NO", "WATER_BODY", "MCD", "COUNTY", "OWNSHIP", "S_or_L", "TYPERAMP", "WIDRAMP", "LNGTRAMP",
    "GRADE", "TYPE", "TIDE_COMBO", "FLOATS", "RIGPARK", "VEHPARK", "TOILETS", "ADA", "Latitude", "Longitude",
]
UA = {"User-Agent": "trout_stalker (github.com/dkspa1/trout_stalker)"}


# ---------------------------------------------------------------- download

def download() -> int:
    import requests

    rows, last = [], -1
    while True:
        for attempt in range(4):
            try:
                r = requests.get(URL, headers=UA, timeout=120, params={
                    "where": f"OBJECTID > {last}", "outFields": "OBJECTID," + ",".join(FIELDS),
                    "orderByFields": "OBJECTID ASC", "returnGeometry": "false",
                    "resultRecordCount": 1000, "f": "json"})
                r.raise_for_status()
                d = r.json()
                if "error" in d:
                    raise RuntimeError(d["error"])
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 3:
                    raise
                print(f"retrying after: {e}")
                time.sleep(5 * (attempt + 1))
        feats = [f["attributes"] for f in d.get("features", [])]
        if not feats:
            break
        rows += feats
        last = max(f["OBJECTID"] for f in feats)
        if len(feats) < 1000 and not d.get("exceededTransferLimit"):
            break
    rows = [r for r in rows if r.get("Latitude") and r.get("Longitude")]
    if len(rows) < 100:  # the state list has several hundred sites; anything less is a bad pull
        print(f"only {len(rows)} launches returned; keeping the existing file")
        return 1
    rows.sort(key=lambda r: (r.get("FILE_NO") or 0))
    REF.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else str(r[k]).strip()) for k in FIELDS})
    print(f"wrote {len(rows)} launches to {OUT.relative_to(ROOT)}")
    return 0


# ---------------------------------------------------------------- matching

def load() -> list[dict]:
    if not OUT.exists():
        return []
    return list(csv.DictReader(OUT.open(newline="")))


def _km(lat1, lon1, lat2, lon2) -> float:
    x = (lon2 - lon1) * 111.32 * math.cos(math.radians((lat1 + lat2) / 2))
    y = (lat2 - lat1) * 111.32
    return math.hypot(x, y)


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def match(entities: list[dict], launches: list[dict]) -> dict[int, list[dict]]:
    """entities: page entities (name, kind, towns, lat, lon, acres, report_names).
    Returns {entity index: [launch rows]}; each launch goes to at most one page."""
    from match_waters import name_key, norm_town, tokens

    def keys(e):
        ks = {name_key(tokens(e["name"]))}
        ks |= {name_key(tokens(n)) for n in e.get("report_names", [])}
        return ks

    ent_keys = [keys(e) for e in entities]
    best: dict[int, tuple[float, int]] = {}  # launch idx -> (distance, entity idx)
    for li, L in enumerate(launches):
        lk = name_key(tokens(L["WATER_BODY"]))
        lat, lon = _num(L["Latitude"]), _num(L["Longitude"])
        town = norm_town(L.get("MCD") or "")
        for ei, e in enumerate(entities):
            if lk not in ent_keys[ei]:
                continue
            if e["kind"] == "river/stream":
                if town and town in {norm_town(t) for t in e.get("towns", [])}:
                    d = 0.0
                else:
                    continue
            else:
                if (L.get("TIDE_COMBO") or "").lower() not in ("freshwater", ""):
                    continue
                if not e.get("lat"):  # lake not matched to state lake data: fall back to same town
                    if town and town in {norm_town(t) for t in e.get("towns", [])}:
                        d = 0.0
                        if li not in best or d < best[li][0]:
                            best[li] = (d, ei)
                    continue
                d = _km(lat, lon, float(e["lat"]), float(e["lon"]))
                radius = math.sqrt(_num(e.get("acres")) * 0.0040469 / math.pi)
                if d > 3 * radius + 3:
                    continue
            if li not in best or d < best[li][0]:
                best[li] = (d, ei)
    out: dict[int, list[dict]] = {}
    for li, (_, ei) in sorted(best.items()):
        out.setdefault(ei, []).append(launches[li])
    return out


def describe(L: dict) -> dict:
    """Plain-language line for one launch."""
    ramp, kind = (L.get("TYPERAMP") or "").strip().lower(), (L.get("TYPE") or "").strip().upper()
    if kind == "CI":
        title = "Carry-in access (canoes, kayaks)"
    elif kind == "LF" or "landing" in ramp:
        title = "Landing with docks"
    elif "gravel" in ramp:
        title = "Gravel trailer ramp"
    elif "hard" in ramp or "concrete" in ramp or "paved" in ramp:
        title = "Paved trailer ramp"
    elif "carry" in ramp:
        title = "Carry-in access (canoes, kayaks)"
    else:
        title = "Boat launch"
    bits = []
    run = "State-run" if (L.get("S_or_L") or "").lower() == "state" else "Town-run" if (L.get("S_or_L") or "").lower() == "local" else ""
    if run:
        bits.append(run)
    if (L.get("FLOATS") or "").lower() == "yes":
        bits.append("docks")
    trailers, cars = int(_num(L.get("RIGPARK"))), int(_num(L.get("VEHPARK")))
    if trailers:
        bits.append(f"{trailers} trailer spaces")
    if cars:
        bits.append(f"{cars} car spaces")
    if (L.get("TOILETS") or "").lower() == "yes":
        bits.append("toilets")
    if "access" in (L.get("ADA") or "").lower() or "barrier" in (L.get("ADA") or "").lower():
        bits.append("accessible")
    lat, lon = _num(L["Latitude"]), _num(L["Longitude"])
    town = (L.get("MCD") or "").strip()
    return {
        "title": title,
        "town": town.title() if town.isupper() else town,
        "details": ", ".join(bits),
        "directions": f"https://www.google.com/maps/dir/?api=1&destination={lat:.5f},{lon:.5f}",
        "lat": lat, "lon": lon,
    }


if __name__ == "__main__":
    rc = download()
    if rc == 0 and "--report" in sys.argv:
        pages = json.loads((ROOT / "site" / "seo" / "pages.json").read_text())
        pages = pages["pages"] if isinstance(pages, dict) else pages
        ents = [p["entity"] for p in pages if p["type"] == "water"]
        m = match(ents, load())
        lakes = sum(1 for i in m if ents[i]["kind"] != "river/stream")
        print(f"matched {sum(len(v) for v in m.values())} launches to {len(m)} pages ({lakes} lakes/ponds)")
    sys.exit(rc)
