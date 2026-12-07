"""The stocking history as the site should count it.

data/stocking_events.csv is append-only: every distinct row the state's report
has ever shown. When the state corrects the fish SIZE of a stocking it already
listed (e.g. 14 in -> 13 in, same water, town, species, date and count), the
scraper still appends the corrected row (so later runs know it), but also logs
the pair in data/event_corrections.csv. load_events() applies those pairs: the
original row keeps its first-seen time and takes the new size, and the
duplicate row is dropped, so the stocking counts once and never re-alerts.

Count-only corrections need none of this: run.event_key ignores the count.

Everything that counts or shows stockings reads history through load_events().
Only run.py (which writes history) and check_run.py (which checks the raw
file) read stocking_events.csv directly.
"""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
CORRECTION_FIELDS = ["county", "water", "town", "species", "date", "qty",
                     "old_size_in", "new_size_in", "first_seen_utc", "report_run_date"]


def _read(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open(newline=""))) if p.exists() else []


def _same(e: dict, c: dict) -> bool:
    """Same stocking apart from size (town spelling may shift, see run.town_key)."""
    from run import town_key
    return (e["water"].strip().upper() == c["water"].strip().upper() and town_key(e["town"]) == town_key(c["town"])
            and e["species"] == c["species"] and e["date"] == c["date"] and int(e["qty"]) == int(c["qty"]))


def apply_corrections(raw: list[dict], corrections: list[dict]) -> list[dict]:
    """History with each logged size correction folded into the original row."""
    rows = [dict(r) for r in raw]
    for c in sorted(corrections, key=lambda c: c["first_seen_utc"]):
        new = next((i for i, e in enumerate(rows) if _same(e, c) and e["first_seen_utc"] == c["first_seen_utc"]
                    and float(e["size_in"]) == float(c["new_size_in"])), None)
        old = next((i for i, e in enumerate(rows) if _same(e, c) and e["first_seen_utc"] < c["first_seen_utc"]
                    and float(e["size_in"]) == float(c["old_size_in"])), None)
        if new is None or old is None:
            continue  # nothing to fold (check_site's source_tie would show any resulting gap)
        rows[old].setdefault("size_in_first", rows[old]["size_in"])
        rows[old]["size_in"] = rows[new]["size_in"]
        del rows[new]
    return rows


def load_events(data: Path = DATA) -> list[dict]:
    return apply_corrections(_read(data / "stocking_events.csv"), _read(data / "event_corrections.csv"))


def find_corrections(history: list[dict], current: list[dict], new_rows: list[dict]) -> list[dict]:
    """Which of this run's new rows are size corrections of a stocking already in history.

    history: load_events() before this run. current: every row of the report now.
    A new row is a correction when an existing stocking with the same water, town,
    species, date and count has dropped out of the report (its size no longer
    appears there). Each existing stocking pairs with at most one new row.
    """
    from run import event_key
    in_report = Counter(event_key(r) for r in current)
    gone = []
    for e in history:
        k = event_key(e)
        if in_report[k] > 0:
            in_report[k] -= 1
        else:
            gone.append(e)
    pairs = []
    for d in new_rows:
        i = next((i for i, e in enumerate(gone) if _same(e, d) and float(e["size_in"]) != float(d["size_in"])), None)
        if i is not None:
            pairs.append((gone.pop(i), d))
    return pairs


def backfill(first_seen_utc: str, data: Path = DATA) -> int:
    """Log size corrections for a run that happened before run.py looked for them.

    Replays that run: its rows are the ones first seen at `first_seen_utc`; history
    is everything seen before; the report is the current one (so run this before the
    state posts another version). Used once, for the Dec 7, 2026 17:04Z run.
    """
    import sys
    from run import ROW_FIELDS
    raw = _read(data / "stocking_events.csv")
    logged = {(c["first_seen_utc"], c["water"], c["date"], c["qty"]) for c in _read(data / "event_corrections.csv")}
    before = apply_corrections([r for r in raw if r["first_seen_utc"] < first_seen_utc], _read(data / "event_corrections.csv"))
    new = [{k: r[k] for k in ROW_FIELDS} for r in raw if r["first_seen_utc"] == first_seen_utc]
    run_date = next((r["report_run_date"] for r in raw if r["first_seen_utc"] == first_seen_utc), "")
    pairs = [(o, d) for o, d in find_corrections(before, _read(data / "stockings_current.csv"), new)
             if (first_seen_utc, d["water"], d["date"], d["qty"]) not in logged]
    path = data / "event_corrections.csv"
    new_file = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CORRECTION_FIELDS)
        if new_file:
            w.writeheader()
        for o, d in pairs:
            w.writerow({**{k: d[k] for k in ("county", "water", "town", "species", "date", "qty")},
                        "old_size_in": o["size_in"], "new_size_in": d["size_in"],
                        "first_seen_utc": first_seen_utc, "report_run_date": run_date})
    print(f"{len(pairs)} size corrections logged for the {first_seen_utc} run", file=sys.stderr)
    return 0


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", metavar="FIRST_SEEN_UTC", required=True)
    raise SystemExit(backfill(ap.parse_args().backfill))
