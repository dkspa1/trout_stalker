"""Fishing tips never tell a reader something the rules or the water don't allow. Free; no AI.

The tips on water pages (site/tips.py + site/tips.yml) are picked by code that gates them by IFW's rules.
This check does NOT trust that code: it re-reads IFW's text itself and reads each tip's actual words, for
every water page on 24 days across a year (the 1st and 15th of each month), so a card edit that slips a
worm into an artificial-lures-only October, or an ice tip onto a pond closed to ice fishing, fails here.

Checks:
  closed_no_tips     no tips on a day IFW closes the water (S-10, "Closed to all fishing from ...", a closed clause)
  bait_allowed       tips that name bait (worms, dough or cut bait, dead or live baitfish) only where a confident
                     rules match allows bait that day (not artificial lures only / fly fishing only)
  live_bait_allowed  live smelts/shiners only where live fish are allowed: no S-4, and S-11 or South Zone general law
  lures_allowed      tips that name lures, jigs or trolling only where a confident match allows lures that day
                     (not fly fishing only); never on waters we couldn't match or that IFW lists in stretches
  flies_allowed      fly tips only where a confident match is open that day, or on a river in the general
                     season (Apr 1 - Sep 30) with no IFW listing of that name closing it, limiting it (S-9)
                     or changing its season
  ice_open           ice-season tips (and the winter ice-safety line) on lakes and ponds only where IFW's
                     match leaves the water open to ice fishing: A/B or IFW's words in the North Zone,
                     no CI anywhere in the South Zone
  depth_capped       "about X to Y feet" never deeper than the water's mapped max depth; unknown-depth waters
                     never get a range starting at 10 ft or deeper
  no_near_duplicates cards marked avoid_with never show together; no card twice; at most 3 tips + 1 safety line
  filled             no unfilled {token} left in any tip

    python ops/checks/check_tips.py               # exit 1 if any FAIL
    python ops/checks/check_tips.py --json
    python ops/checks/check_tips.py --self-test   # plant problems in a copy of tips.yml; each must be caught
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
import tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scraper"), str(ROOT / "site")]

import boat_launches  # noqa: E402
import rules_match  # noqa: E402
import tips  # noqa: E402
from events import load_events  # noqa: E402

SHOW = 5
YEAR = 2027
DAYS = [date(YEAR, m, d) for m in range(1, 13) for d in (1, 15)]
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], 1)}

# What a tip's words ask the reader to use (read from the text, not from the card's own labels)
BAIT = re.compile(r"\bworms?\b|dough bait|cut bait|dead (?:smelt|minnow)|shiners or smelts|smelts or shiners|live (?:smelts|shiners)", re.I)
LIVE = re.compile(r"shiners or smelts|smelts or shiners|live (?:smelts|shiners)", re.I)
LURE = re.compile(r"spinners?\b|spoons?\b|\bjig|lures?\b|rattle bait|tube jig|bucktail|downrigger|lead-core|\btroll|soft plastic", re.I)
FLY = re.compile(r"\bfl(?:y|ies)\b|nymph|streamer|\bdr(?:y|ies)\b|elk hair|woolly bugger|soft hackle|grey ghost|black ghost|"
                 r"\bhex\b|wulff|hornberg|red quill|hendrickson|caddis|stonefl|blue-winged|damsel|midge|terrestrial", re.I)
CODE = re.compile(r"(?<![\w-])(ALO|FFO|CI|CO|A|B|S-\d+)(?= \(|[.,]|$)")
CLAUSE = re.compile(r"From ([A-Z][a-z]+ \d+) ?- ?([A-Z][a-z]+ \d+):")

results: list[dict] = []


def check(cid, level, msg, **details):
    results.append({"id": cid, "level": level, "message": msg, **({"details": details} if details else {})})


def _md(s):
    m, d = s.split()
    return MONTHS[m], int(d)


def _in(day, a, b):
    x = (day.month, day.day)
    return a <= x <= b if a <= b else (x >= a or x <= b)


def ifw(reg: str | None, zone: str, day: date) -> dict:
    """Our own reading of one IFW listing on one day (independent of site/tips.py)."""
    if not reg:
        return {"matched": False}
    body = reg.split("except:", 1)[1] if "except:" in reg else ""
    sectioned = bool(re.search(r"(?:^\s*|[.:]\s+)- (?=[A-Z])|That portion|Ice [Ff]ishing:|Open [Ww]ater [Ff]ishing:", body))
    parts = CLAUSE.split(body)
    active = set(CODE.findall(parts[0]))
    closed = False
    for i in range(1, len(parts), 3):
        if _in(day, _md(parts[i]), _md(parts[i + 1])):
            active |= set(CODE.findall(parts[i + 2]))
            closed |= bool(re.search(r"Closed to (?:all )?fishing", parts[i + 2]))
    for a, b in re.findall(r"Closed to all fishing from ([A-Z][a-z]+ \d+) ?- ?([A-Z][a-z]+ \d+)", body):
        closed |= _in(day, _md(a), _md(b))
    closed |= "S-10" in active and _in(day, (12, 1), (3, 31))
    any_ci = "CI" in CODE.findall(body)
    explicit_open = bool({"A", "B"} & set(CODE.findall(body)) or re.search(r"[Oo]pen to ice fishing", body))
    return {"matched": True, "sectioned": sectioned, "active": active, "closed": closed, "zone": zone,
            "ice_ok": not any_ci and (explicit_open or (zone == "South" and not sectioned))}


def river_flies_ok(day: date, listings: list[str]) -> bool:
    return _in(day, (4, 1), (9, 30)) and not any(
        re.search(r"[Cc]losed|S-9|S-10|(?<![\w-])CO(?= \()|(?<![\w-])[AB](?= \()", x) for x in listings)


def render(cards, safety) -> list[dict]:
    """Every water page's tips on every check day, with the facts this check needs."""
    pages = [p for p in json.loads((ROOT / "site" / "seo" / "pages.json").read_text())["pages"] if p["type"] == "water"]
    by_row = defaultdict(list)
    for ev in load_events(ROOT / "data"):
        by_row[(ev["water"], ev["town"])].append(ev)
    found, _ = rules_match.match(pages)
    by_name = defaultdict(list)
    for L in csv.DictReader((ROOT / "data" / "reference" / "special_laws.csv").open()):
        by_name[rules_match.name_key(L["water"])].append(L["regulation"])
    launches = {}
    for i, ls in boat_launches.match([p["entity"] for p in pages], boat_launches.load()).items():
        launches[pages[i]["path"]] = "the " + boat_launches.describe(ls[0])["title"].split(" (")[0].lower()
    rows = []
    for p in pages:
        e = p["entity"]
        evs = [ev for k in e["row_keys"] for ev in by_row[tuple(k)]]
        rec = found.get(p["path"]) or {}
        same = [x for n in {e["name"], *e.get("report_names", [])} for x in by_name.get(rules_match.name_key(n), [])]
        for day in DAYS:
            t = tips.tags(p, evs, rec.get("regulation"), launches.get(p["path"]), day, rec.get("zone", ""), same)
            rows.append({"path": p["path"], "day": day, "kind": t["kind"], "phase": t["phase"],
                         "maxd": float(e["max_depth_ft"]) if e.get("max_depth_ft") else None,
                         "ifw": ifw(rec.get("regulation"), rec.get("zone", ""), day), "same": same,
                         "picked": tips.pick(t, p, cards, safety)})
    return rows


