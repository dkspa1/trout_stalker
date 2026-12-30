"""IFW's special fishing laws (one row per listed water), for the "Fishing rules" box on water pages.

Downloads the state's searchable special-laws page, keeps the raw HTML (the source of truth) in
data/reference/raw/special_laws.html and writes data/reference/special_laws.csv:
water, zone, county, towns, regulation (IFW's exact words), fall (fall fishing yes/no), fetched.
The site shows the regulation text word for word, never reworded (CLAUDE.md, Hard rules).
Run by .github/workflows/special-laws.yml (weekly on main); safe to re-run.
"""
import csv
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import states  # noqa: E402,F401  (makes this state's fetch.py and parse.py importable)
import fetch  # noqa: E402  (browser-like headers the state's site accepts)

ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.maine.gov/ifw/fishing-boating/fishing/laws-rules/special-laws.html"
RAW = ROOT / "data" / "reference" / "raw" / "special_laws.html"
OUT = ROOT / "data" / "reference" / "special_laws.csv"
CODES = ROOT / "data" / "reference" / "special_law_codes.csv"  # IFW's own definitions of A, B, CI, S-9 ...
CODE_RE = r"(?:ALO|FFO|CI|CO|[A-F]|S-\d{1,2})"
COLS = {"water name": "water", "zone": "zone", "county": "county", "town(s)": "towns",
        "special regulation": "regulation", "fall fishing": "fall"}


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for table in soup.find_all("table"):
        head = table.find("thead") or table  # the heading row is repeated at the bottom; use the top one
        heads = [th.get_text("", strip=True).lower().rstrip("*").strip() for th in head.find("tr").find_all("th")]
        if "water name" not in heads:
            continue
        keys = [COLS.get(h, h) for h in heads]
        for tr in table.find_all("tr"):
            cells = tr.find_all("td")
            if len(cells) != len(keys):
                continue
            # join nested tags without adding spaces ("A (Open ..." not "A ( Open ..."), then tidy whitespace
            rows.append({k: " ".join(c.get_text("").split()) for k, c in zip(keys, cells)})
    return rows


def parse_codes(html: str) -> dict:
    """IFW's code definitions from the same page ("S-9: Open to fishing only for persons under 16 ..."), word for word."""
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table")
    codes = {}
    for el in soup.find_all(["p", "li", "dt", "dd", "td"]):
        if table is not None and el.find_parent("table") is table:
            continue
        t = " ".join(el.get_text("").split())
        for m in re.finditer(rf"(?:^|\s)({CODE_RE}):\s*(.+?)(?=\s{CODE_RE}:|$)", t):
            codes.setdefault(m.group(1), m.group(2).strip())
    return codes


def main() -> int:
    r = requests.get(URL, headers=fetch.HEADERS, timeout=120)
    r.raise_for_status()
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_text(r.text)
    rows = parse(r.text)
    print(f"Saved raw page ({len(r.text) // 1024} KB); parsed {len(rows)} rows")
    if len(rows) < 200:
        print("Too few rows parsed; keeping the old CSV. Check the raw page's layout.", file=sys.stderr)
        return 0
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["water", "zone", "county", "towns", "regulation", "fall", "fetched"], extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({**row, "fetched": now})
    print(f"Wrote {OUT.relative_to(ROOT)}")
    codes = parse_codes(r.text)
    if len(codes) >= 15:
        with CODES.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["code", "definition", "fetched"])
            for k, v in codes.items():
                w.writerow([k, v, now])
        print(f"Wrote {len(codes)} code definitions to {CODES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
