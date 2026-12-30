"""Build the whole website into site/build/ (plain HTML files, no server needed).

Inputs:  site/seo/pages.json (page plan from build_seo.py), data/stocking_events.csv,
         data/reference/towns.geojson + towns_census.csv + lakes_dep.csv (map shapes),
         site/config.json, site/copy.yml (all hand-written wording), site/templates/, site/assets/
Output:  site/build/  -> published by .github/workflows/pages.yml once launched.

Run: python site/build_site.py
"""

from __future__ import annotations

import csv
import hashlib
import os
import json
import re
import shutil
import sys
from urllib.parse import quote
from collections import Counter, defaultdict
from datetime import date, timedelta
from math import cos, radians
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import escape

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "scraper"))
sys.path.insert(0, str(SITE))

import boat_launches  # noqa: E402
import seasons  # noqa: E402
import states  # noqa: E402
from states import S  # noqa: E402
from events import load_events  # noqa: E402
import estimates as EST  # noqa: E402  (next-stocking estimates, scraper/estimates.py)
import rules_match  # noqa: E402  (IFW special fishing laws matched to water pages)
import tips as TIPS  # noqa: E402  (fishing tips for "Before you go": site/tips.py + site/tips.yml)
from names import SPECIES, town_name  # noqa: E402

CFG = states.config()
ST = CFG["state"]
COPY = yaml.safe_load((SITE / "copy.yml").read_text())
SINCE = SINCE_SHORT = ""  # set in main() from the season window


def fill_period(node, win):
    """Fill {since}, {since_short} and {seasons} in copy.yml from the season window, so the dates roll on their own."""
    if isinstance(node, dict):
        return {k: fill_period(v, win) for k, v in node.items()}
    if isinstance(node, list):
        return [fill_period(v, win) for v in node]
    if isinstance(node, str):
        return (node.replace("{since_short}", seasons.since(win, short=True))
                .replace("{since}", seasons.since(win)).replace("{seasons}", seasons.named(win)))
    return node
OUT = SITE / "build"

