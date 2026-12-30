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
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import states  # noqa: E402,F401  (makes this state's fetch.py and parse.py importable)
from fetch import HEADERS, HOSTS  # same browser-like headers and maine.gov hostnames as the daily scraper  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "history"
RAW = OUT / "raw"
SOURCES = OUT / "sources.csv"
LOG = OUT / "fetch_log.json"  # every attempt and its result (Actions logs aren't public)
PAGES = [f"https://{h}/ifw/fishing-boating/fishing/fish-stocking-report.html" for h in HOSTS]
# The file name changed over the years: 2010-16 "2015fishstockingreport.pdf", 2018-24
# "2019 Annual Fish Stocking Report.pdf", 2025 "2025 stocking report.pdf".
NAMES = ["{year}fishstockingreport.pdf", "{year}%20Annual%20Fish%20Stocking%20Report.pdf",
         "{year}%20stocking%20report.pdf", "{year}%20Fish%20Stocking%20Report.pdf", "{year}stockingreport.pdf"]
FALLBACKS = [f"https://{h}{d}{n}" for n in NAMES for d in ("/IFW/docs/", "/ifw/docs/") for h in HOSTS]
FIRST_YEAR = 2010
attempts: list[dict] = []


def links() -> dict[int, str]:
    """Year -> PDF address, from the links labelled with a year on the stocking page."""
    for page in PAGES:
        try:
            r = requests.get(page, headers=HEADERS, timeout=60)
            attempts.append({"url": page, "status": r.status_code})
            r.raise_for_status()
        except Exception as ex:
            attempts.append({"url": page, "error": str(ex)[:200]})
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
        urls = [found[y]] if y in found else []
        urls += [u.format(year=y) for u in FALLBACKS]
        for url in dict.fromkeys(urls):
            try:
                r = requests.get(url, headers=HEADERS, timeout=120)
                ok = r.status_code == 200 and r.content[:5] == b"%PDF-"
                attempts.append({"year": y, "url": url, "status": r.status_code, "pdf": ok, "bytes": len(r.content)})
            except Exception as ex:
                attempts.append({"year": y, "url": url, "error": str(ex)[:200]})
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
    LOG.write_text(json.dumps({"run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                               "year_links_found": {str(k): v for k, v in sorted(found.items())},
                               "missing": failed, "attempts": attempts}, indent=1) + "\n")
    print(f"Saved {len(rows)} years; missing: {failed or 'none'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
