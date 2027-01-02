"""Search groundwork: the page plan, structured data, sitemap and crawler files.

Builds, from the live data, every page the site will have, with its web
address, title, description, heading and structured data (JSON-LD), plus:
  site/seo/pages.json            the page plan (the HTML builder renders it)
  site/public/sitemap.xml        every page for search engines
  site/public/robots.txt         lets search and AI crawlers in
  site/public/llms.txt           plain-language guide to the site for AI tools
  site/public/data/maine-stocking.csv  this calendar year's stockings (same span as the state report), downloadable

Web addresses are permanent once Google indexes them, so slugs are derived
from stable things (official lake names and IDs) and never from counts.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))
sys.path.insert(0, str(ROOT / "site"))

import seasons  # noqa: E402
import states  # noqa: E402
from states import S  # noqa: E402
from events import load_events  # noqa: E402
from names import SPECIES, slug, town_name, water_name  # noqa: E402

CFG = states.config()
BASE = CFG["base_url"].rstrip("/")
ST = CFG["state"]
OUT_SEO = S.seo
OUT_PUB = ROOT / "site" / "public"

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def fmt_date(iso: str, year: bool = True) -> str:
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}" + (f", {d.year}" if year else "")


def size_txt(x: float) -> str:
    return f"{int(x)}" if float(x).is_integer() else f"{x}"


def fit(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0].rstrip(",.;") + "…"


def species_word(codes: set[str]) -> str:
    salmon = "L.L. SALMON" in codes
    trout = bool(codes - {"L.L. SALMON"})
    return "Trout & Salmon" if salmon and trout else ("Salmon" if salmon else "Trout")


def water_type(name: str, kind: str) -> str:
    n = name.lower()
    if kind == "river/stream" or any(w in n for w in (" river", " brook", " stream", " canal")):
        return "RiverBodyOfWater"
    if " pond" in n or n.endswith("pond") or " bog" in n:
        return "Pond"
    if " lake" in n or n.startswith("lake "):
        return "LakeBodyOfWater"
    return "BodyOfWater"


def crumbs(items: list[tuple[str, str]]) -> dict:
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u} for i, (n, u) in enumerate(items)
        ],
    }


def main() -> int:
    waters = list(csv.DictReader((S.data / "waters.csv").open()))
    events = load_events(S.data)  # size corrections folded in (scraper/events.py)
    state = json.loads((S.data / "state.json").read_text())
    updated = state["last_run_date"]  # the state's report date: how fresh the data is
    year = date.today().year
    win = seasons.window(date.fromisoformat(updated))  # report date, same as build_site.py (not today: they differ from Jan 1 until the first new report)
    win_label = f"{seasons.label(win[0])} + {seasons.label(win[1])}"
    since = seasons.since(win)

    # ---- Group report rows into real-world waters (one page each).
    # Rivers group by name + county, which wrongly merges two different streams
    # that share a name in one county. scraper/overrides/river_splits.csv lists
    # the towns that are a separate water; each gets its own page (named by town).
    splits = {(r["water"], r["county"], r["town"]) for r in csv.DictReader((S.overrides / "river_splits.csv").open())
              if r["decision"] == "split"}
    w_by_key = {(w["water"], w["town"]): w for w in waters}
    entities: dict[tuple, dict] = {}
    for w in waters:
        good = w["midas"] and w["confidence"] in ("high", "medium")
        if good:
            key = ("lake", w["midas"])
            # A lake Daniel pinned by hand (scraper/overrides/) keeps the report's name,
            # the one anglers search for, and its page address stays the same. It
            # gains DEP's data (acres, depth, depth map) but not DEP's sometimes odd
            # name ("Harmone Fire Pond", "Cobscook BSP Hdqtrs Pd").
            name = water_name(w["water"]) if w["match"] == "override" else w["dep_name"].strip()
        elif w["water_kind"] == "river/stream" and (w["water"], w["county"], w["town"]) in splits:
            key = ("river-split", w["water"], w["county"], w["town"])  # page named and addressed by town
            name = water_name(w["water"])
        elif w["water_kind"] == "river/stream":
            key = ("river", w["water"], w["county"])
            name = water_name(w["water"])
        else:
            key = ("other", w["water"], w["town"])
            name = water_name(w["water"])
        e = entities.setdefault(key, {"key": key, "name": name, "kind": w["water_kind"], "rows": [], "midas": w["midas"] if good else "",
                                      "acres": w["acres"] if good else "", "max_depth_ft": w["max_depth_ft"] if good else "",
                                      "elevation_ft": w["elevation_ft"] if good else "", "lat": w["lat"] if good else "", "lon": w["lon"] if good else ""})
        e["rows"].append(w)

    ev_by_row = defaultdict(list)
    for ev in events:
        ev_by_row[(ev["water"], ev["town"])].append(ev)

    used_slugs: set[str] = set()
    for e in entities.values():
        evs = [ev for r in e["rows"] for ev in ev_by_row[(r["water"], r["town"])]]
        evs.sort(key=lambda x: (x["date"], int(x["qty"])), reverse=True)
        e["events"] = evs
        fish_by_town = Counter()
        for ev in evs:
            fish_by_town[ev["town"]] += int(ev["qty"])
        e["towns"] = [town_name(t) for t, _ in fish_by_town.most_common()]
        e["county"] = Counter(r["county"] for r in e["rows"]).most_common(1)[0][0]
        in_win = [ev for ev in evs if seasons.season_of(date.fromisoformat(ev["date"])) in win]
        e["win_events"] = in_win
        e["win_fish"] = sum(int(ev["qty"]) for ev in in_win)
        e["species_codes"] = {ev["species"] for ev in (in_win or evs)}
        # Slug: name + main town for lakes and ponds; name + county for rivers (they cross towns).
        base = slug(e["name"], e["county"] + " county") if e["key"][0] == "river" else slug(e["name"], e["towns"][0] if e["towns"] else "")
        s, i = base, 2
        while s in used_slugs:
            s, i = f"{base}-{i}", i + 1
        used_slugs.add(s)
        e["slug"] = s
        e["path"] = f"/{ST['slug']}/{s}/"

    pages = []
    state_path = f"/{ST['slug']}/"
    all_win = [ev for ev in events if seasons.season_of(date.fromisoformat(ev["date"])) in win]
    total_fish = sum(int(ev["qty"]) for ev in all_win)
    n_waters = sum(1 for e in entities.values() if e["win_events"])
    csv_url = f"/data/{ST['slug']}-stocking.csv"

    # ---- Home (multi-state hub; Maine for now)
    if S.primary:
        pages.append({
            "type": "home", "path": "/",
            "title": "Fish Stocking Reports, Searchable and Updated Daily",
            "description": f"Find where trout and salmon were just stocked. {ST['name']}'s official stocking report, searchable by lake, town, county and species, with free email alerts.",
            "h1": "Fish stocking reports, searchable and updated daily",
            "lastmod": updated,
            "jsonld": {"@context": "https://schema.org", "@graph": [
                {"@type": "WebSite", "name": CFG["brand"], "url": BASE + "/"},
            ]},
        })

    # ---- State report page (the #1 search: "maine stocking report")
    pages.append({
        "type": "state", "path": state_path,
        "title": f"{ST['name']} Fish Stocking Report {year} · Updated {fmt_date(updated, False)}",
        "description": fit(f"Every water {ST['name']} stocked since {since}: {n_waters} waters, {total_fish:,} fish. Search by lake, town, county or species. Updated {fmt_date(updated)}.", 160),
        "h1": f"{ST['name']} fish stocking report",
        "lastmod": updated,
        "jsonld": {"@context": "https://schema.org", "@graph": [
            {
                "@type": "Dataset",
                "name": f"{ST['name']} fish stocking report",
                "description": f"Every trout and salmon stocking reported by the {ST['agency']}: date, water, town, county, species, number of fish and length. Updated after each new state report.",
                "url": BASE + state_path,
                "keywords": [f"{ST['name']} stocking report", "trout stocking", "fish stocking", "stocked ponds"],
                "temporalCoverage": f"{min(ev['date'] for ev in all_win)}/{max(ev['date'] for ev in all_win)}",
                "spatialCoverage": {"@type": "Place", "name": f"{ST['name']}, USA"},
                "dateModified": updated,
                "isBasedOn": ST["source_report"],
                "license": BASE + "/terms/#data",  # personal, non-commercial use (see site/legal.py)
                "creator": {"@type": "Organization", "name": CFG["brand"], "url": BASE + "/"},
                "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": BASE + csv_url}],
            },
            crumbs([(CFG["brand"], "/"), (f"{ST['name']} stocking report", state_path)]),
        ]},
    })

    # ---- Map page ("maine trout stocking map")
    map_path = f"/{ST['slug']}/map/"
    pages.append({
        "type": "map", "path": map_path,
        "title": f"{ST['name']} Trout Stocking Map {year}",
        "description": fit(f"Map of every lake and pond {ST['name']} stocked since {since}, shaded by how recently. Click a pin for the latest stocking date, species and size.", 160),
        "h1": f"{ST['name']} stocking map", "lastmod": updated,
        "jsonld": {"@context": "https://schema.org", "@graph": [
            crumbs([(CFG["brand"], "/"), (ST["name"], state_path), ("Map", map_path)])]},
    })

    # ---- Water pages
    for e in sorted(entities.values(), key=lambda x: x["path"]):
        last = e["events"][0]
        sp_name = SPECIES.get(last["species"], (last["species"].title(), ""))[0]
        word = species_word(e["species_codes"])
        main_town = e["towns"][0] if e["towns"] else ""
        where = f"{main_town}, {ST['abbr']}" if e["key"][0] != "river" else f"{e['county']} County, {ST['abbr']}"
        title = f"{e['name']} {word} Stocking {year} · {where}"
        if len(title) > 62:
            title = f"{e['name']} {word} Stocking {year}"
        towns_txt = ", ".join(e["towns"][:3]) + (" and more" if len(e["towns"]) > 3 else "")
        desc = (f"{e['name']} ({towns_txt}, {ST['name']}) was last stocked {fmt_date(last['date'])} with "
                f"{int(last['qty']):,} {sp_name.lower()} ({size_txt(float(last['size_in']))} in).")
        if e["win_events"]:
            n_st = len(e['win_events'])
            n_txt = "1 stocking" if n_st == 1 else f"{n_st} stockings"
            desc += f" {e['win_fish']:,} fish in {n_txt} since {since}."
        if len(desc) > 160:
            desc = desc.replace(f"({towns_txt}, {ST['name']})", f"({main_town or e['county'] + ' County'}, {ST['abbr']})")
        if len(desc) > 160 and e["win_events"]:
            desc = desc.replace(f" in {n_txt} since {since}.", f" in {n_txt} since {seasons.since(win, short=True)}.")
        if len(desc) > 160:
            desc = desc.split(". ")[0] + "."
        body = {
            "@type": water_type(e["name"], e["kind"]),
            "name": e["name"],
            "url": BASE + e["path"],
            "containedInPlace": [{"@type": "Place", "name": f"{t}, {ST['name']}"} for t in e["towns"][:6]],
        }
        if e["lat"]:
            body["geo"] = {"@type": "GeoCoordinates", "latitude": float(e["lat"]), "longitude": float(e["lon"])}
        props = []
        if e["acres"]:
            props.append({"@type": "PropertyValue", "name": "Surface area", "value": round(float(e["acres"]), 1), "unitText": "acres"})
        if e["max_depth_ft"]:
            props.append({"@type": "PropertyValue", "name": "Maximum recorded depth", "value": int(float(e["max_depth_ft"])), "unitText": "feet"})
        if e["midas"]:
            props.append({"@type": "PropertyValue", "name": "Maine lake ID (MIDAS)", "value": e["midas"]})
        if props:
            body["additionalProperty"] = props
        county_path = f"/{ST['slug']}/{slug(e['county'] + ' county')}/"
        pages.append({
            "type": "water", "path": e["path"], "title": title, "description": fit(desc, 160), "h1": e["name"],
            "lastmod": last["date"] if last["date"] > "2000" else updated,
            "entity": {
                "name": e["name"], "kind": e["kind"], "county": e["county"], "towns": e["towns"], "midas": e["midas"],
                "acres": e["acres"], "max_depth_ft": e["max_depth_ft"], "elevation_ft": e["elevation_ft"],
                "lat": e["lat"], "lon": e["lon"], "report_names": sorted({r["water"] for r in e["rows"]}),
                "best_guess": any(r["match"] == "override" and r["confidence"] == "medium" for r in e["rows"]),
                "row_keys": sorted([r["water"], r["town"]] for r in e["rows"]),
            },
            "jsonld": {"@context": "https://schema.org", "@graph": [
                body,
                crumbs([(CFG["brand"], "/"), (ST["name"], state_path), (f"{e['county']} County", county_path), (e["name"], e["path"])]),
            ]},
        })

    # ---- County pages
    # A lake on a county line (Moosehead: Greenville in Piscataquis, Rockwood in
    # Somerset) is listed on every county it was stocked in, counting only the
    # stockings made in that county. Same rule as town pages.
    by_county = defaultdict(list)
    for e in entities.values():
        for c in sorted({r["county"] for r in e["rows"]} | {e["county"]}):
            by_county[c].append(e)
    for county, es in sorted(by_county.items()):
        p = f"/{ST['slug']}/{slug(county + ' county')}/"
        here = [ev for e in es for ev in e["win_events"] if ev["county"] == county]
        wf = sum(int(ev["qty"]) for ev in here)
        nw = sum(1 for e in es if any(ev["county"] == county for ev in e["win_events"]))
        pages.append({
            "type": "county", "path": p,
            "title": f"{county} County, {ST['name']} Fish Stocking {year}",
            "description": fit(f"Every stocked lake, pond and stream in {county} County, {ST['name']}: {nw} waters and {wf:,} fish since {since}, with dates, species and sizes.", 160),
            "h1": f"{county} County", "lastmod": max(e["events"][0]["date"] for e in es),
            "entity": {"county": county, "members": sorted(e["path"] for e in es)},
            "jsonld": {"@context": "https://schema.org", "@graph": [
                crumbs([(CFG["brand"], "/"), (ST["name"], state_path), (f"{county} County", p)])]},
        })

    # ---- Town pages ("stocked ponds near <town>")
    by_town = defaultdict(list)
    for e in entities.values():
        # A lake on a county line (Thompson Lake: Poland in Androscoggin, Otisfield
        # in Oxford) belongs on each town's page under that town's own county.
        county_of = {town_name(r["town"]): r["county"] for r in e["rows"]}
        for t in e["towns"]:
            by_town[(t, county_of.get(t, e["county"]))].append(e)
    town_slugs = set()
    for (t, county), es in sorted(by_town.items()):
        if len(es) < 2:
            continue  # one water = the water page already covers it; avoid thin duplicate pages
        ts = slug(t)
        if ts in town_slugs:
            ts = slug(t, county)
        town_slugs.add(ts)
        p = f"/{ST['slug']}/towns/{ts}/"
        recent = [e["name"] for e in sorted(es, key=lambda x: x["events"][0]["date"], reverse=True)]
        names_ = ", ".join(recent[:3])
        if len(names_) > 80:
            names_ = " and ".join(recent[:2])
        if len(names_) > 80:
            names_ = recent[0]
        pages.append({
            "type": "town", "path": p,
            "title": (lambda long: long if len(long) <= 62 else f"Stocked Waters in {t}, {ST['abbr']} ({year})")(
                f"Stocked Ponds and Streams in {t}, {ST['abbr']} ({year})"),
            "description": fit(f"{len(es)} stocked waters in {t}, {ST['name']}, including {names_}. Latest dates, species and sizes.", 160),
            "h1": f"Stocked waters in {t}", "lastmod": max(e["events"][0]["date"] for e in es),
            "entity": {"town": t, "county": county, "members": sorted(e["path"] for e in es)},
            "jsonld": {"@context": "https://schema.org", "@graph": [
                crumbs([(CFG["brand"], "/"), (ST["name"], state_path), (f"{county} County", f"/{ST['slug']}/{slug(county + ' county')}/"), (t, p)])]},
        })

    # ---- Species pages ("where are brook trout stocked in maine")
    by_sp = defaultdict(list)
    for e in entities.values():
        for code in {ev["species"] for ev in e["events"]}:
            by_sp[code].append(e)
    for code, es in sorted(by_sp.items()):
        label, sslug = SPECIES.get(code, (code.title(), slug(code)))
        p = f"/{ST['slug']}/{sslug}/"
        pages.append({
            "type": "species", "path": p,
            "title": f"Where {label.title()} Are Stocked in {ST['name']} ({year})",
            "description": fit(f"All {len(es)} {ST['name']} waters stocked with {label.lower()}, with the latest dates, numbers and sizes. Searchable by town and county.", 160),
            "h1": f"Where {label.lower()} are stocked in {ST['name']}", "lastmod": max(e["events"][0]["date"] for e in es),
            "entity": {"species": code, "label": label, "members": sorted(e["path"] for e in es)},
            "jsonld": {"@context": "https://schema.org", "@graph": [
                crumbs([(CFG["brand"], "/"), (ST["name"], state_path), (label, p)])]},
        })

    # ---- Write outputs
    OUT_SEO.mkdir(parents=True, exist_ok=True)
    (OUT_PUB / "data").mkdir(parents=True, exist_ok=True)
    (OUT_SEO / "pages.json").write_text(json.dumps({"updated": updated, "window": win_label, "pages": pages}, indent=1))

    if S.primary:  # site-wide files: one sitemap for every live state (the others' plans were just built)
        sitemap = pages + [p for x in states.live_states() if not x.primary for p in json.loads(x.plan.read_text())["pages"]]
        urls = "\n".join(
            f"  <url><loc>{escape(BASE + p['path'])}</loc><lastmod>{p['lastmod']}</lastmod></url>" for p in sitemap
        )
        (OUT_PUB / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n'
        )

        ai_bots = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
                   "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "CCBot"]
        robots = ["# Search engines and AI assistants are welcome: this is public stocking data.", "User-agent: *", "Allow: /", ""]
        for b in ai_bots:
            robots += [f"User-agent: {b}", "Allow: /", ""]
        robots.append(f"Sitemap: {BASE}/sitemap.xml")
        (OUT_PUB / "robots.txt").write_text("\n".join(robots) + "\n")

        top = sorted((e for e in entities.values() if e["win_events"]), key=lambda e: e["events"][0]["date"], reverse=True)[:10]
        llms = [
            f"# {CFG['brand']}",
            "",
            f"> Searchable fish stocking reports. Covers {ST['name']} today: every trout and salmon stocking reported by the {ST['agency']}, "
            f"checked twice a day and published within hours of each new state report.",
            "",
            f"Data last updated from the state's report of {fmt_date(updated)}. "
            f"Totals on the site cover the last two stocking seasons ({win_label}); spring runs January to June and fall July to December, so two seasons make a calendar year.",
            "",
            "## Key pages",
            f"- [{ST['name']} stocking report]({BASE}{state_path}): every stocked water, searchable by species, county and town",
            f"- [This year's stockings as CSV]({BASE}{csv_url}): date, water, town, county, species, number of fish, length in inches",
            f"- Each water has its own page, e.g. [{top[0]['name']}]({BASE}{top[0]['path']}), with every stocking, lake size and depth",
            "",
            "## Most recently stocked",
        ]
        for e in top:
            ev = e["events"][0]
            llms.append(f"- [{e['name']}, {e['towns'][0] if e['towns'] else e['county']}]({BASE}{e['path']}): "
                        f"{fmt_date(ev['date'])}, {int(ev['qty']):,} {SPECIES.get(ev['species'], (ev['species'].title(),))[0].lower()} ({size_txt(float(ev['size_in']))} in)")
        llms += ["", "## Source", f"- Official report: {ST['source_report']} ({ST['agency']})",
                 "- This site is independent and not affiliated with the State of Maine. Check official fishing rules before you go: " + ST["rules_page"]]
        (OUT_PUB / "llms.txt").write_text("\n".join(llms) + "\n")

    path_by_row = {}
    for e in entities.values():
        for r in e["rows"]:
            path_by_row[(r["water"], r["town"])] = e["path"]
    with (OUT_PUB / "data" / f"{ST['slug']}-stocking.csv").open("w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["date", "water", "town", "county", "species", "fish", "length_in", "season", "report_name", "page"])
        # This calendar year only: the same span as the state's public report, which starts over each January.
        ytd = [ev for ev in events if ev["date"][:4] == updated[:4]]
        for ev in sorted(ytd, key=lambda x: x["date"], reverse=True):
            ent_path = path_by_row.get((ev["water"], ev["town"]), "")
            wr.writerow([ev["date"], next((e["name"] for e in entities.values() if e["path"] == ent_path), water_name(ev["water"])),
                         town_name(ev["town"]), ev["county"], SPECIES.get(ev["species"], (ev["species"].title(),))[0], ev["qty"],
                         size_txt(float(ev["size_in"])), seasons.label(seasons.season_of(date.fromisoformat(ev["date"]))),
                         ev["water"], BASE + ent_path if ent_path else ""])

    kinds = Counter(p["type"] for p in pages)
    long_titles = sum(1 for p in pages if len(p["title"]) > 62)
    print(f"pages: {len(pages)} {dict(kinds)} | titles over 62 chars: {long_titles} | updated {updated}")
    return 0


if __name__ == "__main__":
    sys.exit(states.run_all(main, __file__, primary_last=True))  # last: its sitemap lists every state's pages