# Species colors are reserved: nothing else on the site uses these hues.
SPECIES_ORDER = ["BROOK TROUT", "BROWN TROUT", "RAINBOW TROUT", "LAKE TROUT", "L.L. SALMON", "SPLAKE", "TIGER TROUT"]
SPECIES_COLOR = {"BROOK TROUT": "#2F7D5B", "BROWN TROUT": "#8A5A2B", "RAINBOW TROUT": "#C2410C", "LAKE TROUT": "#4B5D6E",
                 "L.L. SALMON": "#3B6EA8", "SPLAKE": "#7A5BA6", "TIGER TROUT": "#9C7A1E"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
COUNTY_FIPS = S.cfg["county_fips"]  # Census county code -> name


def d_short(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}"


def d_long(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def size_num(x: str) -> float | int:
    f = float(x)
    return int(f) if f.is_integer() else f


def short_num(n: int) -> str:
    if n >= 10000:
        return f"{n / 1000:.0f}k"
    if n >= 1000:
        return f"{n / 1000:.1f}k".replace(".0k", "k")
    return str(n) if n else ""


def towns_of(evs) -> list[str]:
    """Towns these stockings were made in, most fish first. Rivers cross towns, so
    readers need every town, not just the biggest one."""
    fish = Counter()
    for ev in evs:
        fish[town_name(ev["town"])] += ev["n"]
    return [t for t, _ in fish.most_common()]


def towns_txt(towns: list[str], cap: int = 3) -> str:
    """'Auburn, Minot, Mechanic Falls' or 'Anson, Embden, Solon +3 more'."""
    return ", ".join(towns) if len(towns) <= cap else ", ".join(towns[:cap]) + f" +{len(towns) - cap} more"


def sp_name(code: str) -> str:
    return SPECIES.get(code, (code.title(), ""))[0]


def size_range(sizes) -> str:
    lo, hi = min(sizes), max(sizes)
    return f"{lo}" if lo == hi else f"{lo}–{hi}"


def external_new_tab(html: str, base_url: str) -> str:
    """Open links to other sites (and the Buttondown sign-up) in a new tab."""
    import re

    def fix(m):
        tag, url = m.group(0), m.group(1)
        if url.startswith(base_url) or "target=" in tag:
            return tag
        tag = re.sub(r'\srel="[^"]*"', "", tag)
        return tag[:-1] + ' target="_blank" rel="noopener">'
    html = re.sub(r'<a\s[^>]*href="(https?://[^"]+)"[^>]*>', fix, html)
    return html.replace('method="post" data-picks>', 'method="post" target="_blank" data-picks>')


def since_label(win) -> str:
    """Plain start of the two-season window: 'January 2026' or 'July 2026'."""
    return seasons.since(win)


WATER_TYPES = [  # (word in the name, singular, plural)
    (r"ponds?|pd", "Pond", "Ponds"), (r"lakes?", "Lake", "Lakes"), (r"bogs?", "Bog", "Bogs"),
    (r"quarry", "Quarry", "Quarries"), (r"deadwater", "Deadwater", "Deadwaters"), (r"basin", "Basin", "Basins"),
    (r"flowage", "Flowage", "Flowages"), (r"reservoir", "Reservoir", "Reservoirs"),
    (r"rivers?", "River", "Rivers"), (r"brooks?", "Brook", "Brooks"), (r"streams?", "Stream", "Streams"),
    (r"outlet", "Outlet stream", "Outlet streams"), (r"canal", "Canal", "Canals"),
]


def water_type(name: str) -> str:
    """What the water is, from its name: 'Pond', 'Lake', 'Brook', 'Ponds' ('Indian & Dam Ponds').
    The last type word wins ('Grand Lake Stream Canal' is a canal); a bracketed other name is
    ignored ('Salmon Lake (Ellis Pond)' is a lake). '' when the name doesn't say."""
    base = re.sub(r"\(.*?\)", "", name)
    words = re.findall(r"[a-z]+", base.lower())
    plural = " & " in base or bool(re.search(r"\b(ponds|lakes|bogs|rivers|brooks|streams)\b", base.lower()))
    found = [(i, one, many) for pat, one, many in WATER_TYPES for i, wd in enumerate(words) if re.fullmatch(pat, wd)]
    if not found:
        return ""
    _, one, many = max(found)
    return many if plural else one


def lake_answer(w: dict, win) -> str:
    """The answer under 'Last stocked', with every period named (style sheet rule 2).

    Also the unique text search engines and AI answers quote for this water, so it
    names the water. Season totals here must match the season headings below
    (check_site.py checks every 'N fish' in it).
    """
    prev, cur = win
    name = w["name"]

    def mix(evs):
        by = Counter()
        for ev in evs:
            by[ev["species"]] += ev["n"]
        if len(by) == 1:
            return "all " + sp_name(next(iter(by))).lower()
        parts = [f"{n:,} {sp_name(c).lower()}" for c, n in by.most_common()]
        return ", ".join(parts[:-1]) + " and " + parts[-1]

    def times(n):
        return {1: "once", 2: "twice"}.get(n, f"{n} times")

    cur_evs = [ev for ev in w["win"] if ev["season"] == cur]
    prev_evs = [ev for ev in w["win"] if ev["season"] == prev]
    if not cur_evs and not prev_evs:
        return f"{name} hasn't been stocked in {seasons.label(prev)} or this season, {seasons.label(cur)}."
    out = []
    if cur_evs:
        fish = sum(ev["n"] for ev in cur_evs)
        out.append(f"This season, {seasons.label(cur)}, the state has stocked {name} {times(len(cur_evs))} "
                   f"with {fish:,} fish{', ' if len({ev['species'] for ev in cur_evs}) == 1 else ': '}{mix(cur_evs)}.")
    else:
        out.append(f"{name} hasn't been stocked yet this season, {seasons.label(cur)}.")
    if prev_evs:
        fish = sum(ev["n"] for ev in prev_evs)
        out.append(f"In {seasons.label(prev)} it was stocked {times(len(prev_evs))} with {fish:,} fish{', ' if len({ev['species'] for ev in prev_evs}) == 1 else ': '}{mix(prev_evs)}.")
    else:
        out.append(f"It wasn't stocked in {seasons.label(prev)}.")
    return " ".join(out)


def season_groups(w: dict, win) -> list[dict]:
    """Every stocking grouped by season, newest first. The two window seasons always
    appear, even when empty ("not stocked" says what's missing, style sheet rule 5)."""
    groups = defaultdict(list)
    for ev in w["events"]:
        groups[ev["season"]].append(ev)
    keys = sorted(set(groups) | set(win), key=lambda s: (s[1], 0 if s[0] == "spring" else 1), reverse=True)  # newest first
    out = []
    for s in keys:
        evs = groups.get(s, [])
        out.append({"label": seasons.label(s), "current": s == win[1], "in_window": s in win,
                    "n": len(evs), "fish_txt": f"{sum(ev['n'] for ev in evs):,}",
                    "rows": [{"date": d_long(ev["date"]), "sp": ev["species"], "size": ev["sz"], "latest": ev["date"] == w["events"][0]["date"], "twice": ev["twice"],
                              "qty": f"{ev['n']:,}", "town": ev["town"].title()} for ev in evs]})
    return out


def lake_summary(w: dict, e: dict) -> str:
    """One plain-English paragraph per water: unique text that search engines and AI answers can quote."""
    evs, win_evs = w["events"], w["win"]
    last = evs[0]
    parts = []
    if win_evs:
        by = Counter()
        for ev in win_evs:
            by[ev["species"]] += ev["n"]
        mix = ", ".join(f"{n:,} {sp_name(c).lower()}" for c, n in by.most_common())
        times = len(win_evs)
        times_txt = {1: "once", 2: "twice"}.get(times, f"{times} times")
        parts.append(f"{w['name']} was stocked {times_txt} since {SINCE} with {w['win_fish']:,} fish: {mix}.")
    parts.append(f"The most recent stocking was {d_long(last['date'])}: {last['n']:,} {sp_name(last['species']).lower()} about {last['sz']} inches long.")
    if e.get("acres") and e.get("max_depth_ft"):
        parts.append(f"It covers about {float(e['acres']):,.0f} acres and is up to {float(e['max_depth_ft']):.0f} feet deep.")
    return " ".join(parts)


# --------------------------------------------------------------------------- map shapes

def map_shapes(lakes_xy):
    """Maine outline + county borders projected to a 1000-unit-tall SVG, and a projector for pins."""
    from shapely.geometry import Point, shape
    from shapely.ops import polylabel, unary_union
    from shapely.strtree import STRtree

    gj = json.loads((S.ref / "towns.geojson").read_text())
    polys = [shape(f["geometry"]).buffer(0) for f in gj["features"]]
    whole = unary_union(polys)
    minx, miny, maxx, maxy = whole.bounds
    kx = cos(radians((miny + maxy) / 2))
    k = 1000 / (maxy - miny)
    width = round((maxx - minx) * kx * k, 1)

    def proj(lon, lat):
        return ((lon - minx) * kx * k, (maxy - lat) * k)

    # Which county is each town polygon in? Census points first, then lake points, then neighbors.
    tree = STRtree(polys)
    county = [None] * len(polys)
    votes = [Counter() for _ in polys]
    for r in csv.DictReader((S.ref / "towns_census.csv").open()):
        c = COUNTY_FIPS.get(r["GEOID"][2:5])
        p = Point(float(r["INTPTLONG"]), float(r["INTPTLAT"]))
        for i in tree.query(p, predicate="intersects"):
            votes[i][c] += 3
    for lon, lat, c in lakes_xy:
        p = Point(lon, lat)
        for i in tree.query(p, predicate="intersects"):
            votes[i][c] += 1
    for i, v in enumerate(votes):
        if v:
            county[i] = v.most_common(1)[0][0]
    for _ in range(6):
        for i, p in enumerate(polys):
            if county[i]:
                continue
            near = Counter(county[j] for j in tree.query(p.buffer(0.002), predicate="intersects") if county[j])
            if near:
                county[i] = near.most_common(1)[0][0]
    by = defaultdict(list)
    for i, p in enumerate(polys):
        if county[i]:
            by[county[i]].append(p)

    def path(geom, min_area):
        from shapely import affinity
        g = affinity.affine_transform(geom, [kx * k, 0, 0, -k, -minx * kx * k, maxy * k]).simplify(0.9)
        parts = getattr(g, "geoms", [g])
        out = []
        for poly in parts:
            if poly.area < min_area:
                continue
            ring = list(poly.exterior.coords)
            out.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in ring) + "Z")
        return " ".join(out)

    def rings(geom, min_area):  # lon/lat rings for the zoomable map (simplified ~200 m)
        g = geom.simplify(0.002)
        return [[[round(x, 4), round(y, 4)] for x, y in poly.exterior.coords]
                for poly in getattr(g, "geoms", [g]) if poly.area >= min_area]

    counties, labels, geo = [], [], {"maine": rings(whole, 0.0004), "counties": {}}
    # County lines for the zoomable map, from the official Census boundaries (scraper/counties_ref.py):
    # each shared border once, clipped to land (no lines out in the ocean), simplified ~100 m.
    # The town shapes above leave out big lakes and have small gaps, so lines built from them come out broken.
    from shapely.geometry import LineString, Polygon
    from shapely.ops import linemerge
    cg = {c: unary_union(by[c]) for c in by}
    land = unary_union([Polygon(q.exterior) for q in getattr(whole, "geoms", [whole])])
    ref = S.ref / "counties.geojson"
    if ref.exists():
        official = {f["properties"]["name"]: shape(f["geometry"]).buffer(0) for f in json.loads(ref.read_text())["features"]}
        names = sorted(official)
        shared = []
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if official[a].intersects(official[b]):
                    shared.append(official[a].boundary.intersection(official[b].boundary))
        inner = linemerge(unary_union([g for g in shared if not g.is_empty])).intersection(land)
        for c in official:
            geo["counties"][c] = rings(official[c].intersection(land), 0.0004)
    else:
        inner = None
    parts = []
    for seg in getattr(inner, "geoms", [inner]) if inner is not None else []:
        if isinstance(seg, LineString) and seg.length > 0.005:
            parts.append([[round(x, 4), round(y, 4)] for x, y in seg.simplify(0.001).coords])
    geo["inner"] = parts
    for c in sorted(by):
        g = cg[c]
        counties.append({"name": c, "d": path(g, 6)})
        geo["counties"].setdefault(c, rings(g, 0.0004))
        big = max(getattr(g, "geoms", [g]), key=lambda x: x.area)
        pt = polylabel(big, tolerance=0.002)
        x, y = proj(pt.x, pt.y)
        labels.append([c, round(x / width * 100, 1), round(y / 10, 1), round(pt.x, 4), round(pt.y, 4)])
    return {"w": width, "outline": path(whole, 4), "counties": counties, "geo": geo}, labels, proj


