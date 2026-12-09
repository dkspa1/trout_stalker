"""Preview fishing tips (site/tips.py + site/tips.yml) for every water page on sample dates, and measure
how repetitive they are across pages (search engines dislike the same block of text on many pages).

    python ops/tools/tips_preview.py            # writes ops/review/tips_preview.csv and tips_stats.json

Sample dates are in 2026 so the stockings we have line up with each phase of the year.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scraper"), str(ROOT / "site")]

import boat_launches  # noqa: E402
import rules_match  # noqa: E402
import tips  # noqa: E402
from events import load_events  # noqa: E402

DATES = {"Jan 20 (ice)": date(2026, 1, 20), "Apr 28 (ice-out)": date(2026, 4, 28),
         "May 22 (spring)": date(2026, 5, 22), "Jul 20 (summer)": date(2026, 7, 20),
         "Oct 8 (fall)": date(2026, 10, 8), "Dec 9 (today)": date(2026, 12, 9)}
SHINGLE = 8      # words per shingle
COMMON = 25      # a shingle on more than this many pages counts as boilerplate


def shingles(text: str) -> set:
    w = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(w[i:i + SHINGLE]) for i in range(max(1, len(w) - SHINGLE + 1))}


def main() -> int:
    pages = [p for p in json.loads((ROOT / "site" / "seo" / "pages.json").read_text())["pages"] if p["type"] == "water"]
    events = load_events(ROOT / "data")
    by_row = defaultdict(list)
    for ev in events:
        by_row[(ev["water"], ev["town"])].append(ev)
    # 2025 from the annual report, so January-March 2026 previews know what was stocked the year before
    ren = {(r["history_water"], r["history_town"]): (r["water"], r["town"])
           for r in csv.DictReader((ROOT / "scraper" / "overrides" / "history_renames.csv").open())}
    for r in csv.DictReader((ROOT / "data" / "history" / "stockings.csv").open()):
        if r["year"] == "2025":
            by_row[ren.get((r["water"], r["town"]), (r["water"], r["town"]))].append(r)
    found, _ = rules_match.match(pages)
    launches = {}
    for i, ls in boat_launches.match([p["entity"] for p in pages], boat_launches.load()).items():
        ls = sorted(ls, key=lambda L: ((L.get("S_or_L") or "").lower() != "state", -float(L.get("RIGPARK") or 0)))
        launches[pages[i]["path"]] = "the " + boat_launches.describe(ls[0])["title"].split(" (")[0].lower()
    cards, safety = tips.load_cards(), tips.load_safety()
    by_name = defaultdict(list)  # every IFW listing by name, any town (for unmatched rivers)
    for L in csv.DictReader((ROOT / "data" / "reference" / "special_laws.csv").open()):
        by_name[rules_match.name_key(L["water"])].append(L["regulation"])
    if "--explicit-only" in sys.argv:  # compare: ice tips only where IFW's text says open (A, B)
        tips.SOUTH_GENERAL_LAW = False

    rows, stats = [], {}
    for label, day in DATES.items():
        blocks, sets, ids = {}, Counter(), Counter()
        for p in pages:
            evs = [ev for k in p["entity"]["row_keys"] for ev in by_row[tuple(k)]]
            reg = found.get(p["path"], {}).get("regulation")
            zone = found.get(p["path"], {}).get("zone", "")
            keys = {rules_match.name_key(n) for n in [p["entity"]["name"], *p["entity"].get("report_names", [])]}
            same = [x for k in keys for x in by_name.get(k, [])]
            t = tips.tags(p, evs, reg, launches.get(p["path"]), day, zone, same)
            picked = tips.pick(t, p, cards, safety)
            blocks[p["path"]] = " ".join(x["text"] for x in picked)
            sets[tuple(x["id"] for x in picked)] += 1
            ids.update(x["id"] for x in picked)
            r = t["rules"]
            rows.append({"date": label, "path": p["path"], "name": p["entity"]["name"], "county": p["entity"]["county"],
                         "kind": t["kind"], "size": t["size"] or "", "depth": t["depth"] or "", "cold": int(t["cold"]),
                         "species": ", ".join(tips.SP_WORD.get(s, s) for s in t["species"]), "big_fish": int(t["big_fish"]),
                         "launch": t["launch"] or "", "phase": t["phase"], "fresh": t["fresh"],
                         "rules": "closed" if r["closed"] else "sectioned" if r["sectioned"] else "matched" if r["matched"] else "not matched",
                         "methods_ok": " ".join(sorted(r["methods"])), "ice_open": int(r["ice_open"]),
                         "codes_today": " ".join(sorted(r["codes"])),
                         "cards": " | ".join(x["id"] for x in picked), "tips": "\n".join(x["text"] for x in picked)})
        # repetition: identical blocks, and share of each block's 8-word runs that sit on > COMMON pages
        nonempty = {k: v for k, v in blocks.items() if v}
        dup = Counter(nonempty.values())
        sh = {k: shingles(v) for k, v in nonempty.items()}
        freq = Counter(s for v in sh.values() for s in v)
        boiler = [sum(freq[s] > COMMON for s in v) / len(v) for v in sh.values() if v]
        words = [len(v.split()) for v in nonempty.values()]
        stats[label] = {
            "pages": len(pages), "with_tips": len(nonempty),
            "card_sets": len(sets), "biggest_set_pages": sets.most_common(1)[0][1] if sets else 0,
            "pages_with_exact_twin": sum(n for n in dup.values() if n > 1),
            "biggest_identical_block": max(dup.values(), default=0),
            "avg_words": round(sum(words) / len(words)) if words else 0,
            "boilerplate_share_avg": round(sum(boiler) / len(boiler), 3) if boiler else 0,
            "how_card_pages": sum(1 for r in rows if r["date"] == label and "how" in "".join(
                c["slot"] for c in cards if c["id"] in r["cards"].split(" | "))),
            "ice_tip_pages": sum(1 for r in rows if r["date"] == label and r["kind"] == "still" and r["cards"]
                                 and r["phase"] in ("ice", "freeze_up")),
            "top_cards": ids.most_common(8),
        }
    out = ROOT / "ops" / "review"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "tips_preview.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (out / "tips_stats.json").write_text(json.dumps(stats, indent=1))
    for k, v in stats.items():
        print(k, {x: y for x, y in v.items() if x != "top_cards"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
