"""Match each stocked water in the report to a Maine DEP lake record (MIDAS).

The report abbreviates names ("RANGE P (LOWER)", "CRYSTAL (BEALS) P",
"ECHO L (CROTCHED P)"); DEP uses full names ("Lower Range Pond"). Many names
repeat (dozens of Round Ponds), so a match must agree on name AND be near the
town the report lists.

Output:
  data/waters.csv            one row per (water, town) in the stocking data,
                             with lake attributes and stocking totals
  data/waters_review.csv     ponds/lakes we couldn't match confidently

Approved fixes in scraper/overrides/water_matches.csv win over the automatic
matching: decision "match" pins a water to a MIDAS lake, "none" records that
the water isn't in DEP's lake data (club, school and park ponds), so it stops
coming back for review after every weekly refresh. certainty "likely" marks a
best guess: the lake page shows its data with a note saying it isn't confirmed.
Rivers, brooks and streams have no MIDAS/acreage and are labeled as such.
"""

from __future__ import annotations

import csv
import json
import math
import re
import sys
from collections import defaultdict
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

import seasons
from events import load_events
from geo import bbox, km, km_to_polygon

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REF = DATA / "reference"
OVERRIDES = Path(__file__).resolve().parent / "overrides" / "water_matches.csv"

ABBREV = {
    "P": "POND", "PD": "POND", "L": "LAKE", "LK": "LAKE", "LKS": "LAKES",
    "R": "RIVER", "B": "BROOK", "BK": "BROOK", "S": "STREAM", "STR": "STREAM",
    "MTN": "MOUNTAIN", "MT": "MOUNT", "LO": "LOWER", "MD": "MIDDLE", "UP": "UPPER",
    "N": "NORTH", "E": "EAST", "W": "WEST", "SO": "SOUTH", "BR": "BRANCH",
    "ST": "SAINT", "RES": "RESERVOIR", "FLOW": "FLOWAGE", "DEADWTR": "DEADWATER",
}
STANDING = {"POND", "LAKE", "LAKES", "PONDS", "RESERVOIR", "FLOWAGE", "BOG", "QUARRY", "DEADWATER", "IMPOUNDMENT"}
FLOWING = {"RIVER", "BROOK", "STREAM", "CANAL", "BRANCH", "OUTLET", "INLET", "THOROUGHFARE"}
QUALIFIERS = {
    "LOWER", "UPPER", "MIDDLE", "LITTLE", "BIG", "GREAT", "EAST", "WEST", "NORTH",
    "SOUTH", "SMALL", "AND", "SIXTH", "SEVENTH", "EIGHTH", "NINTH", "TENTH", "FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "MAIN", "OUTER", "INNER",
}
TOWN_SUFFIX = re.compile(r"\s+(town|city|plantation|township|ut|unorganized territory|cdp)$", re.I)


ORDINALS = {
    "1ST": "FIRST", "2ND": "SECOND", "3RD": "THIRD", "4TH": "FOURTH", "5TH": "FIFTH",
    "6TH": "SIXTH", "7TH": "SEVENTH", "8TH": "EIGHTH", "9TH": "NINTH", "10TH": "TENTH",
}
# Words that don't distinguish one water from another.
NOISE = {"BIG", "GREAT", "THE", "OF", "AND", "ON"}


def tokens(s: str) -> list[str]:
    s = re.sub(r"\s+-\s+Z\d+\s*$", "", s)  # DEP suffix codes: "Corbin Pond - Z78"
    s = s.upper().replace("&", " AND ").replace("#", " ").replace("'", "")
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    return [ORDINALS.get(t, ABBREV.get(t, t)) for t in s.split()]


def _stem(t: str) -> str:
    # Possessives/plurals: HALLS ~ HALL, WOODS ~ WOOD, PONDS ~ POND.
    return t[:-1] if len(t) > 3 and t.endswith("S") and not t.endswith("SS") else t


def name_key(toks) -> str:
    return " ".join(sorted(_stem(t) for t in toks if t not in NOISE))