# --------------------------------------------------------------------------- data

def state_counties(s) -> dict:
    """One live state's counties and data version, for the Manage my alerts page (it covers every state)."""
    plan = json.loads(s.plan.read_text())
    return {"slug": s.slug, "name": s.name, "prefix": s.prefix, "data_v": plan["updated"].replace("-", ""),
            "counties": sorted(p["entity"]["county"] for p in plan["pages"] if p["type"] == "county")}


def shared_pages(write) -> None:
    """Site-wide pages and files, built with the primary state: legal, sign-up, manage, 404, assets, crawler files."""
    # ---- Privacy policy and terms of use (text lives in site/legal.py)
    import legal
    support_item = (f'<li><a href="https://more.ko-fi.com/privacy">Ko-fi</a> handles optional tips if you choose to leave one; we never see your card details.</li>'
                    if CFG.get("support_url") else "")
    if CFG.get("feedback_url") or CFG.get("waitlist_url"):
        support_item += '<li><a href="https://tally.so/help/privacy-policy">Tally</a> collects anything you send through our feedback or waitlist forms, including your email if you give it.</li>'

    contact = CFG.get("contact_email", "")
    reach = (f'email <a href="mailto:{contact}">{contact}</a> or reply to any email from Stocking Reports' if contact
             else "reply to any email from Stocking Reports")
    for path, h1, desc, html in [
        ("/privacy/", "Privacy policy", "How Stocking Reports handles your email address and data. We collect only what we need to send alerts and never sell it.",
         legal.PRIVACY.replace("{support_item}", support_item).replace("{manage_item}", legal.MANAGE_ON if CFG.get("manage_api") else legal.MANAGE_OFF).replace("{manage_service}", legal.MANAGE_SERVICE if CFG.get("manage_api") else "")
         .replace("{map_service}", legal.MAP_SERVICE if CFG.get("map_tiles") else "").replace("{map_item}", legal.MAP_ITEM if CFG.get("map_tiles") else "")
         .replace("{near_me}", legal.NEAR_ME if CFG.get("map_tiles") else "")
         .replace("{analytics_service}", legal.ANALYTICS_SERVICE if CFG.get("cf_analytics_token") else "")
         .replace("{no_ask}", "name, phone number or payment details" if CFG.get("map_tiles") else "name, location, phone number or payment details").replace("{reach}", reach)),
        ("/terms/", "Terms of use", "Terms for using Stocking Reports, an independent site that republishes Maine IFW stocking data. Always check official sources.",
         legal.TERMS.replace("{source_report}", ST["source_report"]).replace("{rules_page}", ST["rules_page"]).replace("{reach}", reach)),
    ]:
        write(path, "legal.html", page={"title": f"{h1} · {CFG['brand']}", "description": desc, "path": path, "h1": h1, "jsonld": None},
              nav="", body=html, legal_updated=legal.LEGAL_UPDATED)

    # ---- Pages Buttondown sends people to after signing up and after confirming
    sp = ST["slug"]
    for path, h1, body in [
        ("/check-email/", "Almost done: check your email",
         '<p class="lede">We just sent you an email from <strong>Stocking Reports</strong>. Open it and click <strong>Confirm</strong> to start your alerts.</p>'
         '<ul style="font-size:18px;line-height:1.7;margin-top:20px"><li>It can take a minute or two to arrive.</li>'
         '<li>Not there? Check your spam or promotions folder.</li>'
         f'<li>Still nothing? Email <a href="mailto:{CFG.get("contact_email", "")}">{CFG.get("contact_email", "")}</a> and we\'ll sort it out.</li></ul>'
         f'<p style="margin-top:24px"><a class="btn btn-secondary" href="/{sp}/">Back to the {ST["name"]} report</a></p>'),
        ("/confirmed/", "You're all set",
         '<p class="lede">Your alerts are on. When the state reports a stocking on a water you picked, we\'ll email you, usually within a day of the report.</p>'
         '<p style="font-size:18px;margin-top:20px">Want more waters? Tick <strong>Alert me</strong> next to any water and sign up again with the same email. Your new picks are added to the ones you have.</p>'
         f'<p style="margin-top:24px;display:flex;flex-wrap:wrap;gap:10px"><a class="btn btn-primary" href="/{sp}/#table">Add more waters</a><a class="btn btn-secondary" href="/{sp}/map/">See the map</a></p>'),
    ]:
        write(path, "simple.html", page={"title": f"{h1} · {CFG['brand']}", "description": "", "path": path, "h1": h1, "jsonld": None},
              nav="", noindex=True, body=body)

    # ---- Manage my alerts (only once the Worker in worker/ is live and manage_api is set)
    if CFG.get("manage_api"):
        write("/manage/", "manage.html", no_analytics=True, page={"title": f"Manage my alerts · {CFG['brand']}", "description": "", "path": "/manage/",
                                               "h1": "Manage my alerts", "jsonld": None}, nav="", noindex=True,
              state_counties=[state_counties(s) for s in states.live_states()])

    # ---- 404, assets, crawler files, data download, custom domain
    write("/404.html", "404.html", page={"title": f"Page not found · {CFG['brand']}", "description": "", "path": "/404.html", "jsonld": None},
          nav="", noindex=True)
    shutil.copytree(SITE / "assets", OUT / "assets", dirs_exist_ok=True)
    for f in (SITE / "public").rglob("*"):
        if f.is_file():
            dest = OUT / f.relative_to(SITE / "public")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
    (OUT / "CNAME").write_text(CFG["base_url"].split("//", 1)[1].strip("/") + "\n")


