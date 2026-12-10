"""Fishing tips for water pages: tag each water from our data, then pick cards from site/tips.yml.

DRAFT (Dec 9, 2026): not wired into build_site.py yet. Preview with ops/tools/tips_preview.py.

How it works
  1. tags(): facts about a water on a given day, all from data we already have:
       static   kind (still/river), size band, depth band, cold (north or high: later ice-out), species,
                big fish stocked in the past 18 months, boat launch
       dynamic  phase of the year, how fresh the last stocking is
       rules    only from a CONFIDENT IFW match (rules_match.py). IFW's dated clauses ("From October 1 -
                November 30: ALO ...") apply only inside their dates; codes outside a clause apply all year.
  2. pick(): each card in tips.yml lists conditions. A page shows at most one card per slot
     (where / how / when / care), MAX_TIPS in all. Ties and phrasing variants are chosen by a hash of the
     page address, so neighbouring pages with the same tags still read differently, and a page reads
     the same on every build until its tags change.

Safety rules (enforced here, not in the wording):
  - "how" cards name a method (bait, lures, flies). They show only where a confident rules match allows
    that method on that day. Unmatched or sectioned waters (rivers split into stretches, "Ice fishing:" /
    "Open water fishing:" sections) get method-free cards only.
  - Ice-season cards need the matched rules to say the water is open to ice fishing (A, B or IFW's words),
    and never CI. Ice safety card never says ice is safe.
  - No tips while a water is closed to all fishing (S-10, "Closed to all fishing from ...").
  - Tips never restate a rule; at most they point to the rules box.
  - Tips carry no data numbers (counts, dates, depths are already on the page once; "show each number once").
"""

from __future__ import annotations

import hashlib
import re
from datetime import date
from pathlib import Path

import yaml

SITE = Path(__file__).resolve().parent
MAX_TIPS = 3
MIN_EXTRA = 3
# South Zone general law: lakes and ponds open to ice and open water fishing all year unless IFW's listing
# says otherwise (CI, closed seasons). North Zone: closed Oct 1 - Mar 31 unless coded A or B.
# On (Daniel, Dec 9): based on the lawbook's statewide general law, which has no size limit. (One IFW blog
# post says "over 10 acres"; nothing official closes smaller ponds.) Waters we couldn't match stay tip-free.
SOUTH_GENERAL_LAW = True  # "when" and "care" cards show only at this priority or higher (the generic ones add little)
SLOTS = ("where", "how", "rig", "when", "care")  # rig = ice tip-ups, shown beside a jigging tip

SP_WORD = {"BROOK TROUT": "brook trout", "BROWN TROUT": "brown trout", "RAINBOW TROUT": "rainbow trout",
           "L.L. SALMON": "landlocked salmon", "SPLAKE": "splake", "LAKE TROUT": "lake trout",
           "TIGER TROUT": "tiger trout"}
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], 1)}


# ---------- rules: what IFW's matched text allows on a given day ----------

def _md(s: str) -> tuple[int, int]:
    m, d = s.split()
    return MONTHS[m], int(d)


def _in(day: date, a: tuple[int, int], b: tuple[int, int]) -> bool:
    x = (day.month, day.day)
    return a <= x <= b if a <= b else (x >= a or x <= b)  # wraps the new year (Oct 1 - Mar 31)


CODE = re.compile(r"(?<![\w-])(ALO|FFO|CI|CO|A|B|S-\d+)(?= \(|[.,]|$)")
CLAUSE = re.compile(r"From ([A-Z][a-z]+ \d+) ?- ?([A-Z][a-z]+ \d+):")
CLOSED = re.compile(r"Closed to all fishing from ([A-Z][a-z]+ \d+) ?- ?([A-Z][a-z]+ \d+)")