def distinctive(toks) -> set[str]:
    return {_stem(t) for t in toks} - {_stem(t) for t in STANDING | FLOWING | QUALIFIERS | NOISE} - {
        "CLUB", "FISH", "GAME", "SPORTSMAN", "SPORTSMEN", "KIDS", "KID", "FAMILY", "PARK", "STATE", "FARM", "FISHING", "AND"
    }


def report_variants(water: str) -> tuple[str, list[tuple[str, str]]]:
    """Return (kind, [(name_key, how)]) for a report water name, best first."""
    parens = re.findall(r"\(([^)]*)\)", water)
    main = re.sub(r"\([^)]*\)", " ", water)
    # "CARIBOU,EGG,LONG P" names a chain of ponds; try each.
    mains = [main]
    if "," in main:
        parts = [p.strip() for p in main.split(",")]
        type_word = tokens(parts[-1])[-1:] if tokens(parts[-1]) else []
        mains = [main.replace(",", " ")] + [" ".join(tokens(p) + ([] if tokens(p)[-1:] == type_word else type_word)) for p in parts]

    mt = tokens(mains[0])
    last_st = max((i for i, t in enumerate(mt) if t in STANDING | {"PDS"}), default=-1)
    last_fl = max((i for i, t in enumerate(mt) if t in FLOWING), default=-1)
    if "AND" in mt and last_st >= 0:
        kind = "multiple"
    elif last_fl > last_st:
        kind = "flowing"
    elif last_st >= 0:
        kind = "standing"
    else:
        kind = "unknown"
    type_word = next((t for t in reversed(mt) if t in STANDING | FLOWING), "")

    out: list[tuple[str, str]] = []
    for m in mains:
        base = tokens(m)
        quals: list[str] = []
        alts: list[list[str]] = []
        for p in parens:
            pt = ["LITTLE"] if p.strip().upper() == "L" else tokens(p)
            if pt and all(t in QUALIFIERS or t.isdigit() for t in pt):
                quals += pt
            elif pt:
                alts.append(pt if set(pt) & (STANDING | FLOWING) else pt + ([type_word] if type_word else []))
        out.append((name_key(base + quals), "name"))
        for a in alts:
            out.append((name_key(a + quals), "alt-name"))
    seen, uniq = set(), []
    for k, how in out:
        if k and k not in seen:
            seen.add(k)
            uniq.append((k, how))
    return kind, uniq


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def norm_town(s: str) -> str:
    s = TOWN_SUFFIX.sub("", s.strip())
    s = re.sub(r"\b(PLT|PLANTATION|TWP|TOWNSHIP)\b", "", s.upper())
    return re.sub(r"\s+", " ", s).strip()


def load_csv(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open(newline=""))) if p.exists() else []


def lake_radius_km(acres) -> float:
    a = fnum(acres)
    return math.sqrt(a * 0.0040469 / math.pi) if a else 0.0


class Towns:
    """Report town name -> boundary polygon (or Census point as a fallback)."""

    def __init__(self):
        self.geoms: dict[str, list[tuple[str, dict]]] = defaultdict(list)
        p = REF / "towns.geojson"
        if p.exists():
            for f in json.loads(p.read_text())["features"]:
                pr = {k.upper(): v for k, v in (f.get("properties") or {}).items()}
                name = pr.get("TOWN") or pr.get("NAME") or pr.get("MUNICIPALITY") or ""
                if name and f.get("geometry"):
                    g = f["geometry"]
                    g["_bbox"] = bbox(g)
                    self.geoms[norm_town(name)].append(((pr.get("COUNTY") or "").upper(), g))
        self.points = {}
        for t in load_csv(REF / "towns_census.csv"):
            self.points.setdefault(norm_town(t["NAME"]), (float(t["INTPTLAT"]), float(t["INTPTLONG"])))

    def resolve(self, town: str, county: str):
        n = norm_town(town)
        hits = self.geoms.get(n)
        if not hits and len(n) >= 6:
            # The report truncates names ("TOWNSHIP 6 NORTH OF", "RICHARDSONTOWN TW");
            # the state's names carry extra codes ("Soldiertown Twp T2 R3 NBKP").
            pref = [k for k in self.geoms if k.startswith(n) or n.startswith(k + " ")]
            if 1 <= len(pref) <= 3:
                hits = [h for k in pref for h in self.geoms[k]]
        if hits:
            same = [g for c, g in hits if county.upper() in c] or [g for _, g in hits]
            return "polygon", same
        if n in self.points:
            return "point", self.points[n]
        return None, None

    @staticmethod
    def distance(kind, ref, lat, lon) -> float:
        if kind == "polygon":
            best = float("inf")
            for g in ref:
                x0, y0, x1, y1 = g["_bbox"]
                if x0 - 0.3 <= lon <= x1 + 0.3 and y0 - 0.2 <= lat <= y1 + 0.2:
                    best = min(best, km_to_polygon(g, lon, lat))
            return best
        if kind == "point":
            return km(ref[0], ref[1], lat, lon)
        return float("inf")


