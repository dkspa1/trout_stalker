"""The stocking history as the site should count it.

data/stocking_events.csv is append-only: every distinct row the state's report
has ever shown. When the state corrects the fish SIZE of a stocking it already
listed (e.g. 14 in -> 13 in, same water, town, species, date and count), the
scraper still appends the corrected row (so later runs know it), but also logs
the pair in data/event_corrections.csv. load_events() applies those pairs: the
original row keeps its first-seen time and takes the new size, and the
duplicate row is dropped, so the stocking counts once and never re-alerts.

The state also edits COUNTS, and splits or merges rows (Dec 8, 2026: 135 fish
became 100 + 35; 200 at 14 in became 150 at 14 in + 50 at 13 in). History keeps
every version, so for any stocking (water, town, species, date) the state's report
has listed, load_events() shows its LAST listing (data/stockings_listed.csv)
instead of history's rows.
They keep the stocking's first-seen time, so an edit never looks new and never
re-alerts. Stockings that have aged out of the report come from history.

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


def stocking_key(d: dict) -> tuple:
    """One stocking regardless of count or size: water, town, species, date."""
    from run import town_key
    return (d["water"].strip().upper(), town_key(d["town"]), d["species"], d["date"])


def _history_order(listed: list[dict], hist: list[dict]) -> list[dict]:
    """The listed rows, those history also has first and in history's order (pages stay as they were)."""
    left, first = list(listed), []
    for h in hist:
        i = next((i for i, c in enumerate(left) if c["qty"] == h["qty"] and float(c["size_in"]) == float(h["size_in"])), None)
        if i is not None:
            first.append(left.pop(i))
    return first + left


def apply_current(rows: list[dict], current: list[dict], fallback_seen: str = "") -> list[dict]:
    """History with every stocking the report still lists replaced by the report's rows."""
    if not current:
        return rows
    listed = {stocking_key(r) for r in current}
    seen, run_date = {}, {}
    for r in rows:
        k = stocking_key(r)
        if k in listed and (k not in seen or r["first_seen_utc"] < seen[k]):
            seen[k], run_date[k] = r["first_seen_utc"], r.get("report_run_date", "")
    by_key = {}
    for c in current:  # the report's own row order within a stocking
        k = stocking_key(c)
        by_key.setdefault(k, []).append({**{f: c[f] for f in ("county", "water", "town", "species", "date", "qty", "size_in")},
                                         "first_seen_utc": seen.get(k, fallback_seen), "report_run_date": run_date.get(k, "")})
    out = []
    for r in rows:  # keep history's order: a stocking's rows go where history first had it
        k = stocking_key(r)
        if k not in listed:
            out.append(r)
        elif k in by_key:
            out += _history_order(by_key.pop(k), [h for h in rows if stocking_key(h) == k])
    for k in by_key:  # (only if history lacks a stocking the report lists)
        out += by_key[k]
    return out


LISTED_FIELDS = ["county", "water", "town", "species", "date", "qty", "size_in"]


def update_listed(current: list[dict], data: Path = DATA) -> int:
    """data/stockings_listed.csv: every stocking as the state's report LAST listed it.

    Stockings in this report take the report's rows; ones it no longer lists (e.g.
    after the state starts a new year's report) keep their last listing, so a count
    the state corrected stays corrected after it leaves the report. Written by run.py.
    """
    path = data / "stockings_listed.csv"
    listed = {stocking_key(r) for r in current}
    rows = [r for r in _read(path) if stocking_key(r) not in listed] + [{f: r[f] for f in LISTED_FIELDS} for r in current]
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LISTED_FIELDS)
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def load_history(data: Path = DATA) -> list[dict]:
    """Every stocking row we've recorded, size corrections folded in (no current-report view)."""
    return apply_corrections(_read(data / "stocking_events.csv"), _read(data / "event_corrections.csv"))


def load_events(data: Path = DATA) -> list[dict]:
    import json
    state = data / "state.json"
    fallback = json.loads(state.read_text()).get("last_processed_utc", "") if state.exists() else ""
    listed = _read(data / "stockings_listed.csv") or _read(data / "stockings_current.csv")
    return apply_current(load_history(data), listed, fallback)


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
