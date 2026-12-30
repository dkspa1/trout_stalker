"""Checks for lake matching: the approved overrides, and the data-steward's proposals.

Default mode checks scraper/overrides/water_matches.csv and the review backlog:
  overrides_valid    every row is well-formed and points at a real DEP lake (FAIL)
  overrides_current  every override is for a water that's still in the data (WARN)
  overrides_nearby   every pinned lake sits near the town the report lists (WARN)
  overrides_applied  the matcher actually used every override (FAIL)
  review_open        rows still waiting in data/waters_review.csv (WARN until 0)
  river_spread       a river page whose stocked towns are >25 km apart: maybe two streams (WARN)

--proposals FILE checks the data-steward agent's proposals before Daniel sees them:
  each row must target an open review row, use a real MIDAS id, sit near the
  town (FAIL beyond 5 km), share a name word with the lake (WARN if not) and
  give evidence. The agent can't approve its own proposals; this script and
  Daniel decide.

Usage:
  python ops/checks/check_waters.py [--json]
  python ops/checks/check_waters.py --proposals ops/runs/data-steward/<date>-proposals.csv
Exit code: 0 = no FAILs, 1 = at least one FAIL.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scraper"))
from states import S  # noqa: E402
from match_waters import NEAR_KM, OVERRIDES, REF, Towns, distinctive, fnum, lake_radius_km, tokens  # noqa: E402

FAR_KM = 5.0
OV_FIELDS = ["water", "town", "decision", "midas", "certainty", "reason", "approved_on"]
PR_FIELDS = ["water", "town", "county", "decision", "midas", "dep_name", "agent_confidence", "evidence"]

results: list[dict] = []
_towns = None


def check(cid, level, msg, **details):
    results.append({"id": cid, "level": level, "message": msg, **({"details": details} if details else {})})


def read_csv(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open(newline=""))) if p.exists() else []


def lakes_by_midas() -> dict[str, dict]:
    """One entry per MIDAS id. DEP sometimes lists one id under several names
    ("Daigle Pond East" / "Daigle Pond West"), so keep every name it goes by."""
    out: dict[str, dict] = {}
    for r in read_csv(REF / "lakes_dep.csv"):
        if not (r.get("lat") and r.get("lon")) or (r.get("retired") or "").strip().lower() == "yes":
            continue
        lake = out.setdefault(r["midas"], {**r, "_names": set()})
        lake["_names"] |= {n.strip() for n in (r["name"], r.get("gnis_name") or "") if n.strip()}
    return out


def km_from_town(lake: dict, town: str, county: str) -> float:
    """Same rule the matcher uses: lake point to town edge, minus the lake's own size."""
    global _towns
    _towns = _towns or Towns()
    kind, ref = _towns.resolve(town, county)
    if not kind:
        return float("inf")
    r = lake_radius_km(lake["acres"]) * (2.5 if (fnum(lake["acres"]) or 0) > 300 else 1.0)
    return max(0.0, Towns.distance(kind, ref, float(lake["lat"]), float(lake["lon"])) - r)


def shares_name(water: str, lake: dict) -> bool:
    want = distinctive(tokens(water))
    return any(want & distinctive(tokens(n)) for n in lake["_names"])


