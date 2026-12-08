"""Test how history follows the state's edits (scraper/events.py, scraper/alerts.py).

Replays the Dec 8, 2026 reissue in a temp folder: the state changed a count
(40 -> 20), split a stocking (135 -> 100 + 35) and split one across two sizes
(200 at 14 in -> 150 at 14 in + 50 at 13 in). The site must show the state's
numbers, keep showing them after the stockings leave the report, keep each
stocking's first-seen time, and never alert on the edits.

  python ops/checks/test_events.py      (exit 0 = all pass)
"""
from __future__ import annotations

import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scraper"))
import events  # noqa: E402

ROW = ["county", "water", "town", "species", "date", "qty", "size_in"]
EV = ROW + ["first_seen_utc", "report_run_date"]
T1, T2 = "2026-12-01T16:00:00Z", "2026-12-08T23:09:00Z"


def r(water, qty, size, date="2026-11-12", species="BROOK TROUT"):
    return {"county": "Kennebec", "water": water, "town": "MONMOUTH", "species": species, "date": date, "qty": str(qty), "size_in": str(size)}


def write(path, fields, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def total(rows, water):
    return sum(int(x["qty"]) for x in rows if x["water"] == water)


def main() -> int:
    fails = []

    def check(name, ok):
        print(f"[{'ok  ' if ok else 'FAIL'}] {name}")
        if not ok:
            fails.append(name)

    before = [r("COCH P", 135, 18), r("PENN L", 40, 17), r("SACO R", 200, 14), r("OLD P", 500, 10, date="2026-04-01")]
    after = [r("COCH P", 100, 18), r("COCH P", 35, 18), r("PENN L", 20, 17), r("SACO R", 150, 14), r("SACO R", 50, 13),
             r("NEW P", 75, 12, date="2026-12-07")]
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        # history as run.py leaves it: first run's rows, then the reissue's new-looking rows
        hist = [{**x, "first_seen_utc": T1, "report_run_date": "2026-12-01"} for x in before]
        hist += [{**x, "first_seen_utc": T2, "report_run_date": "2026-12-08"} for x in (after[1], after[4], after[5])]
        write(d / "stocking_events.csv", EV, hist)
        write(d / "stockings_current.csv", ROW, after)
        events.update_listed(after, d)

        ev = events.load_events(d)
        check("count edit shows the state's number (40 -> 20)", total(ev, "PENN L") == 20)
        check("split shows the state's rows (135 -> 100 + 35)", total(ev, "COCH P") == 135 and sum(x["water"] == "COCH P" for x in ev) == 2)
        check("size split shows the state's rows (200 -> 150 + 50)", total(ev, "SACO R") == 200)
        check("edited rows keep the first-seen time", all(x["first_seen_utc"] == T1 for x in ev if x["water"] in ("COCH P", "PENN L", "SACO R")))
        check("a real new stocking keeps its own time", [x["first_seen_utc"] for x in ev if x["water"] == "NEW P"] == [T2])
        check("stockings no longer in the report come from history", total(ev, "OLD P") == 500)

        # the state starts a new year's report: last year's corrected numbers must stick
        jan = [r("JAN P", 10, 8, date="2027-01-05")]
        write(d / "stockings_current.csv", ROW, jan)
        events.update_listed(jan, d)
        ev = events.load_events(d)
        check("corrected counts stick after leaving the report", total(ev, "COCH P") == 135 and total(ev, "PENN L") == 20 and total(ev, "SACO R") == 200)

    # alerts: an edited stocking matches one already handled, a new one doesn't
    handled = {("COCH P", "MONMOUTH", "BROOK TROUT", "2026-11-12")}
    check("alerts treat a split piece as already handled", tuple(str(x) for x in events.stocking_key(after[1])) in handled)
    check("alerts still see a new stocking", tuple(str(x) for x in events.stocking_key(after[5])) not in handled)

    print(f"\n{9 - len(fails)} of 9 passed")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