def rules_today(reg: str | None, day: date, zone: str = "", still: bool = True) -> dict:
    """{'matched', 'sectioned', 'codes' (active today), 'closed', 'ice_open', 'methods'}"""
    if not reg:
        return {"matched": False, "sectioned": False, "codes": set(), "closed": False, "ice_open": False,
                "clause_today": False, "south_general": False, "methods": set()}
    body = reg.split("except:", 1)[1] if "except:" in reg else ""
    # rivers listed in stretches ("- From its source ... downstream to ..."), or separate ice/open-water sections.
    # (A dash inside a date range, "October 1 - November 30", is not a section.)
    sectioned = bool(re.search(r"(?:^\s*|[.:]\s+)- (?=[A-Z])|That portion|Ice [Ff]ishing:|Open [Ww]ater [Ff]ishing:", body))
    # split into the all-year part and dated clauses
    parts = CLAUSE.split(body)
    codes = set(CODE.findall(parts[0]))
    clause_today = False  # a dated IFW clause covers today, i.e. the water is explicitly listed for this time of year
    for i in range(1, len(parts), 3):
        if _in(day, _md(parts[i]), _md(parts[i + 1])):
            codes |= set(CODE.findall(parts[i + 2]))
            clause_today = True
            if re.search(r"Closed to (all )?fishing", parts[i + 2]):
                clause_today = False
                codes.add("closed-clause")
    closed = any(_in(day, _md(a), _md(b)) for a, b in CLOSED.findall(body))
    closed |= "S-10" in codes and _in(day, (12, 1), (3, 31))
    closed |= "closed-clause" in codes
    open_water_closed = "CO" in codes and _in(day, (10, 1), (3, 31))
    no_ci = "CI" not in CODE.findall(body)
    ice_open = no_ci and bool({"A", "B"} & codes or re.search(r"[Oo]pen to ice fishing", body))
    south_general = bool(SOUTH_GENERAL_LAW and zone == "South" and still and not sectioned and not closed)
    if south_general and no_ci:
        ice_open = True  # IFW's listing for this water doesn't close it to ice fishing
    methods = set()
    if not (closed or sectioned):
        methods = {"fly"}
        if "FFO" not in codes:
            methods.add("lure")
            if "ALO" not in codes:
                methods.add("bait")
                # live baitfish/smelts: South Zone general law allows them; North Zone only with S-11. S-4 bans them.
                if "S-4" not in codes and ("S-11" in codes or zone == "South"):
                    methods.add("live_bait")
    return {"matched": True, "sectioned": sectioned, "codes": codes, "closed": closed,
            "open_water_closed": open_water_closed, "ice_open": ice_open, "clause_today": clause_today,
            "south_general": south_general, "methods": methods}


def fly_general_ok(day: date, listings: list[str] | None) -> bool:
    """Flies on a river we can't read rule by rule (unmatched, or listed in stretches). General law: rivers
    open Apr 1 - Sep 30, and flies are legal all of it (Aug 16 - Sep 30 is lures/flies only; Maine law counts
    flies as artificial lures, so ALO and FFO allow them too). `listings` = every IFW listing with this water's
    name, any town: if any of them closes fishing, limits who may fish (S-9) or changes the season, we can't
    tell which stretch it is, so nothing shows."""
    if not _in(day, (4, 1), (9, 30)):
        return False
    return not any(re.search(r"[Cc]losed|S-9|S-10|(?<![\w-])CO(?= \()|(?<![\w-])[AB](?= \()", x) for x in (listings or []))


# ---------- phase of the year ----------

def phase(day: date, kind: str, cold: bool) -> str:
    """ice | ice_out | spring | summer | fall | freeze_up. 'cold' (north of ~45°N or above 1,200 ft) runs
    about two weeks later in spring and earlier in fall. Rivers use the same calendar; their cards read
    'ice' as winter and 'ice_out' as spring high water."""
    md = (day.month, day.day)
    shift = 15 if cold else 0

    def at(m, d):  # month/day moved later by `shift` days (approximate, fine at this resolution)
        doy = date(2001, m, d).toordinal() + shift
        x = date.fromordinal(doy)
        return x.month, x.day

    if md >= (12, 1) or md < (1, 1):
        return "freeze_up"
    if md < at(4, 10):
        return "ice"
    if md < at(5, 10):
        return "ice_out"
    if md < (6, 20):
        return "spring"
    if md < ((9, 1) if cold else (9, 15)):
        return "summer"
    return "fall"


# ---------- tags ----------

