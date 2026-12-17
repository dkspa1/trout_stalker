"""Tie-out checks on the built website: do the numbers on every page foot?

check_run.py checks the data. This checks what readers actually see. It works
out the right answer straight from data/stocking_events.csv, then compares it
with the numbers printed on the pages in site/build/. It deliberately doesn't
reuse the site builder's sums: the Solon bug (Dec 5) lived in the builder, so a
check that reused its math would have agreed with it.

How it finds numbers: templates tag them with data-check="..." (fish, stockings,
waters, row, row-fish, row-n, row-town, log-fish; on water pages answer, season,
season-fish, hist, hist-fish, with each season's name in data-season). A redesign can change anything else, but must keep
these tags on the visible numbers. A missing tag is a FAIL, so a redesign can't
quietly switch a check off.

Checks:
  plan_current    the page plan (site/seo/pages.json) is for the latest report
  hooks_present   every page that shows totals still carries its data-check tags
  state_totals    report page and home page match the data
  report_table    the report's table data (waters.json) adds to the same total
  water_coverage  every stocking in the period lands on exactly one water page
  water_pages     each water page: total, season totals, rows and the answer sentence agree
  county_pages    each county page matches the data; counties add to the state
  town_pages      each town page counts only stockings in that town; no overcount
  species_pages   each species page matches the data; species add to the state
  listing_rows    each table row: its stockings add up, it sorts by what it shows
  tiles_match_pages  each county/town tile's "N waters" equals the page it links to
  town_names      long town names are official or have a full name in site/town_names.csv
  seo_numbers     numbers in each page's search description match the page
  source_tie      our totals vs the state report; any gap must be explained

Usage:
  python ops/checks/check_site.py                  # after python site/build_site.py
  python ops/checks/check_site.py --json
  python ops/checks/check_site.py --build DIR --data DIR   # check a copy (tests)

Exit code: 0 = no FAILs, 1 = at least one FAIL.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scraper"))
sys.path.insert(0, str(ROOT / "site"))
import seasons  # noqa: E402  the season definitions (Daniel's rule), not the builder's sums
from events import load_events  # noqa: E402  history with the state's size corrections folded in
from names import town_name  # noqa: E402  how the report's town names are written on the site

SHOW = 5  # examples listed per failing check

results: list[dict] = []


def check(cid, level, msg, **details):
    results.append({"id": cid, "level": level, "message": msg, **({"details": details} if details else {})})


def num(text: str | None) -> int | None:
    """First number in a piece of text: '10,750 fish' -> 10750."""
    m = re.search(r"\d[\d,]*", text or "")
    return int(m.group().replace(",", "")) if m else None


def fmt(n) -> str:
    return f"{n:,}" if isinstance(n, int) else str(n)


def read_csv(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open(newline=""))) if p.exists() else []


class Page:
    def __init__(self, path: str, file: Path):
        self.path = path
        self.soup = BeautifulSoup(file.read_text(), "lxml")

    def tag(self, name, root=None):
        return (root or self.soup).find(attrs={"data-check": name})

    def tags(self, name, root=None):
        return (root or self.soup).find_all(attrs={"data-check": name})

    def val(self, name, root=None):
        t = self.tag(name, root)
        return num(t.get_text()) if t else None


def foot(cid: str, what: str, rows: list[tuple]):
    """rows: (label, shown, expected). One PASS/FAIL line for the whole group."""
    bad = [(lbl, s, e) for lbl, s, e in rows if s != e]
    if bad:
        check(cid, "FAIL", f"{len(bad)} of {len(rows)} {what} don't match the data",
              examples=[f"{lbl}: page shows {fmt(s)}, data says {fmt(e)}" for lbl, s, e in bad[:SHOW]])
    else:
        check(cid, "PASS", f"all {len(rows)} {what} match the data")
    return not bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default=str(ROOT / "site" / "build"))
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--plan", default=str(ROOT / "site" / "seo" / "pages.json"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    build, data = Path(a.build), Path(a.data)
    if not (build / "index.html").exists():
        print(f"No built site at {build}. Run: python site/build_site.py", file=sys.stderr)
        return 2

    plan = json.loads(Path(a.plan).read_text())
    state = json.loads((data / "state.json").read_text())

    # ---- The right answer, from the raw data
    report_day = state["last_run_date"]
    check("plan_current", "PASS" if plan["updated"] == report_day else "FAIL",
          f"page plan is for the {report_day} report" if plan["updated"] == report_day else
          f"page plan is for {plan['updated']} but the latest report is {report_day} (re-run site/build_seo.py)")
    win = seasons.window(date.fromisoformat(report_day))
    events = [ev for ev in load_events(data)
              if seasons.season_of(date.fromisoformat(ev["date"])) in win]
    for ev in events:
        ev["n"] = int(ev["qty"])
    total_fish, total_n = sum(ev["n"] for ev in events), len(events)
    by_key = defaultdict(list)
    for ev in events:
        by_key[(ev["water"], ev["town"])].append(ev)

    def tot(evs):
        return sum(ev["n"] for ev in evs), len(evs)

    t_county, t_town, t_species = defaultdict(list), defaultdict(list), defaultdict(list)
    for ev in events:
        t_county[ev["county"]].append(ev)
        t_town[town_name(ev["town"])].append(ev)
        t_species[ev["species"]].append(ev)

    # ---- Load pages
    pages = {p["path"]: p for p in plan["pages"]}
    loaded: dict[str, Page] = {}
    missing_files = []
    for path, p in pages.items():
        if p["type"] not in ("home", "state", "water", "county", "town", "species"):
            continue
        f = build / path.strip("/") / "index.html" if path != "/" else build / "index.html"
        if f.exists():
            loaded[path] = Page(path, f)
        else:
            missing_files.append(path)
    if missing_files:
        check("hooks_present", "FAIL", f"{len(missing_files)} planned pages weren't built", examples=missing_files[:SHOW])

    # Required tags per page type (a redesign must keep them)
    need = {"home": ["fish", "waters"], "state": ["fish", "stockings", "waters"],
            "water": ["fish", "answer"], "county": ["fish", "stockings", "waters"],
            "town": ["fish", "stockings", "waters"], "species": ["fish", "stockings", "waters"]}
    no_hook = [f"{path} (no data-check=\"{h}\")" for path, pg in loaded.items()
               for h in need[pages[path]["type"]] if pg.tag(h) is None]
    no_hook += [f"{path} (stockings but no data-check=\"hist\" rows)" for path, pg in loaded.items()
                if pages[path]["type"] == "water" and pg.val("fish") and not pg.tags("hist")]
    no_hook += [f"{path} (no data-check=\"row\" rows)" for path, pg in loaded.items()
                if pages[path]["type"] in ("county", "town", "species") and not pg.tags("row")]
    if no_hook:
        check("hooks_present", "FAIL", f"{len(no_hook)} pages lost the tags these checks read (keep data-check on the numbers)",
              examples=no_hook[:SHOW])
    elif not missing_files:
        check("hooks_present", "PASS", f"all {len(loaded)} pages carry their data-check tags")

    # ---- State and home totals
    rows = []
    for path, kind in (("/", "home"), ("/maine/", "state")):
        pg = loaded.get(path)
        if not pg:
            continue
        rows.append((f"{path} fish", pg.val("fish"), total_fish))
        if kind == "state":
            rows.append((f"{path} stockings", pg.val("stockings"), total_n))
    water_pages = [p for p in plan["pages"] if p["type"] == "water"]
    stocked_pages = [p for p in water_pages if any(by_key.get(tuple(k)) for k in p["entity"]["row_keys"])]
    for path in ("/", "/maine/"):
        if path in loaded:
            rows.append((f"{path} waters", loaded[path].val("waters"), len(stocked_pages)))
    # The report page's built-in table rows (crawlers see these): one per stocked water, adding up to the total.
    if "/maine/" in loaded:
        cells = loaded["/maine/"].tags("ssr-fish")
        rows.append(("/maine/ built-in table rows", len(cells), len(stocked_pages)))
        rows.append(("/maine/ built-in table fish", sum(num(c.get_text()) or 0 for c in cells), total_fish))
    foot("state_totals", "home and report totals", rows)

    # ---- Report table data (waters.json drives the filterable table)
    wj_file = build / "maine" / "waters.json"
    if wj_file.exists():
        wj = json.loads(wj_file.read_text())
        in_win = {i for i, lbl in enumerate(wj["seasons"]) if lbl in {seasons.label(s) for s in win}}
        fish = sum(r[2] for w in wj["waters"] for r in w[7] if r[4] in in_win)  # [species, date, fish, inches, season]
        cnt = sum(1 for w in wj["waters"] for r in w[7] if r[4] in in_win)
        paths = Counter(w[5] for w in wj["waters"])
        dup = [p for p, c in paths.items() if c > 1]
        gone = [p["path"] for p in stocked_pages if p["path"] not in paths]
        problems = []
        if fish != total_fish or cnt != total_n:
            problems.append(f"table adds to {fish:,} fish / {cnt:,} stockings; data says {total_fish:,} / {total_n:,}")
        problems += [f"listed twice: {p}" for p in dup[:SHOW]] + [f"missing from table: {p}" for p in gone[:SHOW]]
        check("report_table", "FAIL" if problems else "PASS",
              "report table doesn't foot" if problems else f"report table: {cnt:,} stockings, {fish:,} fish, one row per water",
              **({"examples": problems} if problems else {}))
    else:
        check("report_table", "FAIL", "maine/waters.json wasn't built")

    # ---- Every stocking lands on exactly one water page
    owner = defaultdict(list)
    for p in water_pages:
        for k in p["entity"]["row_keys"]:
            owner[tuple(k)].append(p["path"])
    dropped = [k for k in by_key if not owner.get(k)]
    doubled = [(k, owner[k]) for k in by_key if len(owner.get(k, [])) > 1]
    shown_sum = sum(loaded[p["path"]].val("fish") or 0 for p in water_pages if p["path"] in loaded)
    problems = ([f"no page for {w}, {t} ({tot(by_key[(w, t)])[0]:,} fish)" for w, t in dropped[:SHOW]]
                + [f"{w}, {t} counted on {len(ps)} pages: {', '.join(ps)}" for (w, t), ps in doubled[:SHOW]])
    if shown_sum != total_fish:
        problems.append(f"water pages add to {shown_sum:,} fish; data says {total_fish:,}")
    check("water_coverage", "FAIL" if problems else "PASS",
          "stockings dropped or double-counted across water pages" if problems
          else f"every stocking is on exactly one of {len(stocked_pages)} water pages; they add to {total_fish:,} fish",
          **({"examples": problems} if problems else {}))

    # ---- Each water page agrees with itself and the data
    win_labels = {seasons.label(s) for s in win}
    rows = []
    for p in water_pages:
        pg = loaded.get(p["path"])
        if not pg:
            continue
        fish, n = tot([ev for k in p["entity"]["row_keys"] for ev in by_key.get(tuple(k), [])])
        name = p["entity"]["name"]
        rows.append((f"{name} total", pg.val("fish") or 0, fish))
        groups = [g for g in pg.tags("season") if g.get("data-season") in win_labels]
        subtotals = {}
        for g in groups:
            hist = pg.tags("hist", g)
            shown = pg.val("season-fish", g)
            summed = sum(pg.val("hist-fish", h) or 0 for h in hist)
            if hist or shown:
                rows.append((f"{name} {g['data-season']} heading vs its rows", shown, summed))
            subtotals[g["data-season"]] = summed
        if fish:
            hist = [h for h in pg.tags("hist") if h.get("data-season") in win_labels]
            rows.append((f"{name} rows in the last two seasons", sum(pg.val("hist-fish", h) or 0 for h in hist), fish))
            rows.append((f"{name} stockings in the last two seasons", len(hist), n))
        ans = pg.tag("answer")
        for m in re.finditer(r"([\d,]+) fish", ans.get_text() if ans else ""):
            v = num(m.group(1))
            rows.append((f"{name} answer '{m.group(0)}'", v, v if v in subtotals.values() else "a season total"))
    foot("water_pages", "water-page numbers (total, season totals, rows, answer sentence)", rows)

    # ---- Listing pages: county, town, species
    def listing(kind: str, key, truth: dict, label):
        rows, sum_tiles, covered = [], 0, set()
        for p in plan["pages"]:
            if p["type"] != kind or p["path"] not in loaded:
                continue
            pg, k = loaded[p["path"]], key(p["entity"])
            covered.add(k)
            fish, n = tot(truth.get(k, []))
            shown = pg.val("fish")
            sum_tiles += shown or 0
            rows.append((f"{label(p['entity'])} fish", shown, fish))
            rows.append((f"{label(p['entity'])} stockings", pg.val("stockings"), n))
            trs = pg.tags("row")
            rows.append((f"{label(p['entity'])} rows add to", sum(pg.val("row-fish", r) or 0 for r in trs), fish))
            rows.append((f"{label(p['entity'])} waters", pg.val("waters"), sum(1 for r in trs if pg.val("row-n", r))))
        ok = foot(f"{kind}_pages", f"{kind}-page numbers", rows)
        rest = sum(tot(v)[0] for k, v in truth.items() if k not in covered)
        add = sum_tiles + rest
        level = "PASS" if add == total_fish else "FAIL"
        check(f"{kind}_pages", level,
              f"{kind} pages {sum_tiles:,}" + (f" + {kind}s without a page {rest:,}" if rest else "")
              + f" = {add:,} fish; state total {total_fish:,}" + ("" if level == "PASS" else
              (" (overcount: something is counted on more than one page)" if add > total_fish else " (undercount: something fell off)")))
        return ok

    listing("county", lambda e: e["county"], t_county, lambda e: f"{e['county']} County")
    listing("town", lambda e: e["town"], t_town, lambda e: e["town"])
    listing("species", lambda e: e["species"], t_species, lambda e: e["label"])

    # ---- Row-level: stockings add up, the town shown is the page's town, sorting matches what's shown
    probs, nrows = [], 0
    for p in plan["pages"]:
        if p["type"] not in ("county", "town", "species") or p["path"] not in loaded:
            continue
        pg = loaded[p["path"]]
        for tr in pg.tags("row"):
            nrows += 1
            name = tr.find("a").get_text(strip=True) if tr.find("a") else "?"
            fish, n, town = pg.val("row-fish", tr), pg.val("row-n", tr), pg.tag("row-town", tr)
            town = town.get_text(strip=True) if town else ""
            where = f"{p['path']} {name}"
            if p["type"] == "town" and town != p["entity"]["town"]:
                probs.append(f"{where}: town column says {town}, page is {p['entity']['town']}")
            detail = tr.find_next_sibling("tr")
            if n and detail is not None:
                logs = pg.tags("log-fish", detail)
                if len(logs) != n or sum(num(x.get_text()) or 0 for x in logs) != fish:
                    probs.append(f"{where}: row says {n} stockings / {fish:,} fish; its list has {len(logs)} / "
                                 f"{sum(num(x.get_text()) or 0 for x in logs):,}")
            try:
                sk = json.loads(tr.get("data-sort", "[]"))
            except ValueError:
                sk = []
            if len(sk) >= 5 and (sk[1] != town.lower() or sk[3] != fish or sk[4] != n):
                probs.append(f"{where}: sorts as town '{sk[1]}', {sk[3]} fish, {sk[4]} stockings; shows '{town}', {fish}, {n}")
    check("listing_rows", "FAIL" if probs else "PASS",
          f"{len(probs)} table rows disagree with themselves" if probs else f"all {nrows:,} listing rows foot and sort by what they show",
          **({"examples": probs[:SHOW]} if probs else {}))

    # ---- Link tiles ("Somerset · 93 waters") say the same count as the page they link to
    tiles = []
    for pg in loaded.values():
        for t in pg.tags("tile-waters"):
            link = t.find_parent("a")
            href = link.get("href", "") if link else ""
            target = loaded.get(href)
            tiles.append((f"{pg.path} tile -> {href}", num(t.get_text()), target.val("waters") if target else None))
    # The report table's county filter must list the same waters as that county's tile.
    if wj_file.exists() and "/maine/" in loaded:
        shown = {}
        for w in wj["waters"]:
            if any(r[4] in in_win for r in w[7]):
                for c in (w[8] if len(w) > 8 else [w[2]]):
                    shown[c] = shown.get(c, 0) + 1
        for t in loaded["/maine/"].tags("tile-waters"):
            link = t.find_parent("a")
            name = link.find(class_="nm").get_text(strip=True) if link and link.find(class_="nm") else "?"
            tiles.append((f"/maine/ county filter '{name}' vs its tile", shown.get(name, 0), num(t.get_text())))
    if tiles:
        foot("tiles_match_pages", "county and town tiles (and the county filter)", tiles)
    else:
        check("tiles_match_pages", "FAIL", 'no county or town tiles found (data-check="tile-waters" missing?)')

    # ---- Town names cut off by the state's PDF ("SANDWICH ACADEMY G") need a full name in site/town_names.csv
    towns_geo = ROOT / "data" / "reference" / "towns.geojson"
    if towns_geo.exists():
        import names as _names
        official = {f["properties"]["TOWN"].upper() for f in json.loads(towns_geo.read_text())["features"] if f["properties"].get("TOWN")}
        long_raw = {ev["town"].strip().upper() for ev in events if len(ev["town"].strip()) >= 17}
        cut = sorted(t for t in long_raw if t not in official and t not in _names.FULL_TOWN)
        check("town_names", "WARN" if cut else "PASS",
              f"{len(cut)} long town names aren't on the Maine towns map and may be cut off; add the full name to site/town_names.csv"
              if cut else "no cut-off town names (long names are official or have a full name in site/town_names.csv)",
              **({"examples": cut[:SHOW]} if cut else {}))

    # ---- Search descriptions (what Google shows) say the same numbers as the page
    rows = []
    for path, pg in loaded.items():
        meta = pg.soup.find("meta", attrs={"name": "description"})
        d = meta.get("content", "") if meta else ""
        for word, hook in (("fish", "fish"), ("waters", "waters")):
            m = re.search(rf"(\d[\d,]*) {word}\b", d)
            if m and pg.tag(hook) is not None:
                rows.append((f"{path} description '{m.group(0)}'", num(m.group(1)), pg.val(hook)))
    foot("seo_numbers", "numbers in search descriptions", rows)

    # ---- Fishing rules are IFW's exact words (CLAUDE.md hard rule: quote, never reword)
    laws_csv = data / "reference" / "special_laws.csv"
    if laws_csv.exists():
        import html as _html
        laws = {f'{r["water"]}, {r["towns"]}': r["regulation"] for r in read_csv(laws_csv)}
        codes_csv = data / "reference" / "special_law_codes.csv"
        defs = {r["code"]: r["definition"] for r in read_csv(codes_csv)} if codes_csv.exists() else {}
        shown, bad = 0, []
        for f in sorted((build).glob("*/*/index.html")):
            t = f.read_text()
            if 'class="rules-box"' not in t:
                continue
            box = t[t.index('class="rules-box"'):]
            box = box[:box.index("</div>")]
            m = re.search(r"IFW lists it as (.*?)\.</p>", box)
            if not m:
                continue
            nm = _html.unescape(m.group(1))
            reg = laws.get(nm) or laws.get(nm + ".")  # names ending "etc." are shown without a doubled period
            key = re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", box)
            lis = re.findall(r"<li>(.*?)</li>", box)
            key += [(None, d) for d in re.findall(r'<span class="rules-def">[^<]*?: (.*?)</span>', box)]
            parts = [_html.unescape(re.sub(r'<span class="rules-def">.*?</span>', "", x)) for x in lis]
            parts += [_html.unescape(x.replace("<br>", " ")) for x in re.findall(r'<details class="rules-full">.*?<p>(.*?)</p>', box, re.S)]
            shown += 1
            if any((_html.unescape(d) not in defs.values()) if c is None else (defs.get(_html.unescape(c)) != _html.unescape(d))
                   for c, d in key):
                bad.append(f.parent.name)
            elif reg is None or any(x not in reg for x in parts) or not parts:
                bad.append(f.parent.name)
        check("rules_verbatim", "FAIL" if bad else "PASS",
              f"{len(bad)} water pages show fishing rules that aren't IFW's exact words (e.g. {', '.join(bad[:3])})" if bad
              else f"all {shown} fishing-rule boxes quote IFW's special laws word for word")

    # ---- Tie to the state's report
    current = read_csv(data / "stockings_current.csv")
    if current:
        cur_fish = sum(int(r["qty"]) for r in current)
        outside = [r for r in current if seasons.season_of(date.fromisoformat(r["date"])) not in win]
        out_fish = sum(int(r["qty"]) for r in outside)
        cur_in = [r for r in current if r not in outside]
        # The state's report covers one calendar year; our window can also hold last year's fall
        # (Jan-Jun), which the state has since dropped. Compare like with like: only the year(s) it covers.
        rep_years = {r["date"][:4] for r in current}
        same = [ev for ev in events if ev["date"][:4] in rep_years]
        gap_n, gap_f = len(cur_in) - len(same), sum(int(r["qty"]) for r in cur_in) - sum(ev["n"] for ev in same)
        if gap_n == 0 and gap_f == 0:
            note = re.search(r'data-check="outside-n">([\d,]+)<.*?data-check="outside-fish">([\d,]+)<',
                             (build / "maine" / "index.html").read_text(), re.S) if outside and (build / "maine" / "index.html").exists() else None
            if outside and note and (int(note.group(1).replace(",", "")), int(note.group(2).replace(",", ""))) == (len(outside), out_fish):
                check("source_tie", "PASS",
                      f"site matches the state report: {total_n:,} stockings, {total_fish:,} fish; the {len(outside)} older ones "
                      f"({out_fish:,} fish) are explained under the Maine table")
            elif outside:
                check("source_tie", "WARN",
                      f"state report: {len(current):,} stockings, {cur_fish:,} fish; site shows {total_n:,} / {total_fish:,}. "
                      f"The {len(outside)} not shown ({out_fish:,} fish) are older than the last two seasons, which is correct, "
                      "but no page tells a reader comparing with the state's PDF why (audit #16)")
            else:
                check("source_tie", "PASS", f"site matches the state report: {len(same):,} stockings, {sum(ev['n'] for ev in same):,} fish"
                      + (f" (totals also hold {total_n - len(same):,} from last year's fall, which the state's new report drops)" if total_n > len(same) else ""))
        else:
            check("source_tie", "FAIL",
                  f"site and state report differ by {gap_n:+,} stockings / {gap_f:+,} fish within the last two seasons, unexplained")
    else:
        check("source_tie", "WARN", "no stockings_current.csv to compare with")

    counts = Counter(r["level"] for r in results)
    if a.json:
        print(json.dumps({"pass": counts["PASS"], "warn": counts["WARN"], "fail": counts["FAIL"], "checks": results}, indent=2))
    else:
        icon = {"PASS": "ok  ", "WARN": "WARN", "FAIL": "FAIL"}
        for r in results:
            print(f"[{icon[r['level']]}] {r['id']}: {r['message']}")
            for v in r.get("details", {}).values():
                for item in (v if isinstance(v, list) else [v]):
                    print(f"         {item}")
        print(f"\n{counts['PASS']} passed, {counts['WARN']} warnings, {counts['FAIL']} failed")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
