"""Match IFW's special fishing laws (data/reference/special_laws.csv) to our water pages.

A listing shows on a page only when we're sure it's the same water:
  - same name once abbreviations and word order are evened out (P = POND, L = LAKE, R = RIVER, B = BROOK,
    "ADAMS P (ROCK HAVEN)" = "ADAMS (ROCK HAVEN) POND"), and
  - one of the page's towns is one of the listing's towns, and
  - exactly one listing fits (rivers are listed in sections; if more than one section fits, we don't guess).
Daniel-approved extra matches (or "none") live in scraper/overrides/rule_matches.csv.
Everything uncertain is written to ops/review/rules_review.csv for review; those pages show the "couldn't match" note.

    python scraper/rules_match.py          # summary + writes ops/review/rules_review.csv
"""
import csv
import sys
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAWS = ROOT / "data" / "reference" / "special_laws.csv"
OVERRIDES = ROOT / "scraper" / "overrides" / "rule_matches.csv"
REVIEW = ROOT / "ops" / "review" / "rules_review.csv"
WORDS = {"P": "POND", "PD": "POND", "L": "LAKE", "LK": "LAKE", "R": "RIVER", "B": "BROOK", "BK": "BROOK", "STR": "STREAM",
         "S": "STREAM", "STRM": "STREAM", "MT": "MOUNTAIN", "MTN": "MOUNTAIN", "N": "NORTH", "SO": "SOUTH", "E": "EAST",
         "W": "WEST", "BR": "BRANCH", "TRIB": "TRIBUTARY", "ST": "SAINT", "LT": "LITTLE", "LTL": "LITTLE"}


def name_key(s: str) -> tuple:
    """Words of a water name, abbreviations expanded, order and punctuation ignored."""
    s = re.sub(r"[’'.]", "", s.upper())
    words = re.sub(r"[^A-Z0-9#]+", " ", s).split()
    return tuple(sorted(WORDS.get(w, w) for w in words))


def town_key(s: str) -> str:
    s = re.sub(r"[’'.]", "", s.upper())
    s = re.sub(r"\bTOWNSHIP\b", "TWP", s)
    s = re.sub(r"\bPLANTATION\b", "PLT", s)
    s = re.sub(r"\bT (\d)", r"T\1", s)  # "T 28 MD" = "T28 MD"
    s = re.sub(r"\s+&\s+", " ", s)  # "TAUNTON & RAYNHAM" is a name; only "T1&2" is a range
    return " ".join(w for w in re.sub(r"[^A-Z0-9&]+", " ", s).split() if w != "AND")


def expand(t: str) -> set:
    """Township ranges IFW writes as one: "T1&2 R11 WELS" -> {"T1 R11 WELS", "T2 R11 WELS"}; "TA&B R10" -> {"TA R10", "TB R10"}."""
    m = re.match(r"^T(\w+?)((?:&\w+)*) R(\d+)((?:&\d+)*)(.*)$", t)
    if not m:
        n = re.match(r"^T(\d+)((?:&\d+)+)( .*)$", t)  # "T5&6 ND BPP"
        if n:
            return {f"T{x}{n.group(3)}" for x in [n.group(1)] + [y for y in n.group(2).split("&") if y]}
        return {t.replace("&", " ")}
    ts = [m.group(1)] + [x for x in m.group(2).split("&") if x]
    rs = [m.group(3)] + [x for x in m.group(4).split("&") if x]
    return {f"T{a} R{b}{m.group(5)}" for a in ts for b in rs}


def towns_of(listing: dict) -> set:
    out = set()
    for t in listing["towns"].split(","):
        if not t.strip():
            continue
        out |= expand(town_key(t))
        if re.search(r"\sand\s", t, re.I):  # "Wilton and Temple" names two towns ("Taunton and Raynham Academy Grant" is one)
            for part in re.split(r"\sand\s", t, flags=re.I):
                out |= expand(town_key(part))
    return out


def same_town(a: str, b: str) -> bool:
    # the stocking report cuts long town names short ("ROCKWOOD STRIP T1 R")
    if a == b or (len(a) >= 10 and b.startswith(a)) or (len(b) >= 10 and a.startswith(b)):
        return True
    # unnamed townships: "T1 R11" (IFW) = "T1 R11 WELS" (report), same township and range
    ta, tb = re.match(r"^(T\w+ R\d+)\b", a), re.match(r"^(T\w+ R\d+)\b", b)
    return bool(ta and tb and ta.group(1) == tb.group(1))


def load_laws() -> list[dict]:
    return list(csv.DictReader(LAWS.open())) if LAWS.exists() else []


def overrides() -> dict:
    """page path -> IFW listing key ('WATER|towns') or 'none'."""
    if not OVERRIDES.exists():
        return {}
    return {r["path"]: r["listing"] for r in csv.DictReader(OVERRIDES.open())}


