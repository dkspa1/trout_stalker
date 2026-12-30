"""Read the annual stocking reports in data/history/raw/<year>.pdf into one table,
data/history/stockings.csv, for the next-stocking estimates.

The 2010-2025 reports print columns in a different order from today's report, but
their text layer comes out in the same order (date, water, town, species, qty, size),
so the daily scraper's parser (parse.parse_pdf) reads them as-is.

Lines it can't read (mostly species the site doesn't track, like lake whitefish) go to
data/history/unparsed.csv, so nothing is dropped silently. Re-running rebuilds both
files from the PDFs.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HIST = ROOT / "data" / "history"
OUT = HIST / "stockings.csv"
BAD = HIST / "unparsed.csv"
FIELDS = ["year", "county", "water", "town", "species", "date", "qty", "size_in"]

sys.path.insert(0, str(Path(__file__).resolve().parent))
import states  # noqa: E402,F401  (makes this state's fetch.py and parse.py importable)
from parse import parse_pdf, row_to_dict  # noqa: E402


def main() -> int:
    allrows, allbad, problems = [], [], []
    for pdf in sorted((HIST / "raw").glob("*.pdf")):
        year = int(pdf.stem)
        rows, bad = parse_pdf(pdf.read_bytes())
        rows = [{"year": year, **row_to_dict(r)} for r in rows]
        off = [r for r in rows if not r["date"].startswith(str(year))]
        dup = sum(n - 1 for n in Counter(tuple(r[k] for k in FIELDS) for r in rows).values() if n > 1)
        print(f"{year}: {len(rows):5} rows, {len(bad):2} unread, {len(off)} dated outside {year}, {dup} exact repeats, "
              f"{sum(r['qty'] for r in rows):>9,} fish, {len({(r['water'], r['town']) for r in rows})} water/town pairs")
        if len(rows) < 1000:
            problems.append(f"{year}: only {len(rows)} rows")
        if off:
            problems.append(f"{year}: {len(off)} rows dated outside the year")
        allrows += rows
        allbad += [{"year": year, "line": b} for b in bad]
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(allrows)
    with BAD.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["year", "line"])
        w.writeheader()
        w.writerows(allbad)
    print(f"Total {len(allrows):,} rows; {len(allbad)} unread lines -> {BAD.relative_to(ROOT)}")
    print("Unread, by species-ish last words:", Counter(" ".join(b["line"].split()[-4:-2]) for b in allbad).most_common(6))
    print("Problems:", problems or "none")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
