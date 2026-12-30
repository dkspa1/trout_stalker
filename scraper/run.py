"""Daily job: fetch the freshest report, parse it, and record new stockings.

Outputs (all under data/):
  state.json              last report processed (run date, host, pages)
  fetch_log.json          what each maine.gov hostname returned this run
  stockings_current.csv   every row in the current report
  stocking_events.csv     cumulative history; rows are only ever added
  new_stockings.json      stockings first seen on this run (feeds the alerts)
  unparsed_lines.txt      lines the parser couldn't read (should stay empty)
  raw/<run-date>.pdf      archive of every report version we processed (-v2, -v3 if reissued)

Exit code 1 means something needs a human look (no usable copy, or the
parse looks broken). Nothing downstream is updated in that case.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

from states import S  # first: it makes this state's fetch.py and parse.py importable
from fetch import fetch_all, freshest
from parse import Row, parse_pdf, row_to_dict
from events import CORRECTION_FIELDS, find_corrections, load_history, stocking_key, update_listed

ROOT = Path(__file__).resolve().parent.parent
DATA = S.data
STATE = DATA / "state.json"
EVENTS = DATA / "stocking_events.csv"
CURRENT = DATA / "stockings_current.csv"
NEW = DATA / "new_stockings.json"
CORRECTIONS = DATA / "event_corrections.csv"
FETCH_LOG = DATA / "fetch_log.json"
UNPARSED = DATA / "unparsed_lines.txt"
RAW = DATA / "raw"
VERSIONS = DATA / "report_versions.csv"
VERSION_FIELDS = ["run_date", "first_seen_utc", "host", "pages", "rows", "new_stockings", "latest_stocking_date", "sha256"]

ROW_FIELDS = ["county", "water", "town", "species", "date", "qty", "size_in"]
EVENT_FIELDS = ROW_FIELDS + ["first_seen_utc", "report_run_date"]


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, default=str) + "\n")


def town_key(town: str) -> str:
    """Stable version of a town name. The state's PDF truncates long names and
    the truncation shifts between versions ("RICHARDSONTOWN TW" became
    "RICHARDSONTOWN TWP"), which must not look like a new stocking."""
    t = re.sub(r"\s+(TWP?|T|PLT?|PLANTATION|TOWNSHIP)$", "", town.strip().upper())
    return t[:14]


def event_key(d: dict) -> tuple:
    # Same water/town/species/date/size = same stocking, even if the state
    # later corrects the fish count or the town spelling. Corrections must
    # not trigger re-alerts.
    return (d["water"].strip().upper(), town_key(d["town"]), d["species"], d["date"], float(d["size_in"]))


def main() -> int:
    DATA.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(exist_ok=True)
    state = load_json(STATE, {})
    checked = now_utc()

    copies = fetch_all()
    best = freshest(copies)
    log = {
        "checked_utc": checked,
        "chosen_host": best.host if best else None,
        "hosts": [c.summary() for c in copies],
    }

    # Keep a text sample of the first two pages so layout changes are easy to diagnose.
    sample = next((c for c in copies if c.ok), None)
    if sample:
        import io
        import pdfplumber

        (DATA / "debug").mkdir(exist_ok=True)
        with pdfplumber.open(io.BytesIO(sample.content)) as pdf:
            text = "\n\n=== PAGE BREAK ===\n\n".join((p.extract_text() or "") for p in pdf.pages[:2])
        (DATA / "debug" / "first_pages.txt").write_text(text)

    if best is None:
        log["result"] = "FAILED: no hostname returned a readable report"
        write_json(FETCH_LOG, log)
        print(log["result"])
        return 1

    last_run = state.get("last_run_date")
    if last_run and best.run_date < date.fromisoformat(last_run):
        log["result"] = (
            f"SKIPPED: freshest copy ({best.run_date}) is older than the one "
            f"already processed ({last_run})"
        )
        write_json(FETCH_LOG, log)
        print(log["result"])
        return 0

    # Archive this report version before parsing, so a parse failure can be
    # debugged against the exact file.
    # The state sometimes reissues a report under the same run date (Dec 8, 2026):
    # later versions go in <run-date>-v2.pdf, -v3.pdf ... (see latest_pdf).
    archive = RAW / f"{best.run_date.isoformat()}.pdf"
    n = 1
    while archive.exists() and archive.read_bytes() != best.content:
        n += 1
        archive = RAW / f"{best.run_date.isoformat()}-v{n}.pdf"
    if not archive.exists():
        archive.write_bytes(best.content)

    rows, unparsed = parse_pdf(best.content)
    UNPARSED.write_text("\n".join(unparsed) + ("\n" if unparsed else ""))

    # Sanity check: a sudden collapse in row count within the same year means
    # the layout changed and the parser is wrong. Don't overwrite good data.
    prev_rows = state.get("last_row_count", 0)
    same_year = last_run and best.run_date.year == date.fromisoformat(last_run).year
    if not rows or (same_year and prev_rows and len(rows) < 0.5 * prev_rows):
        log["result"] = (
            f"FAILED: parsed {len(rows)} rows (previous run had {prev_rows}); "
            "the PDF layout may have changed"
        )
        write_json(FETCH_LOG, log)
        print(log["result"])
        return 1

    # Current snapshot.
    with CURRENT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ROW_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(row_to_dict(r))

    # Diff against history.
    baseline = not EVENTS.exists()
    known: Counter = Counter()
    if not baseline:
        with EVENTS.open(newline="") as f:
            for d in csv.DictReader(f):
                known[event_key(d)] += 1

    current_counts: Counter = Counter()
    new_rows: list[dict] = []
    for r in rows:
        d = row_to_dict(r)
        k = event_key(d)
        current_counts[k] += 1
        if current_counts[k] > known[k]:
            new_rows.append(d)

    # A row whose only change is the fish size is the state correcting a stocking
    # we already have, not a new one: log it (events.load_events folds it into the
    # original row) and don't alert on it.
    pairs = [] if baseline else find_corrections(load_history(), [row_to_dict(r) for r in rows], new_rows)
    corrected = {id(d) for _, d in pairs}
    if pairs:
        new_file = not CORRECTIONS.exists()
        with CORRECTIONS.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CORRECTION_FIELDS)
            if new_file:
                w.writeheader()
            for old, d in pairs:
                w.writerow({**{k: d[k] for k in ("county", "water", "town", "species", "date", "qty")},
                            "old_size_in": old["size_in"], "new_size_in": d["size_in"],
                            "first_seen_utc": checked, "report_run_date": best.run_date.isoformat()})
        for old, d in pairs:
            print(f"Size correction: {d['water']}, {d['town']} {d['species']} {d['date']} x{d['qty']}: "
                  f"{old['size_in']} -> {d['size_in']} in")
    # Also not new: a row for a stocking (water, town, species, date) we already had,
    # i.e. the state edited its count or split it into two rows. History records it;
    # the site shows the report's current numbers (events.load_events); no alert.
    if not baseline:
        with EVENTS.open(newline="") as f:
            had = {stocking_key(d) for d in csv.DictReader(f)}
        for d in new_rows:
            if id(d) not in corrected and stocking_key(d) in had:
                corrected.add(id(d))
                print(f"Edited stocking (no alert): {d['water']}, {d['town']} {d['species']} {d['date']} x{d['qty']} at {d['size_in']} in")
    truly_new = [d for d in new_rows if id(d) not in corrected]

    write_header = baseline
    with EVENTS.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=EVENT_FIELDS)
        if write_header:
            w.writeheader()
        for d in new_rows:
            w.writerow({**d, "first_seen_utc": checked, "report_run_date": best.run_date.isoformat()})

    update_listed([row_to_dict(r) for r in rows])

    # The very first run loads history; it shouldn't alert on all of it.
    alerts = [] if baseline else truly_new
    write_json(
        NEW,
        {
            "checked_utc": checked,
            "report_run_date": best.run_date.isoformat(),
            "baseline_load": baseline,
            "count": len(alerts),
            "stockings": sorted(alerts, key=lambda d: (d["date"], d["county"], d["water"])),
        },
    )

    # Log each distinct version of the report the first time we see it, to
    # measure how often the state really updates it.
    sha = hashlib.sha256(best.content).hexdigest()
    seen = {r["sha256"] for r in csv.DictReader(VERSIONS.open())} if VERSIONS.exists() else set()
    if sha not in seen:
        new_file = not VERSIONS.exists()
        with VERSIONS.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=VERSION_FIELDS)
            if new_file:
                w.writeheader()
            w.writerow({
                "run_date": best.run_date.isoformat(), "first_seen_utc": checked, "host": best.host,
                "pages": best.pages, "rows": len(rows), "new_stockings": len(truly_new),
                "latest_stocking_date": max(r.date for r in rows), "sha256": sha,
            })

    state.update(
        {
            "last_run_date": best.run_date.isoformat(),
            "last_host": best.host,
            "last_pages": best.pages,
            "last_row_count": len(rows),
            "last_processed_utc": checked,
        }
    )
    write_json(STATE, state)

    log["result"] = (
        f"OK: report run {best.run_date} from {best.host}, {len(rows)} rows, "
        f"{len(truly_new)} new ({'baseline load' if baseline else 'will alert'}), {len(pairs)} size corrections, "
        f"{len(unparsed)} unparsed lines"
    )
    write_json(FETCH_LOG, log)
    print(log["result"])
    for c in copies:
        print("  ", c.summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