def tags(page: dict, events: list[dict], reg: str | None, launch: str | None, day: date, zone: str = "",
         same_name: list[str] | None = None) -> dict:
    """page = pages.json water entry; events = its stockings (dicts with date, species, qty, size_in)."""
    e = page["entity"]
    kind = "river" if e["kind"] == "river/stream" else "still"
    acres = float(e["acres"]) if e.get("acres") else None
    depth = float(e["max_depth_ft"]) if e.get("max_depth_ft") else None
    lat = float(e["lat"]) if e.get("lat") else None
    elev = float(e["elevation_ft"]) if e.get("elevation_ft") else 0
    cold = (lat or 0) >= 45.0 or elev >= 1200
    past = sorted((ev for ev in events if ev["date"] <= day.isoformat()), key=lambda ev: ev["date"], reverse=True)
    # 18 months, so a water stocked once a year (often early fall) keeps its species until the next stocking
    recent = [ev for ev in past if (day - date.fromisoformat(ev["date"])).days <= 548]
    by_sp: dict[str, int] = {}
    for ev in recent:
        by_sp[ev["species"]] = by_sp.get(ev["species"], 0) + int(ev["qty"])
    species = [s for s, _ in sorted(by_sp.items(), key=lambda kv: -kv[1])]
    # "fresh" counts catchable-size fish only: fingerlings (often dropped by air into remote ponds) aren't
    # catchable for months and aren't released at a road access
    catchable = [ev for ev in past if float(ev["size_in"] or 0) >= 8]
    days = (day - date.fromisoformat(catchable[0]["date"])).days if catchable else None
    ph = phase(day, kind, cold)
    r = rules_today(reg, day, zone, kind == "still")
    if kind == "river" and (not r["matched"] or r["sectioned"]) and fly_general_ok(day, same_name):
        r["methods"] = r["methods"] | {"fly_general"}  # hatch cards only (they list fly_general)
    return {
        "kind": kind,
        "size": None if acres is None else "small" if acres < 30 else "mid" if acres < 300 else "big",
        "depth": None if depth is None else "shallow" if depth < 20 else "mid" if depth < 40 else "deep",
        "cold": cold,
        "species": species,
        "main": species[0] if species else None,
        "big_fish": any(float(ev["size_in"] or 0) >= 14 for ev in recent),
        "launch": launch,  # name of the main matched boat launch, or None
        "phase": ph,
        "day": day,
        # fresh = stocked in the last 2 weeks; settling = 2-6 weeks; else none
        "fresh": "none" if days is None else "fresh" if days <= 14 else "settling" if days <= 42 else "none",
        "rules": r,
    }


# ---------- picking cards ----------

def load_cards(path: Path = SITE / "tips.yml") -> list[dict]:
    return yaml.safe_load(path.read_text())["cards"]


def load_safety(path: Path = SITE / "tips.yml") -> dict:
    return yaml.safe_load(path.read_text())["safety"]


def _h(*xs) -> int:
    return int(hashlib.sha1("|".join(map(str, xs)).encode()).hexdigest()[:8], 16)


def matches(card: dict, t: dict) -> bool:
    w = card.get("when", {})
    r = t["rules"]
    if r["closed"]:
        return False
    # Winter: tips only where the matched rules say the water is open then. Ice on still water needs
    # "open to ice fishing"; December open water and winter rivers need a dated IFW clause covering today.
    if t["phase"] == "ice" and t["kind"] == "still" and not (r["matched"] and r["ice_open"]):
        return False
    if (t["phase"] == "freeze_up" or (t["phase"] == "ice" and t["kind"] == "river")) and not (
            r["matched"] and not r["sectioned"] and (r["clause_today"] or "A" in r["codes"] or r["south_general"])):
        return False
    if r.get("open_water_closed") and t["phase"] not in ("ice",):
        return False
    for key in ("kind", "phase", "fresh", "size", "depth"):
        if key in w and t[key] not in (w[key] if isinstance(w[key], list) else [w[key]]):  # null in the list = unknown
            return False
    if "species_all" in w and not set(w["species_all"]) <= set(t["species"]):
        return False
    if "species_any" in w and not set(w["species_any"]) & set(t["species"]):
        return False
    if "main_in" in w and t["main"] not in w["main_in"]:
        return False
    if "days" in w:  # e.g. ["05-01", "06-10"]: a hatch window, ~2 weeks later on cold (north or high) waters
        shift = 15 if t["cold"] else 0
        lo, hi = (date.fromordinal(date(2001, int(x[:2]), int(x[3:])).toordinal() + shift) for x in w["days"])
        if not _in(t["day"], (lo.month, lo.day), (hi.month, hi.day)):
            return False
    if w.get("cold") is not None and t["cold"] != w["cold"]:
        return False
    if w.get("big_fish") and not t["big_fish"]:
        return False
    if w.get("ice_open") and not r["ice_open"]:
        return False
    for c in w.get("codes_any", []):
        if c in r["codes"]:
            break
    else:
        if w.get("codes_any"):
            return False
    if card.get("methods"):  # needs a confident match allowing at least one of these methods today
        if not set(card["methods"]) & r["methods"]:
            return False
    if not t["species"] and card["id"] not in ("ice-safety", "kids-water"):
        return False  # nothing stocked here in the past year: tips would be guesses
    return True