def listing_key(r: dict) -> str:
    return f'{r["water"]}|{r["towns"]}'


def match(pages: list[dict], laws: list[dict] | None = None) -> tuple[dict, list[dict]]:
    """-> (page path -> listing row, review rows for pages with a near miss)."""
    laws = load_laws() if laws is None else laws
    by_name = defaultdict(list)
    for r in laws:
        by_name[name_key(r["water"])].append(r)
    by_key = {listing_key(r): r for r in laws}
    ov = overrides()
    found, review = {}, []
    for p in pages:
        if p["type"] != "water":
            continue
        path, ent = p["path"], p["entity"]
        if ov.get(path) == "none":
            continue
        if path in ov:
            if ov[path] in by_key:
                found[path] = by_key[ov[path]]
                continue
            print(f"rule_matches.csv: {path} points at '{ov[path]}', which IFW no longer lists; matching it normally", file=sys.stderr)
        names = {name_key(w) for w, _ in ent["row_keys"]}
        ptowns = {town_key(t) for _, t in ent["row_keys"]} | {town_key(t) for t in ent.get("towns", [])}
        cands = [r for n in names for r in by_name.get(n, [])]
        fit = [r for r in cands if any(same_town(a, b) for a in ptowns for b in towns_of(r))]
        uniq = {listing_key(r): r for r in fit}
        if len(uniq) == 1:
            found[path] = next(iter(uniq.values()))
        elif cands:
            review.append({"path": path, "page_name": ent["name"], "page_towns": "; ".join(sorted(ptowns)),
                           "why": "several IFW sections fit" if len(uniq) > 1 else "same name, different town",
                           "candidates": " || ".join(listing_key(r) for r in (list(uniq.values()) or cands)[:4])})
    return found, review


def rules_lines(reg: str) -> dict:
    """Split IFW's text into lines for display, keeping IFW's exact words.
    'ABBIE POND, Bowmantown Twp (North Zone). General fishing laws apply, except: CI (Closed to ice fishing). FFO (Fly fishing only).'
    -> {'lead': 'General fishing laws apply, except:', 'lines': ['CI (Closed to ice fishing)', 'FFO (Fly fishing only)'], 'codes': {...}}"""
    text = reg
    m = re.match(r"^[^()]*?\((North|South) Zone\)\.\s*", text)  # drop the repeated "NAME, Town (Zone)." heading
    if m:
        text = text[m.end():]
    lead = ""
    m = re.match(r"^(General fishing laws apply, except:)\s*", text)
    if m:
        lead, text = m.group(1), text[m.end():]
    # split at ". " only where the next piece starts a new code or a new heading; never inside brackets
    parts, depth, cur = [], 0, ""
    for i, ch in enumerate(text):
        depth += ch in "([" ; depth -= ch in ")]"
        cur += ch
        nxt = text[i + 1:i + 40]
        # break only where IFW ends a sentence; a comma can tie a rule to a date ("From October 1 - November 30:
        # ALO (...), S-7 (...)"), so splitting there would make a seasonal rule look year-round
        if depth == 0 and ch == "." and re.match(r"\s+(?:[A-Z]{1,3}(?:-\d+)?\s*\(|S-\d+|Ice Fishing:|Open Water Fishing:|From |Open to |Closed to |Minimum |Daily |Catch |All |Fishing )", nxt):
            parts.append(cur.strip().rstrip(".,").strip())
            cur = ""
    if cur.strip():
        parts.append(cur.strip().rstrip(".").strip())
    codes = set(re.findall(r"(?<![A-Z-])(ALO|FFO|CI|CO|S-\d+|[ABCDEF])(?=\s*\()", text))
    return {"lead": lead, "lines": [x for x in parts if x], "codes": sorted(codes)}


CODES = ROOT / "data" / "reference" / "special_law_codes.csv"


def code_defs() -> dict:
    return {r["code"]: r["definition"] for r in csv.DictReader(CODES.open())} if CODES.exists() else {}


def bare_codes(reg: str) -> list[str]:
    """Codes a listing uses without spelling them out ("except: A. S-8 (...)" -> ["A"])."""
    found = re.findall(r"(?:^|[:.,]\s)((?:ALO|FFO|CI|CO|[A-F]|S-\d{1,2}))(?=[.,]|\s*$)", reg)
    return list(dict.fromkeys(found))


def main() -> int:
    pages = json.loads((ROOT / "site" / "seo" / "pages.json").read_text())["pages"]
    found, review = match(pages)
    waters = [p for p in pages if p["type"] == "water"]
    with REVIEW.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["path", "page_name", "page_towns", "why", "candidates"])
        w.writeheader()
        w.writerows(review)
    print(f"{len(waters)} water pages: {len(found)} matched to an IFW listing, {len(review)} near misses for review "
          f"(ops/review/rules_review.csv), {len(waters) - len(found) - len(review)} not on IFW's special-laws list under any matching name.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
