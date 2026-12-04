"""List the DEP lakes that could be the right match for each water waiting for review.

A research helper for the data-steward agent. Instead of searching 6,000 DEP
lakes by hand (slow, and costly in tokens), it prints a short ranked list per
water: lakes near the town, with how far they are, their size, and how many
name words they share with the report's name.

Usage:
  python ops/tools/lake_candidates.py                       # every open review row
  python ops/tools/lake_candidates.py "MOOSE P" WATERFORD Oxford
  python ops/tools/lake_candidates.py --top 8 --km 5
"""
from __future__ import annotations

import argparse
import csv
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scraper"))
from match_waters import REF, Towns, distinctive, fnum, lake_radius_km, tokens  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("water", nargs="?")
    ap.add_argument("town", nargs="?")
    ap.add_argument("county", nargs="?", default="")
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--km", type=float, default=4.0, help="how far outside the town to look")
    a = ap.parse_args()

    lakes = [r for r in csv.DictReader((REF / "lakes_dep.csv").open(newline=""))
             if r.get("lat") and r.get("lon") and (r.get("retired") or "").strip().lower() != "yes"]
    towns = Towns()
    if a.water:
        todo = [{"water": a.water, "town": a.town, "county": a.county, "match": "", "midas": "", "dep_name": ""}]
    else:
        todo = list(csv.DictReader((ROOT / "data" / "waters_review.csv").open(newline="")))

    for w in todo:
        kind, ref = towns.resolve(w["town"], w["county"])
        current = f"currently {w['match'] or '?'}" + (f" -> {w['dep_name']} (MIDAS {w['midas']})" if w.get("midas") else "")
        print(f"\n## {w['water']} | {w['town']} | {w['county']} | {current}")
        if not kind:
            print("   town not found in boundary or Census data; search by name in the county instead")
            kind_rows = [lk for lk in lakes if lk["county"].upper().startswith(w["county"].upper())]
            want = distinctive(tokens(w["water"]))
            hits = [lk for lk in kind_rows if want & (distinctive(tokens(lk["name"])) | distinctive(tokens(lk["gnis_name"])))]
            for lk in hits[: a.top]:
                print(f"   MIDAS {lk['midas']:>5} | {lk['name']} | {lk['acres'] or '?'} ac | same county, name overlap")
            if not hits:
                print("   no same-county lake shares a name word")
            continue
        want = distinctive(tokens(w["water"]))
        cands = []
        for lk in lakes:
            r = lake_radius_km(lk["acres"]) * (2.5 if (fnum(lk["acres"]) or 0) > 300 else 1.0)
            # Cheap pre-filter on rough distance before the exact boundary distance.
            if abs(float(lk["lat"]) - (ref[0][ "_bbox"][1] if kind == "polygon" else ref[0])) > 0.6:
                continue
            d = max(0.0, Towns.distance(kind, ref, float(lk["lat"]), float(lk["lon"])) - r)
            if d > a.km:
                continue
            names = " ".join([lk["name"], lk["gnis_name"], lk.get("name_notes") or ""])
            have = distinctive(tokens(names))
            # Whole-name similarity breaks ties between lakes that are all "0.0 km"
            # and catches generic words the shared-word count ignores (Quarry, Kids, Farm).
            sim = max(SequenceMatcher(None, w["water"].upper(), n.upper()).ratio() for n in names.split("  ") if n) if names.strip() else 0
            cands.append((-len(want & have), -round(sim, 2), d, lk))
        cands.sort(key=lambda t: (t[0], t[1], t[2]))
        if not cands:
            print(f"   no DEP lakes within {a.km:g} km of the town")
        for neg, negsim, d, lk in cands[: a.top]:
            notes = (lk.get("name_notes") or "").strip()
            print(f"   MIDAS {lk['midas']:>5} | {lk['name']}{' / ' + lk['gnis_name'].strip() if lk['gnis_name'].strip() else ''}"
                  f" | {lk['acres'] or '?'} ac | {d:.1f} km from town | {-neg} name word(s) shared"
                  + (f" | DEP notes: {notes[:120]}" if notes else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