def check_overrides(data: Path, ov_path: Path, lakes: dict):
    rows = read_csv(ov_path)
    waters = {(w["water"], w["town"]): w for w in read_csv(data / "waters.csv")}
    county_of = {k: w["county"] for k, w in waters.items()}

    bad, keys = [], Counter((r["water"].strip(), r["town"].strip()) for r in rows)
    if rows and set(OV_FIELDS) - set(rows[0]):
        bad.append(f"missing columns: {sorted(set(OV_FIELDS) - set(rows[0]))}")
    for r in rows:
        k = (r["water"].strip(), r["town"].strip())
        tag = f"{k[0]}, {k[1]}"
        if r["decision"] not in ("match", "none"):
            bad.append(f"{tag}: decision must be match or none, not {r['decision']!r}")
        elif r["decision"] == "match" and r["midas"] not in lakes:
            bad.append(f"{tag}: MIDAS {r['midas']!r} isn't a current DEP lake")
        elif r["decision"] == "none" and r["midas"].strip():
            bad.append(f"{tag}: a 'none' decision shouldn't have a MIDAS id")
        if r["decision"] == "match" and (r.get("certainty") or "").strip() not in ("confirmed", "likely"):
            bad.append(f"{tag}: certainty must be confirmed or likely, not {r.get('certainty')!r}")
        if (r.get("acres") or "").strip() not in ("", "hide"):
            bad.append(f"{tag}: acres must be blank or hide, not {r.get('acres')!r}")
        elif (r.get("acres") or "").strip() == "hide" and r["decision"] != "match":
            bad.append(f"{tag}: acres=hide only applies to a match")
        if not r.get("reason", "").strip():
            bad.append(f"{tag}: no reason given")
        if keys[k] > 1:
            bad.append(f"{tag}: listed {keys[k]} times")
    check("overrides_valid", "FAIL" if bad else "PASS",
          f"{len(rows)} approved overrides; {len(bad)} problems", **({"problems": bad[:10]} if bad else {}))

    stale = [f"{r['water']}, {r['town']}" for r in rows if (r["water"].strip(), r["town"].strip()) not in waters]
    check("overrides_current", "WARN" if stale else "PASS",
          f"{len(stale)} overrides are for waters no longer in the data", **({"rows": stale} if stale else {}))

    far, not_applied = [], []
    for r in rows:
        k = (r["water"].strip(), r["town"].strip())
        if k not in waters:
            continue
        w = waters[k]
        if r["decision"] == "match" and r["midas"] in lakes:
            d = km_from_town(lakes[r["midas"]], k[1], county_of[k])
            if d > NEAR_KM:
                far.append(f"{k[0]}, {k[1]} -> {lakes[r['midas']]['name']} is {d:.1f} km from the town")
            if w["midas"] != r["midas"] or w["match"] != "override":
                not_applied.append(f"{k[0]}, {k[1]}: expected MIDAS {r['midas']}, matcher has {w['midas'] or 'none'} ({w['match']})")
            elif (r.get("acres") or "").strip() == "hide" and w["acres"].strip():
                not_applied.append(f"{k[0]}, {k[1]}: acres should be hidden, matcher has {w['acres']}")
        elif r["decision"] == "none" and not w["match"].startswith("none (confirmed"):
            not_applied.append(f"{k[0]}, {k[1]}: expected 'none', matcher has {w['match']}")
    check("overrides_nearby", "WARN" if far else "PASS",
          f"{len(far)} pinned lakes are more than {NEAR_KM:g} km from their town", **({"rows": far} if far else {}))
    check("overrides_applied", "FAIL" if not_applied else "PASS",
          f"{len(not_applied)} overrides the matcher didn't apply (run scraper/match_waters.py?)",
          **({"rows": not_applied[:10]} if not_applied else {}))

    review = read_csv(data / "waters_review.csv")
    check("review_open", "WARN" if review else "PASS", f"{len(review)} waters waiting for review")


def check_proposals(data: Path, path: Path, lakes: dict):
    rows = read_csv(path)
    open_rows = {(r["water"], r["town"]): r for r in read_csv(data / "waters_review.csv")}
    if not rows:
        check("proposals_present", "FAIL", f"No proposals in {path}")
        return
    if set(PR_FIELDS) - set(rows[0]):
        check("proposals_columns", "FAIL", f"Missing columns: {sorted(set(PR_FIELDS) - set(rows[0]))}")
        return
    per_row = []
    for r in rows:
        k = (r["water"].strip(), r["town"].strip())
        tag, level, notes = f"{k[0]}, {k[1]}", "PASS", []

        def flag(lv, note):
            nonlocal level
            notes.append(note)
            level = "FAIL" if "FAIL" in (level, lv) else lv

        if k not in open_rows:
            flag("FAIL", "not an open review row")
        if r["decision"] not in ("match", "none", "unsure"):
            flag("FAIL", f"decision {r['decision']!r} must be match, none or unsure")
        if not r["evidence"].strip():
            flag("FAIL", "no evidence given")
        if r["decision"] == "match":
            lake = lakes.get(r["midas"].strip())
            if not lake:
                flag("FAIL", f"MIDAS {r['midas']!r} isn't a current DEP lake")
            else:
                county = open_rows.get(k, {}).get("county", r["county"])
                d = km_from_town(lake, k[1], county)
                if d == float("inf"):
                    same_county = lake["county"].upper().startswith(county.upper())
                    flag("WARN" if same_county else "FAIL",
                         "town isn't in the boundary data, so distance can't be checked"
                         + ("; lake is in the same county" if same_county else "; lake is in a different county"))
                else:
                    notes.append(f"{lake['name']} is {d:.1f} km from the town")
                if d == float("inf"):
                    pass
                elif d > FAR_KM:
                    flag("FAIL", f"more than {FAR_KM:g} km away")
                elif d > NEAR_KM:
                    flag("WARN", f"more than {NEAR_KM:g} km away")
                if not shares_name(k[0], lake):
                    flag("WARN", "no name word in common; needs strong evidence")
                if r["dep_name"].strip() and r["dep_name"].strip().lower() not in {n.lower() for n in lake["_names"]}:
                    flag("WARN", f"dep_name {r['dep_name']!r} isn't a name of MIDAS {r['midas']} ({' / '.join(sorted(lake['_names']))})")
        elif r["decision"] == "none" and r["midas"].strip():
            flag("FAIL", "a 'none' decision shouldn't have a MIDAS id")
        per_row.append({"row": tag, "decision": r["decision"], "midas": r["midas"], "level": level, "notes": notes})

    counts = Counter(p["level"] for p in per_row)
    decisions = Counter(p["decision"] for p in per_row)
    lvl = "FAIL" if counts["FAIL"] else "WARN" if counts["WARN"] else "PASS"
    check("proposals", lvl, f"{len(per_row)} proposals ({dict(decisions)}): "
          f"{counts['PASS']} pass, {counts['WARN']} warn, {counts['FAIL']} fail",
          rows=[f"[{p['level']}] {p['row']} -> {p['decision']} {p['midas']} | {'; '.join(p['notes'])}" for p in per_row])
    not_covered = sorted(set(open_rows) - {(r["water"].strip(), r["town"].strip()) for r in rows})
    check("proposals_coverage", "WARN" if not_covered else "PASS",
          f"{len(not_covered)} open review rows have no proposal",
          **({"rows": [f"{w}, {t}" for w, t in not_covered]} if not_covered else {}))