def main() -> int:
    plan = json.loads(S.plan.read_text())
    pages = plan["pages"]
    updated = plan["updated"]
    upd = date.fromisoformat(updated)
    events = load_events(S.data)  # size corrections folded in (scraper/events.py)
    win = seasons.window(upd)
    COPY.update(fill_period(COPY, win))
    global SINCE, SINCE_SHORT
    SINCE, SINCE_SHORT = seasons.since(win), seasons.since(win, short=True)
    win_label = f"Since {SINCE}: {seasons.named(win)}"

    ev_by_row = defaultdict(list)
    for ev in events:
        ev["season"] = seasons.season_of(date.fromisoformat(ev["date"]))
        ev["n"] = int(ev["qty"])
        ev["sz"] = size_num(ev["size_in"])
        ev_by_row[(ev["water"], ev["town"])].append(ev)

    season_list = sorted({ev["season"] for ev in events} | set(win), key=lambda s: (s[1], s[0] == "fall"))
    s_idx = {s: i for i, s in enumerate(season_list)}
    sp_codes = [c for c in SPECIES_ORDER if any(ev["species"] == c for ev in events)]
    sp_codes += sorted({ev["species"] for ev in events} - set(sp_codes))
    sp_idx = {c: i for i, c in enumerate(sp_codes)}

    by_path = {p["path"]: p for p in pages}
    waters = []
    for p in pages:
        if p["type"] != "water":
            continue
        e = p["entity"]
        evs = [ev for wk, tk in e["row_keys"] for ev in ev_by_row[(wk, tk)]]
        evs.sort(key=lambda x: (x["date"], x["n"]), reverse=True)
        # The state's report sometimes lists the exact same stocking twice. We count both, as the
        # state does, and mark them (ops/known_issues.md).
        same = Counter((ev["date"], ev["species"], ev["sz"], ev["n"], ev["town"]) for ev in evs)
        for ev in evs:
            ev["twice"] = same[(ev["date"], ev["species"], ev["sz"], ev["n"], ev["town"])] > 1
        win_evs = [ev for ev in evs if ev["season"] in win]
        towns = towns_of(win_evs or evs)
        waters.append({"page": p, "e": e, "path": p["path"], "name": e["name"], "county": e["county"],
                       "town": towns_txt(towns), "towns": towns, "multi_town": len(towns_of(evs)) > 1,
                       "kind": "river" if e["kind"] == "river/stream" else "lake",
                       "events": evs, "win": win_evs, "win_fish": sum(ev["n"] for ev in win_evs),
                       "last": evs[0]["date"] if evs else "0000"})
    w_by_path = {w["path"]: w for w in waters}
    # Next-stocking estimates (scraper/estimates.py), as of the data's date.
    # ESTIMATES_TODAY=YYYY-MM-DD previews another date (testing only; the live build uses the data's date).
    est_today = date.fromisoformat(os.environ["ESTIMATES_TODAY"]) if os.environ.get("ESTIMATES_TODAY") else upd
    est = EST.for_pages(pages, events, est_today)
    # IFW's special fishing laws, quoted word for word (scraper/rules_match.py). Only confident matches show.
    rules_found, rules_near = rules_match.match(pages)
    rules_near = {x["path"]: x for x in rules_near}  # same-name IFW listings we couldn't confirm

    def rules_box(path):
        r = rules_found.get(path)
        if not r:
            near = rules_near.get(path)
            # a same-name listing exists: say so, and don't quote IFW's "not listed -> general laws" note
            cands = [c.replace("|", ", ") for c in near["candidates"].split(" || ")][:3] if near else []
            return {"matched": False, "near": cands}
        parts = rules_match.rules_lines(r["regulation"])
        # a list only when every line is exactly one of IFW's sentences; otherwise IFW's full paragraph,
        # so no rule ever looks tied to (or freed from) a date it isn't
        one_sentence = all(not re.search(r"[.;]\s+[A-Z(]", x) for x in parts["lines"])
        simple = one_sentence and len(parts["lines"]) <= 8 and all(len(x) <= 220 for x in parts["lines"])
        full = r["regulation"].split(").", 1)[1].strip() if "Zone)." in r["regulation"][:200] else r["regulation"]
        # line breaks before IFW's own section labels and closed-area dashes (words unchanged; check_site ignores <br>)
        full_html = re.sub(r"\s(?=(?:Ice [Ff]ishing:|Open [Ww]ater [Ff]ishing:|- That portion))", "<br>", str(escape(full)))
        d = date.fromisoformat(r["fetched"])
        defs = rules_match.code_defs()
        # a line that is only a code ("A") gets IFW's definition inside it; codes buried mid-sentence go in a key below
        lines = [{"text": x, "def": defs.get(x.strip()) if x.strip() in defs else None} for x in parts["lines"]]
        inline = {x["text"].strip() for x in lines if x["def"]}
        key = [(c, defs[c]) for c in rules_match.bare_codes(r["regulation"]) if c in defs and c not in inline]
        return {"matched": True, "zone": r["zone"], "simple": simple, "lead": parts["lead"], "lines": lines,
                "full": full, "full_html": full_html, "codes": parts["codes"], "listed_as": f'{r["water"]}, {r["towns"]}'.rstrip("."),
                "checked": f"{d:%b} {d.day}, {d.year}", "key": key}

    # Fishing tips (site/tips.py): picked from each water's own data on the data's date, so they follow the
    # season and fresh stockings. TIPS_TODAY=YYYY-MM-DD previews another day (testing only).
    tips_today = date.fromisoformat(os.environ["TIPS_TODAY"]) if os.environ.get("TIPS_TODAY") else upd
    tip_cards, tip_safety = TIPS.load_cards(), TIPS.load_safety()
    laws_by_name = defaultdict(list)  # every IFW listing by name, any town (unmatched rivers' hatch check)
    for L in csv.DictReader((S.ref / "special_laws.csv").open()):
        laws_by_name[rules_match.name_key(L["water"])].append(L["regulation"])

    def tips_box(w):
        e, r = w["e"], rules_found.get(w["path"]) or {}
        same = [x for n in {e["name"], *e.get("report_names", [])} for x in laws_by_name.get(rules_match.name_key(n), [])]
        ls = launches_by_path.get(w["path"]) or []
        launch = "the " + ls[0]["title"].split(" (")[0].lower() if ls else None
        t = TIPS.tags(w["page"], w["events"], r.get("regulation"), launch, tips_today, r.get("zone", ""), same)
        picked = TIPS.pick(t, w["page"], tip_cards, tip_safety)
        return {"phase": COPY["water"]["tips_phase"][t["phase"]], "lines": picked} if picked else None

    def usual(path):  # lake page lines: [{"season", "text", "basis"}]
        out = []
        for s, label in (("spring", "Spring"), ("fall", "Fall")):
            x = (est.get(path) or {}).get(s)
            if x:
                out.append({"season": label, "text": COPY["water"]["usual_varies"] if x["varies"] else EST.fmt_range(x),
                            "basis": EST.basis(x)})
        return out

    def coming(paths=None, limit=None):  # [{"name", "path", "where", "range"}] due in the next 2 weeks
        rows = []
        for path, x in EST.coming_up(est, est_today):
            w = w_by_path.get(path)
            if not w or (paths is not None and path not in paths):
                continue
            rows.append({"name": w["name"], "path": path, "where": f"{w['town']}" if w["town"] else f"{w['county']} County",
                         "range": EST.fmt_range(x)})
        return rows[:limit] if limit else rows
    spring_starts = sorted(x["spring"]["lo"] for x in est.values() if x.get("spring") and not x["spring"]["varies"])
    next_start = spring_starts[len(spring_starts) // 10] if spring_starts else None
    off_season = COPY["state"]["coming_off"].format(date=f"{next_start:%b} {next_start.day}") if next_start else ""
    county_path = {p["entity"]["county"]: p["path"] for p in pages if p["type"] == "county"}

    def what(ev):
        return f"{ev['n']:,} {sp_name(ev['species']).lower()}, {ev['sz']}\u00a0in"  # no line break between 17 and in

    # "New this week": stockings in the 7 days up to the latest stocking date.
    latest = max(ev["date"] for ev in events)
    cutoff = (date.fromisoformat(latest) - timedelta(days=6)).isoformat()
    new = []
    for w in sorted(waters, key=lambda w: (w["last"], w["win_fish"]), reverse=True):
        recent = [ev for ev in w["events"] if ev["date"] >= cutoff]
        if recent:
            ev = recent[0]
            new.append({"path": w["path"], "name": w["name"], "town": town_name(ev["town"]), "date": d_short(ev["date"]), "sp": ev["species"], "what": what(ev)})
    new = new[:8]
    # Report page panel: the same week grouped by county (the table already lists the waters).
    # A river or county-line lake counts in each county it was stocked in this week, like county pages.
    wk = defaultdict(lambda: {"waters": set(), "fish": 0})
    for w in waters:
        for ev in w["events"]:
            if ev["date"] >= cutoff and ev["county"]:
                wk[ev["county"]]["waters"].add(w["path"]); wk[ev["county"]]["fish"] += ev["n"]
    new_counties = sorted(({"name": c, "path": county_path.get(c, "#counties"), "n": len(v["waters"]), "fish": v["fish"]}
                           for c, v in wk.items()), key=lambda x: (-x["n"], -x["fish"], x["name"]))
    new_range = f"{d_short(cutoff)} – {d_short(latest)}"
    # Off-season: the newest stockings can be weeks old, so don't call them "new this week".
    new_heading = COPY["state"]["new_heading"] if (upd - date.fromisoformat(latest)).days <= 10 else COPY["state"]["recent_heading"]

    all_win = [ev for w in waters for ev in w["win"]]
    stats = {"fish": f"{sum(ev['n'] for ev in all_win):,}", "stockings": f"{len(all_win):,}",
             "waters": f"{sum(1 for w in waters if w['win']):,}"}

    # State page side rail: fish by month over the 12 months of the window, and the species mix.
    w_start = seasons.start(win[0])
    months = [((w_start.year * 12 + w_start.month - 1 + i) // 12, (w_start.month - 1 + i) % 12 + 1) for i in range(12)]
    by_month = Counter()
    for ev in all_win:
        by_month[(int(ev["date"][:4]), int(ev["date"][5:7]))] += ev["n"]
    peak = max(by_month.values() or [1])
    month_bars = [{"label": date(y, m, 1).strftime("%b"), "fish": by_month[(y, m)], "fish_txt": f"{by_month[(y, m)]:,}",
                   "pct": round(100 * by_month[(y, m)] / peak, 1)} for y, m in months]
    top2 = sorted(month_bars, key=lambda b: -b["fish"])[:2]
    by_sp = Counter()
    for ev in all_win:
        by_sp[ev["species"]] += ev["n"]
    tot = sum(by_sp.values()) or 1
    mix = [{"name": sp_name(c), "color": SPECIES_COLOR.get(c, "#5C5B53"), "pct": round(100 * n / tot, 1),
            "pct_txt": f"{100 * n / tot:.0f}%" if n / tot >= 0.005 else "<1%"} for c, n in by_sp.most_common()]
    rail = {"months": month_bars, "peaks": top2, "mix": mix}

    # ---- Jinja
    env = Environment(loader=FileSystemLoader(SITE / "templates"), autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    asset_v = hashlib.sha256(b"".join(f.read_bytes() for f in sorted((SITE / "assets").iterdir()) if f.is_file())).hexdigest()[:8]  # vendor/ is versioned by folder name
    # Sign-up cap: forms switch to the waitlist once Buttondown's count reaches subscriber_cap.
    cnt_file = SITE / "subscriber_count.json"
    sub_count = json.loads(cnt_file.read_text())["count"] if cnt_file.exists() else None
    cap = int(CFG.get("subscriber_cap") or 0)
    alerts_full = bool(cap and sub_count is not None and sub_count >= cap)
    print(f"subscribers: {sub_count if sub_count is not None else 'unknown'} / cap {cap or 'none'}{' -> WAITLIST' if alerts_full else ''}")
    # When the scraper last checked the state's report (ET), shown on the report page so readers see it's fresh.
    from datetime import datetime as _dt, timezone as _tz
    from zoneinfo import ZoneInfo as _Z
    _st = S.data / "state.json"
    _ck = json.loads(_st.read_text()).get("last_processed_utc") if _st.exists() else None
    if _ck:
        _t = _dt.fromisoformat(_ck.replace("Z", "+00:00")).astimezone(_Z("America/New_York"))
        checked_short = f"{_t:%b} {_t.day}, {_t.hour % 12 or 12}:{_t:%M}{'am' if _t.hour < 12 else 'pm'}"
    else:
        checked_short = ""
    common = {"base_url": CFG["base_url"].rstrip("/"), "checked_short": checked_short, "brand": CFG["brand"], "state": ST, "copy": COPY,
              "updated_long": d_long(updated), "asset_v": asset_v, "data_v": updated.replace("-", ""),
              "species_color": SPECIES_COLOR, "species_name": {c: sp_name(c) for c in sp_codes},
              "window_label": win_label, "since": SINCE, "since_short": SINCE_SHORT, "buttondown": CFG.get("buttondown_username", ""), "support_url": CFG.get("support_url", ""), "feedback_url": CFG.get("feedback_url", ""), "contact_email": CFG.get("contact_email", ""), "cf_analytics_token": CFG.get("cf_analytics_token", ""), "alerts_full": alerts_full, "waitlist_url": CFG.get("waitlist_url", ""), "noindex": False,
              "county_names": sorted(county_path), "tag_prefix": S.prefix, "manage_api": CFG.get("manage_api", "")}

    if S.primary and OUT.exists():  # other states add their pages to the same build
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    def write(path: str, tpl: str, **ctx):
        f = OUT / path.lstrip("/") / "index.html" if path.endswith("/") else OUT / path.lstrip("/")
        f.parent.mkdir(parents=True, exist_ok=True)
        html = env.get_template(tpl).render(**{**common, **ctx})
        f.write_text(external_new_tab(html, common["base_url"]))

    state_slug = ST["slug"]
    # Count the way the county page does: a lake on a county line counts in each county
    # it was stocked in, so the tile always matches the page it links to.
    counties = sorted(({"name": c, "path": p, "n": sum(1 for w in waters if any(ev["county"] == c for ev in w["win"]))}
                       for c, p in county_path.items()), key=lambda x: x["name"])
    species_pages = [{"name": p["entity"]["label"], "path": p["path"]}
                     for p in sorted((p for p in pages if p["type"] == "species"), key=lambda p: SPECIES_ORDER.index(p["entity"]["species"]) if p["entity"]["species"] in SPECIES_ORDER else 99)]

    # ---- FAQ for the state page (numbers recomputed every build), plus FAQPage structured data
    tot = sum(ev["n"] for ev in all_win) or 1
    by_month = Counter()
    for ev in all_win:
        by_month[int(ev["date"][5:7])] += ev["n"]
    pct = lambda n: f"{round(n / tot * 100)}%"
    spring = sum(v for m, v in by_month.items() if 3 <= m <= 8)
    MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    spring_top = sorted(sorted((kv for kv in by_month.items() if 3 <= kv[0] <= 8), key=lambda kv: -kv[1])[:2])
    fall_top = max((kv for kv in by_month.items() if not 3 <= kv[0] <= 8), key=lambda kv: kv[1], default=(10, 0))
    by_sp = Counter()
    for ev in all_win:
        by_sp[ev["species"]] += ev["n"]
    sp_txt = ", ".join(f"{sp_name(c).lower()} {pct(v)}" for c, v in by_sp.most_common())
    mid = sum(ev["n"] for ev in all_win if 6 <= ev["sz"] < 14)
    big = sum(ev["n"] for ev in all_win if ev["sz"] >= 14)
    w0, w1 = seasons.label(win[0]), seasons.label(win[1])
    faq = [
        (f"When does {ST['name']} stock trout?",
         f"In two waves. Since {SINCE} ({w0} and {w1}), {pct(spring)} of fish went in between March and August, mostly in "
         f"{' and '.join(MONTH_NAMES[m - 1] for m, _ in spring_top)}, and {pct(tot - spring)} between September and February, "
         f"mostly in {MONTH_NAMES[fall_top[0] - 1]}. Almost nothing is stocked in the middle of winter."),
        ("How often is the stocking report updated?",
         f"The {ST['agency']} updates its stocking report about every business day during stocking season, usually a day after the fish go in. "
         "We check it twice a day and send alerts as soon as a new stocking appears."),
        (f"What fish does {ST['name']} stock?",
         f"By number of fish since {SINCE}: {sp_txt}."),
        ("How big are stocked trout?",
         f"Most are catchable size: {pct(mid)} of fish were 6 to 13 inches long, and about {pct(big)} were 14 inches or bigger. "
         "Each water's page lists the length of every stocking."),
        ("Can I fish a water right after it's stocked?",
         "Usually, but many waters have special rules, such as fly-fishing only, closed seasons, children-only waters or bag limits. "
         f"Always check the official fishing laws for that water first: {ST['rules_page']}"),
        ("How do I get an email when a lake is stocked?",
         "Tick Alert me next to any waters you fish, enter your email once and click the confirm link we send. It's free. "
         "You'll get one short email each time one of your waters is stocked."),
        ("Can I get one email for a whole county?",
         "Yes. Pick a county in the sign-up box and you'll get one email every Friday morning listing every water there "
         "that the state added to its report that week. You can choose all waters, only lakes and ponds, or only rivers "
         "and streams. In spring and fall it also lists waters there that are usually stocked in the next 2 weeks, so you "
         "hear before the season starts. Weeks with nothing new and nothing usually due get no email."),
        ("How do you estimate when a water will be stocked?",
         "From the state's own stocking reports since 2010. For each water we take the first stocking date of each spring "
         "and each fall, and look at the last 8 seasons. Waters stocked at least 4 times get a range around their usual date: "
         "about 3 weeks when the timing is steady, about 4 weeks when it moves around more. Waters whose timing jumps around "
         "say \"timing varies\" instead. We leave out spring 2020, when stocking ran about 10 days early across the state. "
         "Tested on 2021 to 2025, using only earlier years each time, the range was right about 4 times in 5. It's an estimate: "
         "the state doesn't publish a stocking schedule, and weather and hatchery work move the dates."),
        ("How do I change or stop my emails?",
         ("Click Manage my alerts at the bottom of any email to untick waters or counties, add new ones, or switch a county "
          "to lakes only or rivers only. To stop all emails, click unsubscribe at the bottom of any email.")
         if CFG.get("manage_api") else
         ("To stop all emails, click unsubscribe at the bottom of any email. To add or drop a water or county, "
          f"email {CFG.get('contact_email') or 'us'} with what you'd like changed and we'll update it for you.")),
    ]
    state_page = dict(by_path[f"/{state_slug}/"])
    jl = json.loads(json.dumps(state_page.get("jsonld") or {"@context": "https://schema.org", "@graph": []}))
    jl.setdefault("@graph", []).append({"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]})
    state_page["jsonld"] = jl

    # Stockings in the state's current report that are older than our two seasons. They're on their
    # water pages but not in the totals; the note under the Maine table says so (check_site source_tie).
    cur_path = S.data / "stockings_current.csv"
    old_rows = [r for r in csv.DictReader(cur_path.open()) if seasons.season_of(date.fromisoformat(r["date"])) not in win] if cur_path.exists() else []
    outside = {"n": len(old_rows), "fish": f"{sum(int(r['qty']) for r in old_rows):,}"} if old_rows else None

    # The report table's rows, built into the page itself (Dec 17). Crawlers that don't run JavaScript
    # (most AI crawlers, and Google before it renders) now see and follow every water from the report page
    # instead of "Loading…". report.js redraws the table from waters.json as soon as it loads; until then CSS
    # shows only the first 10, which match its default view (both seasons, all species, newest first).
    def table_row(w):
        ev0, counties_in = w["win"][0], sorted({ev["county"] for ev in w["win"]})
        sp_seen = list(dict.fromkeys(ev["species"] for ev in w["win"]))
        where = (" and ".join(counties_in) + " counties") if len(counties_in) > 1 else f"{(counties_in or [w['county']])[0]} County"
        last_sub = f"{ev0['n']:,} {sp_name(ev0['species']).lower()}, {ev0['sz']}\u00a0in" + (f", at\u00a0{town_name(ev0['town'])}" if w["multi_town"] else "")
        return {"name": w["name"], "path": w["path"], "sub": (f"{w['town']} · " if w["town"] else "") + where,
                "species": sp_seen, "fish": f"{w['win_fish']:,}", "last": d_long(ev0["date"]), "last_sub": last_sub}
    table_rows = [table_row(w) for w in sorted((w for w in waters if w["win"]),
                                               key=lambda w: (w["win"][0]["date"], w["win_fish"]), reverse=True)]

    if S.primary:
        write("/", "home.html", page=by_path["/"], nav="", new=new, stats=stats, new_heading=new_heading)
    faq_ids = {q: "faq-estimates" for q, _ in faq if q.startswith("How do you estimate")}
    write(f"/{state_slug}/", "state.html", page=state_page, faq=faq, faq_ids=faq_ids, nav="report", coming=coming(limit=8),
          coming_total=len(coming()), off_season=off_season, new=new, new_range=new_range, new_heading=new_heading,
          new_counties=new_counties, new_counties_heading=COPY["state"]["county_week_heading"] if new_heading == COPY["state"]["new_heading"] else COPY["state"]["county_recent_heading"],
          stats=stats, counties=counties, species_pages=species_pages, rail=rail, outside=outside, table_rows=table_rows)

    # ---- waters.json for the report table
    views = [{"label": COPY["state"]["period_all"], "summary": f"{seasons.label(win[0])} + {seasons.label(win[1])}", "seasons": [s_idx[win[0]], s_idx[win[1]]]}]
    for s in reversed(win):  # only the two seasons in the window; older ones are incomplete
        if any(ev["season"] == s for ev in events):
            views.append({"label": seasons.label(s), "summary": seasons.label(s), "seasons": [s_idx[s]]})
    table = {"species": [[sp_name(c), SPECIES_COLOR.get(c, "#5B655F")] for c in sp_codes],
             "seasons": [seasons.label(s) for s in season_list], "views": views,
             "waters": [[w["name"], w["town"], w["county"], w["kind"],
                         round(float(w["e"]["acres"])) if w["e"]["acres"] else 0, w["path"], 0,
                         # A water stocked in more than one town carries each stocking's town ([..., town]).
                         [[sp_idx[ev["species"]], ev["date"], ev["n"], ev["sz"], s_idx[ev["season"]]]
                          + ([town_name(ev["town"])] if w["multi_town"] else []) for ev in w["events"]],
                         # Every county it was stocked in this window, so the county filter matches the tiles and county pages.
                         sorted({ev["county"] for ev in w["win"]} or {w["county"]}),
                         ", ".join(towns_of(w["events"]))]  # every town, for search
                        for w in waters if w["events"]]}
    (OUT / state_slug / "waters.json").write_text(json.dumps(table, separators=(",", ":")))

    lakes_xy = []
    for r in csv.DictReader((S.ref / "lakes_dep.csv").open()):
        c = r["county"].split(",")[0].strip().title()
        if r["lat"] and c in COUNTY_FIPS.values():  # skip border lakes listed as "Oxford, Franklin" etc.
            lakes_xy.append((float(r["lon"]), float(r["lat"]), c))
    shapes, labels, proj = map_shapes(lakes_xy)
    # Shared outline for the small "where it is" map on every lake page.
    (OUT / "assets").mkdir(parents=True, exist_ok=True)
    county_id = lambda c: "c-" + c.lower().replace(" ", "-")
    (OUT / "assets" / f"{S.slug}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {shapes["w"]} 1000"><path id="outline" d="{shapes["outline"]}"/>'
        + "".join(f'<path id="{county_id(c["name"])}" d="{c["d"]}"/>' for c in shapes["counties"]) + "</svg>")

    # ---- Boat launches (state list), matched to water pages by name + distance/town
    launch_rows = boat_launches.load()
    launches_by_path = {}
    for i, ls in boat_launches.match([w["e"] for w in waters], launch_rows).items():
        ls = sorted(ls, key=lambda L: ((L.get("S_or_L") or "").lower() != "state", -float(L.get("RIGPARK") or 0)))
        launches_by_path[waters[i]["path"]] = [boat_launches.describe(L) for L in ls[:6]]
    print(f"boat launches: {len(launch_rows)} in state list, on {len(launches_by_path)} water pages")

    # ---- Water pages
    months_order = [(3 + i - 1) % 12 + 1 for i in range(12)]  # Mar..Feb, the two-season window
    for w in waters:
        e, evs = w["e"], w["events"]
        if not evs:
            continue
        last = evs[0]
        days = (upd - date.fromisoformat(last["date"])).days
        by_m, by_m_sp = Counter(), defaultdict(Counter)
        for ev in w["win"]:
            by_m[int(ev["date"][5:7])] += ev["n"]
            by_m_sp[int(ev["date"][5:7])][ev["species"]] += ev["n"]
        sp_rows = defaultdict(list)
        for ev in w["win"]:
            sp_rows[ev["species"]].append(ev)
        # Stack order = the "What's stocked" list order (most fish first), biggest at the bottom.
        sp_order = [c for c, _ in sorted(sp_rows.items(), key=lambda kv: -sum(x["n"] for x in kv[1]))]
        top = max(by_m.values(), default=0)
        months = []
        for m in months_order:
            h = max(4, round(by_m[m] / top * 140)) if by_m[m] else 4
            segs = [{"color": SPECIES_COLOR.get(c, "#5B655F"), "pct": round(by_m_sp[m][c] / by_m[m] * 100, 2)}
                    for c in reversed(sp_order) if by_m_sp[m][c]] if by_m[m] else []
            months.append({"name": MONTHS[m - 1], "v": by_m[m], "label": short_num(by_m[m]), "h": h, "segs": segs,
                           "title": ", ".join(f"{sp_name(c)} {by_m_sp[m][c]:,}" for c in sp_order if by_m_sp[m][c])})
        what_rows = [{"sp": c, "fish_txt": f"{sum(x['n'] for x in rows):,}", "sizes": size_range([x["sz"] for x in rows])}
                     for c, rows in sorted(sp_rows.items(), key=lambda kv: -sum(x["n"] for x in kv[1]))]
        all_towns = towns_txt(towns_of(evs), cap=6)
        # "Pond in Orrington, Penobscot County, Maine"; just "In Norway, ..." when the name doesn't say what it is.
        wtype = water_type(w["name"])
        place = f"{all_towns}, {e['county']} County, {ST['name']}" if all_towns else f"{e['county']} County, {ST['name']}"
        where = f"{wtype} in {place}" if wtype else f"In {place}"
        nearby = [x for x in sorted(waters, key=lambda x: x["last"], reverse=True) if x["county"] == w["county"] and x["path"] != w["path"] and x["events"]][:6]
        lat, lon = e["lat"], e["lon"]
        ctx = {
            "usual": usual(w["path"]),
            "rules": rules_box(w["path"]),
            "tips": tips_box(w),
            "twice": any(ev["twice"] for ev in w["events"]),
            # small map in "Before you go" (site/assets/lakemap.js): the water and its launches
            "minimap": ({"lat": float(lat) if lat else None, "lon": float(lon) if lon else None,
                         "acres": float(e["acres"]) if e.get("acres") else None,
                         "launches": [[round(l["lon"], 5), round(l["lat"], 5), l["title"], l["details"], l["town"], l["directions"]]
                                      for l in launches_by_path.get(w["path"], []) if l["lat"] and l["lon"]]}
                        if CFG.get("map_tiles") and (lat or any(l["lat"] for l in launches_by_path.get(w["path"], []))) else None),
            "name": w["name"], "slug": w["path"].strip("/").split("/")[-1], "county": e["county"], "kind": w["kind"],
            "county_path": county_path.get(e["county"], f"/{state_slug}/"), "where": where,
            # side heading: "The pond", "The brook"; falls back to the lake/river wording
            "about_heading": f"The {wtype.lower()}" if wtype else (COPY["water"]["river_heading"] if w["kind"] == "river" else COPY["water"]["lake_heading"]),
            "where_short": f"{w['town']}, {ST['abbr']}" if w["town"] else f"{e['county']} County",
            "kids": False, "recent": days <= 30,
            "last": {"sp": last["species"], "date_short": d_short(last["date"]), "date_long": d_long(last["date"]),
                     "qty_txt": f"{last['n']:,}", "size": last["sz"]},
            "acres": f"{float(e['acres']):,.0f}" if e["acres"] and float(e["acres"]) >= 10 else (f"{float(e['acres']):.1f}" if e["acres"] else ""),
            "depth": f"{float(e['max_depth_ft']):.0f}" if e["max_depth_ft"] else "",
            "elevation": f"{float(e['elevation_ft']):,.0f}" if e["elevation_ft"] else "",
            "win_fish": w["win_fish"], "win_fish_txt": f"{w['win_fish']:,}",
            "months": months, "what": what_rows,
            "chart_label": "Fish stocked by month: " + "; ".join(f"{b['name']} {b['v']:,} ({b['title']})" for b in months if b["v"]),
            "chart_species": [{"name": sp_name(c), "color": SPECIES_COLOR.get(c, "#5B655F")} for c in sp_order] if len(sp_order) > 1 else [],
            "history": [{"date": d_long(ev["date"]), "season": seasons.label(ev["season"]), "sp": ev["species"], "size": ev["sz"],
                         "qty": f"{ev['n']:,}", "town": town_name(ev["town"])} for ev in evs],
            "multi_town": w["multi_town"],
            "summary": lake_summary(w, e),
            "answer": lake_answer(w, win),
            "seasons": season_groups(w, win),
            "since": since_label(win),
            "report_names": ", ".join(e["report_names"]),
            "nearby": [{"path": x["path"], "name": x["name"], "town": town_name(x["events"][0]["town"]), "date": d_short(x["last"]), "what": what(x["events"][0])} for x in nearby],
            "directions": f"https://www.google.com/maps/dir/?api=1&destination={lat},{lon}" if lat else "",
            "coords": f"{float(lat):.4f}, {float(lon):.4f}" if lat else "",
            "loc": ({"x": round(proj(float(lon), float(lat))[0], 1), "y": round(proj(float(lon), float(lat))[1], 1),
                     "county_id": county_id(e["county"]), "w": shapes["w"]} if lat else None),
            "launches": launches_by_path.get(w["path"], []),
            "depth_map": f"https://lakesofmaine.org/lake-overview.html?m={e['midas']}" if e.get("midas") and w["kind"] == "lake" else "",
            "best_guess": bool(e.get("best_guess")) and bool(lat),
            "best_guess_link": (CFG["feedback_url"] + "?page=" + quote(w["path"]) + "&water=" + quote(w["name"])) if CFG.get("feedback_url") else ("mailto:" + CFG.get("contact_email", "") + "?subject="
                                + quote(f"Lake match: {w['name']} ({w['path']})")),
        }
        write(w["path"], "water.html", page=w["page"], nav="report", w=ctx, map_tiles=CFG.get("map_tiles", ""))

    # ---- County, town and species listing pages
    for p in pages:
        if p["type"] not in ("county", "town", "species"):
            continue
        ent = p["entity"]
        members = [w_by_path[m] for m in ent["members"] if m in w_by_path and w_by_path[m]["events"]]
        only = ent.get("species")
        # A town page counts only stockings made in that town, and a county page only
        # those made in that county. A river through several towns, or a lake on a
        # county line, would otherwise show its whole total on every page it's on.
        here = ent["town"] if p["type"] == "town" else None
        in_county = ent["county"] if p["type"] == "county" else None
        def keep(ev):
            return ((not only or ev["species"] == only) and (not here or town_name(ev["town"]) == here)
                    and (not in_county or ev["county"] == in_county))
        rows, all_ev, latest = [], [], []
        for w in members:
            evs = [ev for ev in w["events"] if keep(ev)]
            latest += evs[:1]
            wev = [ev for ev in evs if ev["season"] in win]
            all_ev += wev
            if not evs:
                continue
            fish = sum(ev["n"] for ev in wev)
            part = here or in_county  # this page shows only part of the water's stockings
            sp_pool = (wev or evs) if part else (w["win"] or w["events"])
            sp_set = [c for c in sp_codes if any(ev["species"] == c for ev in sp_pool)]
            acres = w["e"]["acres"]
            elsewhere = part and any(not keep(ev) for ev in w["events"] if not only or ev["species"] == only)
            # The towns where the stockings this row counts were made: on a county page only that
            # county's towns (Rockwood, not Greenville); a river lists every town it was stocked in.
            town = here or towns_txt(towns_of(wev or evs))
            rows.append({"path": w["path"], "name": w["name"], "town": town, "species": sp_set, "fish": f"{fish:,}", "n": len(wev),
                         "last": d_long(evs[0]["date"]), "last_what": what(evs[0]),
                         "sub": f"{w['county']} County" + (f" · {float(acres):,.0f}\u00a0acres" if acres and float(acres) >= 1 else ""),
                         "sortkeys": [w["name"].lower(), town.lower(), 0, fish, len(wev), evs[0]["date"]],  # sort by the town shown
                         "twice": any(ev["twice"] for ev in (wev or evs[:1])),
                         "log": [{"date": d_long(ev["date"]), "season": seasons.label(ev["season"]), "sp": ev["species"], "twice": ev["twice"],
                                  "size": ev["sz"], "qty": f"{ev['n']:,}", "town": town_name(ev["town"]) if w["multi_town"] and not here else ""}
                                 for ev in (wev or evs[:1])],
                         "log_sum": (f"{len(wev)} stocking{'s' if len(wev) != 1 else ''} · {fish:,} fish · "
                                     f"{size_range([ev['sz'] for ev in wev])} in · since {SINCE_SHORT}"
                                     + ((f" · in {here} only; open the water's page for every town" if here else
                                         f" · in {in_county} County only; open the water's page for the whole lake") if elsewhere else "")) if wev else f"Not stocked since {SINCE}"})
        rows.sort(key=lambda r: r["sortkeys"][5], reverse=True)
        st = {"waters": f"{sum(1 for r in rows if r['n']):,}", "fish": f"{sum(ev['n'] for ev in all_ev):,}",
              "fish_label": f"{ent['label'].lower()} stocked" if only else "fish stocked",
              "stockings": f"{len(all_ev):,}", "latest": d_short(max(ev["date"] for ev in latest))}
        crumbs = [(ST["name"], f"/{state_slug}/")]
        towns = []
        if p["type"] == "county":
            intro = COPY["listing"]["county_intro"].format(county=ent["county"])
            crumbs.append((f"{ent['county']} County", p["path"]))
            # Same count the town page shows: waters stocked in that town within the window.
            towns = sorted(({"name": q["entity"]["town"], "path": q["path"],
                             "n": sum(1 for m in q["entity"]["members"] if m in w_by_path
                                      and any(town_name(ev["town"]) == q["entity"]["town"] for ev in w_by_path[m]["win"]))}
                            for q in pages if q["type"] == "town" and q["entity"]["county"] == ent["county"]), key=lambda t: t["name"])
        elif p["type"] == "town":
            intro = COPY["listing"]["town_intro"].format(town=ent["town"])
            crumbs += [(f"{ent['county']} County", county_path.get(ent["county"], "/")), (ent["town"], p["path"])]
        else:
            intro = COPY["listing"]["species_intro"].format(species=ent["label"].lower())
            crumbs.append((ent["label"], p["path"]))
        write(p["path"], "listing.html", page=p, nav="report", crumbs=crumbs, intro=intro, stats=st, rows=rows,
              fish_head=f"Total {ent['label'].lower()}" if only else COPY["state"]["col_fish"], towns=towns, county=ent.get("county", ""),
              coming=coming(set(ent.get("members", []))) if p["type"] == "county" else [], off_season=off_season)

    # ---- Map
    cur = win[1]
    cats = [["Stocked in the last 30 days", "#16201B", "#FFFFFF"],
            [f"Stocked earlier in {seasons.label(cur).lower()}", "#7D8781", "#FFFFFF"],
            [f"Stocked in {seasons.label(win[0]).lower()}", "#E4E2DB", "#8F9892"]]
    pins = []
    for w in waters:
        e = w["e"]
        if w["kind"] != "lake" or not e["lat"] or not w["win"]:
            continue
        last = w["win"][0]
        days = (upd - date.fromisoformat(last["date"])).days
        cat = 0 if days <= 30 else (1 if any(ev["season"] == cur for ev in w["win"]) else 2)
        x, y = proj(float(e["lon"]), float(e["lat"]))
        pins.append([w["name"], w["town"], w["county"], round(x / shapes["w"] * 100, 2), round(y / 10, 2), cat, last["date"], last["n"],
                     sp_idx[last["species"]], last["sz"], w["win_fish"], len(w["win"]),
                     sorted({sp_idx[ev["species"]] for ev in w["win"]}), round(float(e["acres"])) if e["acres"] else 0, w["path"],
                     round(float(e["lon"]), 5), round(float(e["lat"]), 5)])
    pins.sort(key=lambda p: -p[5])  # draw older first so recent pins sit on top
    (OUT / state_slug / "map").mkdir(parents=True, exist_ok=True)
    (OUT / state_slug / "map.json").write_text(json.dumps(
        {"species": table["species"], "cats": cats, "pins": pins, "counties": labels, "since": SINCE}, separators=(",", ":")))
    map_tiles = CFG.get("map_tiles", "")
    if map_tiles:  # zoomable map (site/assets/map2.js): shapes and boat launches in lon/lat
        lw = []
        for L in launch_rows:
            d = boat_launches.describe(L)
            if d["lat"] and d["lon"]:
                lw.append([round(d["lon"], 5), round(d["lat"], 5), d["title"], (L.get("WATER_BODY") or "").strip(),
                           d["town"], d["details"]])
        (OUT / state_slug / "map-geo.json").write_text(json.dumps(
            {"maine": shapes["geo"]["maine"], "counties": shapes["geo"]["counties"], "inner": shapes["geo"]["inner"],
             "launches": lw}, separators=(",", ":")))
    write(f"/{state_slug}/map/", "map.html", page=by_path[f"/{state_slug}/map/"], nav="map", map=shapes, map_tiles=map_tiles)

    if S.primary:  # pages every state shares are built once
        shared_pages(write)

    n = sum(1 for _ in OUT.rglob("index.html"))
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    print(f"built {n} pages, {len(pins)} map pins, {len(table['waters'])} waters in table, {size / 1e6:.1f} MB -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(states.run_all(main, __file__))
