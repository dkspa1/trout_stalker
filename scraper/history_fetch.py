"""Download the state's past annual stocking reports (2010 to last year) for the
next-stocking estimates.

Finds the "Historical Stocking Reports" links on IFW's Fish Stocking Report page
(falling back to the known address pattern), and saves each year's PDF to
data/history/raw/<year>.pdf. Years already saved are skipped, so it's safe to re-run.
data/history/sources.csv records where each file came from and its size and hash.

Runs in GitHub Actions (.github/workflows/history.yml); parsing is a separate step.
"""

from __future__ import annotations

import csv
import hashlib
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "history"
RAW = OUT / "raw"
SOURCES = OUT / "sources.csv"
PAGES = [
    "https://www.maine.gov/ifw/fishing-boating/fishing/fish-stocking-report.html",
    "https://www1.maine.gov/ifw/fishing-boating/fishing/fish-stocking-report.html",
]
FALLBACK = "https://www.maine.gov/IFW/docs/{year}fishstockingreport.pdf"
FIRST_YEAR = 2010
HEADERS = {"User-Agent": "stockingreports.com history fetch (+https://stockingreports.com)"}


def links() -> dict[int, str]:
    """Year -> PDF address, from the links labelled with a year on the stocking page."""
    for page in PAGES:
        try:
            r = requests.get(page, headers=HEADERS, timeout=60)
            r.raise_for_status()
        except Exception as ex:
            print(f"Couldn't read {page}: {ex}")
            continue
        out = {}
        for a in BeautifulSoup(r.text, "html.parser").find_all("a", href=True):
            text = a.get_text(" ", strip=True)
            if re.fullmatch(r"20\d\d", text) and a["href"].lower().endswith(".pdf"):
                out[int(text)] = urljoin(page, a["href"])
        if out:
            print(f"Found {len(out)} year links on {page}")
            return out
    return {}


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    this_year = datetime.now(timezone.utc).year
    found = links()
    years = range(FIRST_YEAR, this_year)
    rows = {int(r["year"]): r for r in csv.DictReader(SOURCES.open())} if SOURCES.exists() else {}
    failed = []
    for y in years:
        dest = RAW / f"{y}.pdf"
        if dest.exists() and y in rows:
            print(f"{y}: already saved")
            continue
        for url in [u for u in (found.get(y), FALLBACK.format(year=y)) if u]:
            try:
                r = requests.get(url, headers=HEADERS, timeout=120)
                ok = r.status_code == 200 and r.content[:5] == b"%PDF-"
            except Exception as ex:
                print(f"{y}: {url} failed ({ex})")
                ok = False
            if ok:
                dest.write_bytes(r.content)
                rows[y] = {"year": y, "url": url, "bytes": len(r.content),
                           "sha256": hashlib.sha256(r.content).hexdigest(),
                           "fetched_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
                print(f"{y}: saved {len(r.content):,} bytes from {url}")
                break
            time.sleep(1)
        else:
            failed.append(y)
            print(f"{y}: NOT FOUND")
        time.sleep(1)
    with SOURCES.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["year", "url", "bytes", "sha256", "fetched_utc"])
        w.writeheader()
        w.writerows(rows[y] for y in sorted(rows))
    print(f"Saved {len(rows)} years; missing: {failed or 'none'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
