"""Check our parsed data against the state's actual PDF, read a second way.

The scraper reads the PDF word by word using column positions. This script
reads it as plain text lines instead, so a parser bug can't hide by checking
itself. It does two things:

  1. Counts the stocking lines in the PDF (lines starting with a date) and
     compares that with the number of rows we parsed.
  2. Confirms every row we parsed appears in the PDF with the same date, water,
     species, fish count and size (about 2 seconds for ~1,800 rows).

Output lists only the rows that didn't match plus this run's new stockings,
so the report-checker agent isn't handed ~1,800 lines to read.

Usage:
  python ops/checks/spot_check.py              # every row
  python ops/checks/spot_check.py --sample 25  # quick: 25 random rows + all new stockings
  python ops/checks/spot_check.py --json

Exit code: 0 = everything matched, 1 = something didn't.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scraper"))
from states import S  # noqa: E402
DATE_LINE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4}) ")



def latest_pdf(raw: Path, run_date: str) -> Path:
    """The newest archived version of a report: <run-date>.pdf, or -v2, -v3 ... if the state reissued it."""
    vs = sorted(raw.glob(f"{run_date}-v*.pdf"), key=lambda q: int(q.stem.rsplit("-v", 1)[1]))
    return vs[-1] if vs else raw / f"{run_date}.pdf"

def pdf_lines(pdf_path: Path) -> list[str]:
    out = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            out += [l.strip() for l in (page.extract_text() or "").splitlines() if DATE_LINE.match(l.strip())]
    return out


def as_pdf_date(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{int(m)}/{int(d)}/{y}"


def as_pdf_size(s: str) -> str:
    f = float(s)
    return str(int(f)) if f == int(f) else str(f)


def found(row: dict, lines: list[str]) -> bool:
    start = as_pdf_date(row["date"]) + " "
    end = f" {row['qty']} {as_pdf_size(row['size_in'])}"
    return any(l.startswith(start) and l.endswith(end) and row["water"] in l and row["species"] in l for l in lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(S.data))
    ap.add_argument("--sample", type=int, default=None, help="check only N random rows (default: every row)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    data = Path(a.data)

    run_date = json.loads((data / "state.json").read_text())["last_run_date"]
    pdf = latest_pdf(data / "raw", run_date)
    if not pdf.exists():
        print(f"Source PDF missing: {pdf}")
        return 1
    lines = pdf_lines(pdf)
    current = list(csv.DictReader((data / "stockings_current.csv").open(newline="")))
    new = json.loads((data / "new_stockings.json").read_text()).get("stockings", [])

    if a.sample is None:
        # Every row once; this run's new stockings are labelled "new". A new stocking
        # missing from the current file is still checked against the PDF.
        key = lambda r: (r.get("date"), r.get("water"), r.get("town"), r.get("species"), str(r.get("qty")))
        new_keys = {key(r) for r in new}
        cur_keys = {key(r) for r in current}
        picks = ([("new" if key(r) in new_keys else "row", r) for r in current]
                 + [("new", r) for r in new if key(r) not in cur_keys])
    else:
        # Same seed for the same report version, so a re-run checks the same rows.
        rng = random.Random(run_date)
        picks = [("new", r) for r in new] + [("sample", r) for r in rng.sample(current, min(a.sample, len(current)))]
    checked = [{"kind": k, "row": f"{r['date']} {r['water']}, {r['town']}, {r['species']} x{r['qty']} @ {r['size_in']}in",
                "found": found(r, lines)} for k, r in picks]

    misses = [c for c in checked if not c["found"]]
    count_ok = len(lines) == len(current)
    # List only what someone needs to read: misses and this run's new stockings.
    shown = [c for c in checked if c["kind"] == "new" or not c["found"]]
    mode = "every row" if a.sample is None else f"sample of {a.sample}"
    result = {"report_run_date": run_date, "pdf_stocking_lines": len(lines), "parsed_rows": len(current),
              "row_count_matches": count_ok, "mode": mode, "checked": len(checked),
              "new_stockings": len(new), "misses": len(misses), "rows": shown}

    if a.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"PDF {pdf.name}: {len(lines)} stocking lines; we parsed {len(current)} rows "
              f"-> {'MATCH' if count_ok else 'MISMATCH'}")
        for c in shown:
            print(f"  [{'ok  ' if c['found'] else 'MISS'}] ({c['kind']}) {c['row']}")
        print(f"\n{len(checked) - len(misses)} of {len(checked)} rows confirmed in the PDF ({mode})")
    return 0 if count_ok and not misses else 1


if __name__ == "__main__":
    sys.exit(main())
