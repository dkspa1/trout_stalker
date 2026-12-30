"""Research: how often does IFW actually update the stocking report?

Lists every copy of the report saved by the Internet Archive (Wayback Machine),
downloads each distinct version, and records the run date printed in its footer
plus the stockings it contains. Comparing consecutive versions shows how often
the report changes and how long a stocking takes to show up in it.

Output: data/research/report_versions_wayback.csv
        data/research/wayback_rows.json.gz  (stockings per version, for lag analysis)
"""

from __future__ import annotations

import csv
import gzip
import json
import sys
import time
from pathlib import Path

import requests

import states  # noqa: E402,F401  (makes this state's fetch.py and parse.py importable)
from fetch import read_footer
from parse import parse_pdf

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "research"
UA = {"User-Agent": "trout_stalker research (github.com/dkspa1/trout_stalker)"}
URLS = [
    "maine.gov/ifw/docs/current_stocking_report.pdf",
    "www1.maine.gov/ifw/docs/current_stocking_report.pdf",
    "www11.maine.gov/ifw/docs/current_stocking_report.pdf",
    "www3.maine.gov/ifw/docs/current_stocking_report.pdf",
    "maine.gov/ifw/fishing/reports/stocking/currentseason/current_stocking_report.pdf",
    "maine.gov/IFW/docs/current_stocking_report.pdf",
]
MAX_DOWNLOADS = 400


def get(url, **kw):
    for attempt in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=90, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (404, 403):
                return None
        except Exception:
            pass
        time.sleep(5 * (attempt + 1))
    return None


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    snaps = {}
    for u in URLS:
        r = get(
            "https://web.archive.org/cdx/search/cdx",
            params={"url": u, "output": "json", "fl": "timestamp,original,digest,statuscode", "filter": "statuscode:200"},
        )
        if not r or not r.text.strip():
            print(f"cdx {u}: nothing")
            continue
        rows = r.json()[1:]
        print(f"cdx {u}: {len(rows)} captures")
        for ts, orig, digest, _ in rows:
            snaps.setdefault(digest, (ts, orig))  # first capture of each distinct file
        time.sleep(1)

    ordered = sorted(snaps.items(), key=lambda kv: kv[1][0])
    print(f"{len(ordered)} distinct versions")
    out, rows_by_version = [], {}
    for digest, (ts, orig) in ordered[:MAX_DOWNLOADS]:
        r = get(f"https://web.archive.org/web/{ts}id_/{orig}")
        rec = {"capture_ts": ts, "url": orig, "digest": digest, "run_date": "", "pages": "", "rows": "", "min_stock_date": "", "max_stock_date": "", "error": ""}
        if r is None or not r.content.startswith(b"%PDF"):
            rec["error"] = "download failed"
        else:
            try:
                run, pages = read_footer(r.content)
                rec["run_date"] = run.isoformat() if run else ""
                rec["pages"] = pages
                parsed, _ = parse_pdf(r.content)
                rec["rows"] = len(parsed)
                if parsed:
                    ds = [p.date for p in parsed]
                    rec["min_stock_date"], rec["max_stock_date"] = min(ds), max(ds)
                    key = rec["run_date"] or ts
                    rows_by_version[key] = sorted({f"{p.water}|{p.town[:14]}|{p.species}|{p.date}|{p.size_in}" for p in parsed})
            except Exception as e:
                rec["error"] = f"{type(e).__name__}: {e}"[:200]
        out.append(rec)
        print(ts, rec["run_date"], rec["rows"], rec["max_stock_date"], rec["error"])
        time.sleep(1.5)

    with (OUT / "report_versions_wayback.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()) if out else ["capture_ts"])
        w.writeheader()
        w.writerows(out)
    with gzip.open(OUT / "wayback_rows.json.gz", "wt") as f:
        json.dump(rows_by_version, f)
    print(f"done: {len(out)} versions, {sum(1 for o in out if o['run_date'])} with run dates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