NEAR_KM = 2.0  # lake edge must be within this distance of the town boundary


def main() -> int:
    lakes = [
        r for r in load_csv(REF / "lakes_dep.csv")
        if r.get("lat") and r.get("lon") and (r.get("retired") or "").strip().lower() != "yes"
    ]
    if not lakes:
        print("no lake reference data yet")
        return 1
    towns = Towns()

    # Index lakes by every name they go by. rank: 0 official name, 1 GNIS name, 2 name from notes.
    by_key: dict[str, list[tuple[dict, int]]] = defaultdict(list)
    for lk in lakes:
        lk["_lat"], lk["_lon"] = float(lk["lat"]), float(lk["lon"])
        lk["_r"] = lake_radius_km(lk["acres"])
        names = [(lk["name"].strip(), 0), (lk["gnis_name"].strip(), 1)]
        note = (lk.get("name_notes") or "").strip()
        if note and not re.search(r"part of|no 24k|missing|feature|see ", note, re.I) and set(tokens(note)) & STANDING:
            names.append((note, 2))
        for n, rank in list(names):
            for alt in re.findall(r"\(([^)]*)\)", n):
                if set(tokens(alt)) & STANDING:
                    names.append((alt, rank))
                    names.append((re.sub(r"\([^)]*\)", " ", n), rank))
        for n, rank in names:
            if n.strip():
                by_key[name_key(tokens(n))].append((lk, rank))
    all_keys = list(by_key)
    lake_by_midas = {lk["midas"]: lk for lk in lakes}
    overrides = {(o["water"].strip(), o["town"].strip()): o for o in load_csv(OVERRIDES)}

    # Totals over the rolling window of the last two seasons (see seasons.py).
    # Every water ever stocked keeps a row; waters with nothing in the window
    # show zeros and their last stocking date.
    win = seasons.window()
    prev_s, cur_s = win
    events = load_events(DATA)  # size corrections folded in
    agg: dict[tuple, dict] = {}
    for e in events:
        k = (e["water"], e["town"], e["county"])
        a = agg.setdefault(k, {"fish": 0, "fish_10in_plus": 0, "stockings": 0, "fish_prev": 0, "fish_cur": 0,
                               "last": e["date"], "species": set()})
        a["last"] = max(a["last"], e["date"])
        s_ = seasons.season_of(date.fromisoformat(e["date"]))
        if s_ not in win:
            continue
        q = int(e["qty"])
        a["fish"] += q
        a["fish_10in_plus"] += q if float(e["size_in"]) >= 10 else 0
        a["stockings"] += 1
        a["fish_prev" if s_ == prev_s else "fish_cur"] += q
        a["species"].add(e["species"].title())

    def score(cands, tkind, tref):
        """Distinct lakes with (rank, km from town edge to lake edge)."""
        by_midas: dict[str, tuple[int, float, dict]] = {}
        for lk, rank in cands:
            # Lake point to town edge, minus the lake's extent. Big lakes are long and
            # irregular, so give them extra room (Moosehead's point is ~30 km from Greenville).
            reach = lk["_r"] * (2.5 if fnum(lk["acres"]) and fnum(lk["acres"]) > 300 else 1.0)
            d = max(0.0, Towns.distance(tkind, tref, lk["_lat"], lk["_lon"]) - reach)
            cur = by_midas.get(lk["midas"])
            if cur is None or (rank, d) < (cur[0], cur[1]):
                by_midas[lk["midas"]] = (rank, d, lk)
        return sorted(by_midas.values(), key=lambda t: (t[0], t[1]))

    out, review = [], []
    for (water, town, county), a in sorted(agg.items(), key=lambda kv: (kv[0][2], kv[0][0], kv[0][1])):
        kind, variants = report_variants(water)
        tkind, tref = towns.resolve(town, county)
        row = {
            "water": water, "town": town, "county": county,
            "water_kind": {"standing": "lake/pond", "flowing": "river/stream", "multiple": "several waters", "unknown": "unknown"}[kind],
            "midas": "", "dep_name": "", "acres": "", "max_depth_ft": "", "elevation_ft": "",
            "lat": "", "lon": "", "match": "", "confidence": "",
        }
        best, how, conf = None, "", ""
        ov = overrides.get((water, town))
        if ov and ov["decision"] == "match":
            if ov["midas"] in lake_by_midas:
                # "likely" = Daniel's best-guess approval: still shown, but the page says so.
                certain = (ov.get("certainty") or "confirmed").strip() != "likely"
                best, how, conf = lake_by_midas[ov["midas"]], "override", ("high" if certain else "medium")
            else:
                print(f"override for {water}, {town}: MIDAS {ov['midas']} isn't in DEP data; ignored")
                ov = None
        if not ov and kind in ("standing", "unknown"):
            for key, method in variants:
                cands = by_key.get(key, [])
                if not cands:
                    continue
                if tkind:
                    near = [t for t in score(cands, tkind, tref) if t[1] <= NEAR_KM]
                    if near:
                        best = near[0][2]
                        if len(near) == 1:
                            how, conf = method, ("high" if near[0][0] <= 1 else "medium")
                        else:
                            margin = near[1][1] - near[0][1]
                            how = f"{method}+closest-of-{len(near)}"
                            conf = "medium" if (near[1][0] > near[0][0] or margin >= 1.0) else "low"
                        break
                else:
                    cty = county.upper()
                    in_cty = {lk["midas"]: lk for lk, r in cands if lk["county"].upper().startswith(cty)}
                    if len(in_cty) == 1:
                        best, how, conf = next(iter(in_cty.values())), method + "+only-one-in-county", "medium"
                        break
            # Tier 2: name without its qualifier ("SYSLADOBSIS L (LO)" -> "Sysladobsis Lake"),
            # only if the lake's own name has no conflicting qualifier.
            if best is None and tkind:
                base = [t for t in tokens(re.sub(r"\([^)]*\)", " ", water)) if t not in QUALIFIERS and t != "AND"]
                if base != tokens(water):
                    cands = [(lk, r) for lk, r in by_key.get(name_key(base), [])
                             if not (set(tokens(lk["name"])) & (QUALIFIERS - {"BIG", "GREAT"}))]
                    near = [t for t in score(cands, tkind, tref) if t[1] <= NEAR_KM]
                    if len(near) == 1:
                        best, how, conf = near[0][2], "name-without-qualifier", "low"
            # Tier 3: same name but pond<->lake ("CRYSTAL (ANONYMOUS) P" is DEP's "Crystal Lake").
            if best is None and tkind:
                for key, method in variants:
                    toks = key.split()
                    swapped = [{"POND": "LAKE", "LAKE": "POND"}.get(t, t) for t in toks]
                    near = [t for t in score(by_key.get(name_key(swapped), []), tkind, tref) if t[1] <= NEAR_KM]
                    if len(near) == 1:
                        best, how, conf = near[0][2], "name-pond/lake-swapped", "low"
                        break
            # Tier 4: distinctive-word overlap with a lake inside the town (club/park ponds).
            if best is None and tkind:
                want = distinctive(tokens(water))
                want_q = set(tokens(water)) & (QUALIFIERS - {"BIG", "GREAT", "AND"})
                town_words = {_stem(t) for t in tokens(town)}
                if want:
                    scored = []
                    for key, lst in by_key.items():
                        have = distinctive(key.split())
                        shared = want & have
                        if not shared:
                            continue
                        # "MOOSE P" must not become "Little Moose Pond", nor LOWER EAST -> West.
                        if (set(key.split()) & (QUALIFIERS - {"BIG", "GREAT", "AND"})) != want_q:
                            continue
                        jac = len(shared) / len(want | have)
                        if jac >= 0.34:
                            for rank, d, lk in score(lst, tkind, tref):
                                # Sharing only the town's name ("RANGELEY GUIDES P" vs Rangeley
                                # Lake) counts only for small ponds.
                                if shared <= town_words and (fnum(lk["acres"]) or 0) > 25:
                                    continue
                                if d <= 0.5:
                                    scored.append((jac, -d, lk))
                    if scored:
                        scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
                        best, how, conf = scored[0][2], f"word-overlap({scored[0][0]:.2f})", "low"
            if best is None and tkind and variants:
                k0 = variants[0][0]
                fuzzy = []
                k0_q = set(k0.split()) & (QUALIFIERS - {"BIG", "GREAT", "AND"})
                for key in all_keys:
                    if (set(key.split()) & (QUALIFIERS - {"BIG", "GREAT", "AND"})) != k0_q:
                        continue
                    r = SequenceMatcher(None, k0, key).ratio()
                    if r >= 0.85:
                        for rank, d, lk in score(by_key[key], tkind, tref):
                            if d <= 1.0:
                                fuzzy.append((r, -d, lk))
                if fuzzy:
                    fuzzy.sort(key=lambda t: (t[0], t[1]), reverse=True)
                    best, how, conf = fuzzy[0][2], f"fuzzy({fuzzy[0][0]:.2f})", "low"

        if best is not None:
            row.update(
                midas=best["midas"], dep_name=best["name"] or best["gnis_name"], acres=best["acres"],
                max_depth_ft=round(float(best["max_depth_ft"])) if best["max_depth_ft"] else "",
                elevation_ft=best["elevation_ft"], lat=round(best["_lat"], 5), lon=round(best["_lon"], 5),
                match=how, confidence=conf,
            )
            if how == "override" and (ov.get("acres") or "").strip() == "hide":
                row["acres"] = ""  # DEP's acreage covers only part of this water (see overrides/README.md)
            if conf == "low":
                review.append(row)
        elif ov:
            row["match"] = "none (confirmed: not in DEP lake data)"
        elif kind in ("standing", "unknown"):
            row["match"] = "UNMATCHED" + ("" if tkind else " (town not found)")
            review.append(row)
        elif kind == "multiple":
            row["match"] = "n/a (report lists several waters together)"
        else:
            row["match"] = "n/a (flowing water)"

        ac = fnum(row["acres"])
        row.update(
            window=f"{seasons.label(prev_s)} + {seasons.label(cur_s)}",
            stockings=a["stockings"], fish=a["fish"], fish_10in_plus=a["fish_10in_plus"],
            fish_per_acre=round(a["fish"] / ac, 1) if ac else "",
            fish_last_season=a["fish_prev"], fish_this_season=a["fish_cur"],
            species=", ".join(sorted(a["species"])), last_stocked=a["last"],
        )
        out.append(row)

    fields = list(out[0].keys())
    for path, rows in ((DATA / "waters.csv", out), (DATA / "waters_review.csv", review)):
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    standing = [r for r in out if r["water_kind"] in ("lake/pond", "unknown")]
    matched = [r for r in standing if r["midas"]]
    by_conf = {c: sum(1 for r in matched if r["confidence"] == c) for c in ("high", "medium", "low")}
    print(f"waters: {len(out)} total, {len(standing)} lakes/ponds, {len(matched)} matched {by_conf}, "
          f"{len(standing) - len(matched)} unmatched, {len(review)} rows to review")
    return 0


if __name__ == "__main__":
    sys.exit(main())