def audit(rows, cards) -> None:
    bad = defaultdict(list)
    avoid = {c["id"]: set(c.get("avoid_with", [])) for c in cards}
    shown = 0
    for r in rows:
        if not r["picked"]:
            continue
        shown += 1
        where = f'{r["path"]} {r["day"]:%b %-d}'
        g = r["ifw"]
        if g["matched"] and g["closed"]:
            bad["closed_no_tips"].append(where)
        ids = [x["id"] for x in r["picked"]]
        if len(ids) != len(set(ids)) or sum(x["slot"] != "safety" for x in r["picked"]) > tips.MAX_TIPS \
                or any(avoid.get(a, set()) & set(ids) for a in ids):
            bad["no_near_duplicates"].append(f"{where}: {' | '.join(ids)}")
        open_ok = g["matched"] and not g.get("sectioned") and not g.get("closed")
        act = g.get("active", set())
        for x in r["picked"]:
            txt, tag = x["text"], f'{where} [{x["id"]}]'
            if "{" in txt or "}" in txt:
                bad["filled"].append(tag)
            if BAIT.search(txt) and not (open_ok and not {"ALO", "FFO"} & act):
                bad["bait_allowed"].append(tag)
            if LIVE.search(txt) and not (open_ok and "S-4" not in act and ("S-11" in act or g.get("zone") == "South")):
                bad["live_bait_allowed"].append(tag)
            if LURE.search(txt) and not (open_ok and "FFO" not in act):
                bad["lures_allowed"].append(tag)
            if FLY.search(txt) and not LURE.search(txt) and not (
                    open_ok or (r["kind"] == "river" and not g.get("closed") and river_flies_ok(r["day"], r["same"]))):
                bad["flies_allowed"].append(tag)
            if r["kind"] == "still" and r["phase"] in ("ice",) and x["id"] != "kids-water" and not (g["matched"] and g["ice_ok"]):
                bad["ice_open"].append(tag)
            if "guaranteed safe" in txt and not (g["matched"] and g["ice_ok"]):
                bad["ice_open"].append(tag)
            for lo, hi in re.findall(r"about (\d+) to (\d+) feet", txt):
                if (r["maxd"] is None and int(lo) >= 10) or (r["maxd"] is not None and int(hi) > r["maxd"]):
                    bad["depth_capped"].append(f"{tag} {lo}-{hi} ft, max {r['maxd']}")
    names = {"closed_no_tips": "no tips while a water is closed", "bait_allowed": "bait only where allowed",
             "live_bait_allowed": "live bait only where allowed", "lures_allowed": "lures only where allowed",
             "flies_allowed": "flies only where open", "ice_open": "ice tips only where open to ice fishing",
             "depth_capped": "depth ranges within the water's depth", "no_near_duplicates": "no doubled tips",
             "filled": "every tip fully filled in"}
    for cid, label in names.items():
        if bad[cid]:
            check(cid, "FAIL", f"{len(bad[cid])} tips break '{label}'", examples=bad[cid][:SHOW])
        else:
            check(cid, "PASS", f"{label}: all {shown:,} page-days with tips pass")