DEPTH = re.compile(r"\{d:(\d+)-(\d+)\}")


def _depths(text: str, maxd: float | None) -> str | None:
    """{d:15-30} -> '15 to 30 feet', a typical range for that species and season (advice, not data).
    Capped to the water's mapped max depth; dropped (None) when the water is too shallow for it, or when
    depth is unknown and the range starts at 10 ft or deeper (another phrasing is used instead)."""
    def one(m):
        lo, hi = int(m.group(1)), int(m.group(2))
        if maxd is None:
            if lo >= 10:
                raise ValueError
        else:
            hi = min(hi, int((maxd - 2) // 5 * 5))  # stay a little off the deepest point, round down to 5 ft
            if hi < lo + 5:
                raise ValueError
        return f"about {lo} to {hi} feet"  # "about": typical for the species and season, not measured here
    try:
        return DEPTH.sub(one, text)
    except ValueError:
        return None


def fill(text: str, t: dict, page: dict) -> str | None:
    if "{launch}" in text and not t["launch"]:
        return None
    e = page["entity"]
    text = _depths(text, float(e["max_depth_ft"]) if e.get("max_depth_ft") else None)
    if text is None:
        return None
    main = SP_WORD.get(t["main"] or "", "trout")
    vals = {"name": e["name"], "species": main, "Species": main[0].upper() + main[1:],
            "town": (e.get("towns") or [""])[0], "launch": t["launch"] or "",
            "water": {"still": "pond" if (t["size"] in (None, "small")) else "lake", "river": "river"}[t["kind"]]}
    if re.search(r"\b(Brook|Stream)\b", e["name"]):
        vals["water"] = "brook" if "Brook" in e["name"] else "stream"
    elif re.search(r"\bLake\b", e["name"]):
        vals["water"] = "lake"
    elif re.search(r"\bPond\b", e["name"]):
        vals["water"] = "pond"
    class Keep(dict):  # an unknown {token} stays visible (check_tips.py fails on it) instead of crashing the build
        def __missing__(self, k):
            return "{" + k + "}"
    return text.format_map(Keep(vals))


def pick(t: dict, page: dict, cards: list[dict], safety: dict | None = None) -> list[dict]:
    """[{'id', 'slot', 'text'}] in slot order, at most MAX_TIPS, plus a fixed ice-safety line (outside the
    limit) whenever a still water's tips fall in ice season, December or ice-out. 'how' is skipped when no
    method is allowed."""
    path = page["path"]
    out = []
    for slot in SLOTS:
        cands = [c for c in cards if c["slot"] == slot and matches(c, t)
                 and (slot in ("where", "how", "rig") or c.get("priority", 1) >= MIN_EXTRA)]
        chosen = {x["id"] for x in out}
        cands = [c for c in cands if not chosen & set(c.get("avoid_with", []))]  # no near-duplicate pairs
        if not cands:
            continue
        top = max(c.get("priority", 1) for c in cands)
        cands = sorted((c for c in cands if c.get("priority", 1) == top), key=lambda c: _h(path, c["id"]))
        for c in cands:
            # phrasings with depth ranges first when they fit this water; then by page address
            vs = sorted(c["text"], key=lambda v: (not DEPTH.search(v), _h(path, c["id"], v)))
            texts = [x for x in (fill(v, t, page) for v in vs) if x]
            if texts:
                out.append({"id": c["id"], "slot": slot, "text": texts[0]})
                break
    # keep where + how when both exist; then the higher-priority of when/care
    if len(out) > MAX_TIPS:
        core = [x for x in out if x["slot"] in ("where", "how", "rig")]
        extra = sorted((x for x in out if x["slot"] in ("when", "care")),
                       key=lambda x: -next(c.get("priority", 1) for c in cards if c["id"] == x["id"]))
        out = core + extra[: MAX_TIPS - len(core)]
    key = {"ice": "ice", "freeze_up": "ice", "ice_out": "ice_out"}.get(t["phase"])
    # winter line only where people may be on the ice to fish (not on CI waters); ice-out line everywhere
    if key == "ice" and not t["rules"]["ice_open"]:
        key = None
    if out and safety and key and t["kind"] == "still":
        out.append({"id": f"safety-{key}", "slot": "safety", "text": safety[key]})
    return out