SPREAD_KM = 25.0  # stocked towns of one river page further apart than this: probably two different streams


def town_point(town: str, county: str):
    """A rough (lat, lon) for a report town: Census point, else the middle of its boundary."""
    global _towns
    _towns = _towns or Towns()
    kind, ref = _towns.resolve(town, county)
    if kind == "polygon":
        x0, y0, x1, y1 = ref[0]["_bbox"]
        return (y0 + y1) / 2, (x0 + x1) / 2
    return ref if kind else None


def check_river_spread(data: Path, splits_path: Path):
    """River pages group the report's rows by name + county. Two different streams
    with the same name in one county would share a page and a total (Little River,
    York County, Dec 2026). Flag any river page whose stocked towns split into
    groups more than SPREAD_KM apart, unless river_splits.csv already decides it (split = its own page,
    same = checked, one river)."""
    from geo import km
    split = {(r["water"], r["county"], r["town"]) for r in read_csv(splits_path)}
    groups: dict[tuple, list[str]] = {}
    for w in read_csv(data / "waters.csv"):
        lake = w["midas"] and w["confidence"] in ("high", "medium")
        if w["water_kind"] != "river/stream" or lake or (w["water"], w["county"], w["town"]) in split:
            continue
        groups.setdefault((w["water"], w["county"]), []).append(w["town"])
    flagged, unplaced = [], set()
    for (water, county), towns in groups.items():
        pts = []
        for t in towns:
            p = town_point(t, county)
            (pts.append((t, p)) if p else unplaced.add(t))
        clusters: list[list] = []
        for t, p in pts:  # single linkage: a town joins every cluster it's within SPREAD_KM of
            near = [c for c in clusters if any(km(*p, *q) <= SPREAD_KM for _, q in c)]
            clusters = [c for c in clusters if c not in near] + [[(t, p)] + [x for c in near for x in c]]
        if len(clusters) > 1:
            parts = " vs ".join("/".join(sorted(t for t, _ in c)) for c in clusters)
            flagged.append(f"{water} ({county}): {parts}")
    check("river_spread", "WARN" if flagged else "PASS",
          f"{len(flagged)} river pages may merge different streams that share a name "
          "(split them in scraper/overrides/river_splits.csv after Daniel's OK)" if flagged
          else f"no river page mixes towns more than {SPREAD_KM:.0f} km apart",
          **({"examples": flagged} if flagged else {}))
    bad = [r for r in read_csv(splits_path) if (r["water"], r["town"]) not in {(w["water"], w["town"]) for w in read_csv(data / "waters.csv")}]
    if bad:
        check("river_splits_current", "WARN", f"{len(bad)} rows in river_splits.csv no longer match a water in the data",
              examples=[f"{r['water']}, {r['town']}" for r in bad])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(S.data))
    ap.add_argument("--overrides", default=str(OVERRIDES))
    ap.add_argument("--proposals")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    lakes = lakes_by_midas()
    if a.proposals:
        check_proposals(Path(a.data), Path(a.proposals), lakes)
    else:
        check_overrides(Path(a.data), Path(a.overrides), lakes)
        check_river_spread(Path(a.data), Path(a.overrides).parent / "river_splits.csv")

    counts = Counter(r["level"] for r in results)
    if a.json:
        print(json.dumps({"pass": counts["PASS"], "warn": counts["WARN"], "fail": counts["FAIL"], "checks": results}, indent=2))
    else:
        icon = {"PASS": "ok  ", "WARN": "WARN", "FAIL": "FAIL"}
        for r in results:
            print(f"[{icon[r['level']]}] {r['id']}: {r['message']}")
            for k, v in r.get("details", {}).items():
                for item in (v if isinstance(v, list) else [v]):
                    print(f"         {item}")
        print(f"\n{counts['PASS']} passed, {counts['WARN']} warnings, {counts['FAIL']} failed")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
