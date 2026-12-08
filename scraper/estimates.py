"""Next-stocking estimates: when each water is usually first stocked in spring and in fall.

Method ("option C", chosen Dec 7 after backtesting 2018-2025, each year predicted only from
earlier years; see TODO.md and the FAQ):
- History = the state's annual reports 2010-2025 (data/history/stockings.csv) plus this
  year's report (data/stocking_events.csv). Spring = Mar-Aug, fall = Sep-Feb (Jan-Feb count
  toward the previous fall). For each water and season we take the FIRST stocking date of
  each year.
- Spring 2020 is left out: first stockings ran ~10 days early statewide that year (half of
  all waters >10 days early; no other year is close), so it would skew later estimates.
- Needs the water stocked in >= 4 past seasons, >= 3 of them in the last 8 and >= 2 in the
  last 5. Typical date = median of the last 8 seasons' first dates. Spread = middle half
  of those dates.
    spread <= 7 days  -> range = typical date +/- 10 days  ("steady")
    spread <= 14 days -> range = typical date +/- 14 days  ("medium")
    otherwise         -> no range; shown as "timing varies"  ("erratic")
- Backtest 2021-2025: ranges shown for ~88% (spring) / ~80% (fall) of eligible waters and
  right ~81% / ~84% of the time.
It's an estimate: the state doesn't publish a schedule.
"""

from __future__ import annotations

import csv
import statistics as st
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "history" / "stockings.csv"
# Old report names that are the same water as a page today (renamed, or the old PDF cut the
# town short). Rows are added only after Daniel approves them.
RENAMES = ROOT / "scraper" / "overrides" / "history_renames.csv"
SKIP = {("spring", 2020)}
SEASON_TXT = {"spring": "springs", "fall": "falls"}


def season_of(d: date) -> tuple[str, int]:
    if 3 <= d.month <= 8:
        return "spring", d.year
    return "fall", d.year if d.month >= 9 else d.year - 1


def _offset(season: str, year: int, d: date) -> int:
    """Days from Jan 1 of the season's year (fall dates in Jan-Feb run past 365)."""
    return (d - date(year, 1, 1)).days


def _pct(v: list[float], q: float) -> float:
    v = sorted(v)
    i = q * (len(v) - 1)
    lo = int(i)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def first_dates(pages: list[dict], events: list[dict]) -> dict:
    """(page path, season) -> {season year: day offset of that year's first stocking}."""
    keys = {}
    for p in pages:
        if p["type"] == "water":
            for wk, tk in p["entity"]["row_keys"]:
                keys[(wk, tk)] = p["path"]
    ren = {}
    if RENAMES.exists():
        ren = {(r["history_water"], r["history_town"]): (r["water"], r["town"]) for r in csv.DictReader(RENAMES.open())}
    rows = []
    if HISTORY.exists():
        for r in csv.DictReader(HISTORY.open()):
            w, t = ren.get((r["water"], r["town"]), (r["water"], r["town"]))
            rows.append((w, t, r["date"]))
    last_hist = max((d for _, _, d in rows), default="0000")
    rows += [(e["water"], e["town"], e["date"]) for e in events if e["date"] > last_hist[:4] + "-12-31"]
    first = defaultdict(dict)
    for water, town, ds in rows:
        path = keys.get((water, town))
        if not path:
            continue
        d = date.fromisoformat(ds)
        s, y = season_of(d)
        if (s, y) in SKIP:
            continue
        x = _offset(s, y, d)
        if x < first[(path, s)].get(y, 10**6):
            first[(path, s)][y] = x
    return first


def estimate(years: dict, season: str, target: int) -> dict | None:
    """The estimate for `season` of `target` year, from seasons before it. None = not enough history."""
    prior = {y: x for y, x in years.items() if y < target}
    last8 = [x for y, x in prior.items() if y >= target - 8]
    if len(prior) < 4 or len(last8) < 3 or sum(1 for y in prior if y >= target - 5) < 2:
        return None
    spread = _pct(last8, 0.75) - _pct(last8, 0.25)
    med = round(st.median(last8))
    n8 = sum(1 for y in range(target - 8, target) if (season, y) not in SKIP)
    base = {"season": season, "year": target, "stocked": len(last8), "of": n8}
    if spread > 14:
        return {**base, "varies": True}
    pad = 10 if spread <= 7 else 14
    start = date(target, 1, 1)
    return {**base, "varies": False, "lo": start + timedelta(days=med - pad), "hi": start + timedelta(days=med + pad),
            "typical": start + timedelta(days=med)}


def upcoming(today: date) -> dict:
    """Which year's spring and fall to estimate: the next one that hasn't finished."""
    spring = today.year if today.month <= 8 else today.year + 1
    fall = today.year if today.month >= 3 else today.year - 1
    return {"spring": spring, "fall": fall}


def for_pages(pages: list[dict], events: list[dict], today: date) -> dict:
    """path -> {"spring": estimate or None, "fall": estimate or None, "stocked_this": {season: bool}}."""
    first = first_dates(pages, events)
    tgt = upcoming(today)
    out = defaultdict(dict)
    for (path, s), years in first.items():
        out[path][s] = estimate(years, s, tgt[s])
        out[path].setdefault("stocked_this", {})[s] = tgt[s] in years
    return dict(out)


def coming_up(est: dict, today: date, days: int = 14) -> list[tuple[str, dict]]:
    """Waters whose range starts within `days` or has begun, and that aren't stocked yet this season."""
    out = []
    for path, e in est.items():
        for s in ("spring", "fall"):
            x = e.get(s)
            if not x or x["varies"] or e.get("stocked_this", {}).get(s):
                continue
            if x["lo"] <= today + timedelta(days=days) and today <= x["hi"]:
                out.append((path, x))
    return sorted(out, key=lambda t: (t[1]["lo"], t[0]))


def fmt_range(x: dict) -> str:
    """'Apr 22 – May 10' or 'Oct 8 – 28'."""
    a, b = x["lo"], x["hi"]
    if a.month == b.month:
        return f"{a:%b} {a.day} – {b.day}"
    return f"{a:%b} {a.day} – {b:%b} {b.day}"


def basis(x: dict) -> str:
    """'stocked in 7 of the last 8 springs'."""
    return f"stocked in {x['stocked']} of the last {x['of']} {SEASON_TXT[x['season']]}"
