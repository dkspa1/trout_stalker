"""Official Maine county boundaries (US Census TIGERweb, public domain) for the zoomable map's county lines.

Writes data/reference/counties.geojson (16 counties, NAME + GEOID). The site's own town shapes leave out
big lakes and have small gaps, so county lines built from them come out broken; these don't.
Run by .github/workflows/counties.yml; safe to re-run.
"""
import json
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "reference" / "counties.geojson"
URL = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/1/query"


def main() -> int:
    r = requests.get(URL, timeout=120, headers={"User-Agent": "stockingreports.com reference data"}, params={
        "where": "STATE='23'", "outFields": "NAME,BASENAME,GEOID", "returnGeometry": "true",
        "outSR": "4326", "geometryPrecision": "5", "f": "geojson"})
    r.raise_for_status()
    gj = r.json()
    feats = [f for f in gj.get("features", []) if f.get("geometry")]
    if len(feats) != 16:
        print(f"Expected 16 Maine counties, got {len(feats)}; not saving.", file=sys.stderr)
        return 1
    for f in feats:
        p = f["properties"]
        f["properties"] = {"name": p.get("BASENAME") or p["NAME"].replace(" County", ""), "geoid": p["GEOID"]}
    feats.sort(key=lambda f: f["properties"]["name"])
    OUT.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
    print(f"Saved {len(feats)} counties to {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