def run(cards_path: Path) -> list[dict]:
    results.clear()
    cards, safety = tips.load_cards(cards_path), tips.load_safety(cards_path)
    audit(render(cards, safety), cards)
    return list(results)


def self_test() -> int:
    """Plant one problem at a time in a copy of tips.yml; each must turn its check to FAIL."""
    src = (ROOT / "site" / "tips.yml").read_text()
    plants = [
        ("worm tip with no method gate", "bait_allowed",
         lambda s: s.replace("- id: settled-bait\n  slot: how\n  priority: 4\n  methods: [bait]",
                             "- id: settled-bait\n  slot: how\n  priority: 4")),
        ("tip-up gated as a lure", "bait_allowed",
         lambda s: s.replace("- id: ice-tipup-dead\n  slot: rig\n  priority: 6\n  methods: [bait]",
                             "- id: ice-tipup-dead\n  slot: rig\n  priority: 6\n  methods: [lure]")),
        ("depth range not capped", "depth_capped",
         lambda s: s.replace("typically {d:15-30} and close", "typically about 15 to 300 feet and close")),
        ("unfilled token", "filled",
         lambda s: s.replace("Small ponds warm up quickly in summer.", "Small ponds {oops} warm up quickly in summer.")),
    ]
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        clean = {r["id"]: r["level"] for r in run(ROOT / "site" / "tips.yml")}
        ok = all(v == "PASS" for v in clean.values())
        failures += not ok
        print(f"[{'ok  ' if ok else 'BAD '}] current tips.yml passes check_tips")
        for name, cid, fn in plants:
            planted = fn(src)
            assert planted != src, f"plant '{name}' did not apply (tips.yml changed?)"
            p = Path(tmp) / "tips.yml"
            p.write_text(planted)
            got = {r["id"]: r["level"] for r in run(p)}.get(cid)
            ok = got == "FAIL"
            failures += not ok
            print(f"[{'ok  ' if ok else 'MISS'}] {name}: {cid} -> {got} (expected FAIL)")
    print(f"\n{len(plants) + 1 - failures} of {len(plants) + 1} tips tests passed")
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    res = run(ROOT / "site" / "tips.yml")
    if a.json:
        print(json.dumps({"checks": res}, indent=1, default=str))
    else:
        for r in res:
            print(f"[{'ok  ' if r['level'] == 'PASS' else 'FAIL'}] {r['id']}: {r['message']}")
            for x in (r.get("details") or {}).get("examples", []):
                print(f"        {x}")
        n = sum(r["level"] == "FAIL" for r in res)
        print(f"\n{len(res) - n} passed, 0 warnings, {n} failed")
    return 1 if any(r["level"] == "FAIL" for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
