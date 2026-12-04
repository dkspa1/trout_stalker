"""Test the checks: plant one known problem at a time and make sure it gets caught.

A check that always says PASS might mean the data is fine, or that the check is
broken and seeing nothing. This script tells the two apart. For each case it
copies data/ to a temp folder, breaks one thing on purpose, runs the checks on
the copy and confirms the right check flags it. It also confirms the real,
unbroken data passes.

Run it whenever you add or change a check:
  python ops/checks/test_checks.py

Exit code: 0 = every planted problem was caught, 1 = at least one slipped through.
"""
from __future__ import annotations

import csv
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKS = Path(__file__).resolve().parent
NOW = None  # filled from fetch_log so "freshness" is judged relative to the data, not today's date


def edit_csv(path: Path, fn):
    rows = list(csv.DictReader(path.open(newline="")))
    fields = list(rows[0].keys())
    rows = fn(rows) or rows
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def set_field(file, i, field, value):
    def fn(rows):
        rows[i][field] = value
    return lambda d: edit_csv(d / file, fn)


def drop_history(d):
    edit_csv(d / "stocking_events.csv", lambda rows: rows[20:])


def unparsed(d):
    (d / "unparsed_lines.txt").write_text("[York] 4/28/2026 WORSTER B BERWICK BROOK TROUT ???\n")


def shrink(d):
    edit_csv(d / "report_versions.csv", lambda rows: rows[:-1] + [{**rows[-1], "rows": str(int(rows[-1]["rows"]) * 2 // 3)}])


def state_mismatch(d):
    s = json.loads((d / "state.json").read_text())
    s["last_row_count"] += 7
    (d / "state.json").write_text(json.dumps(s))


def no_pdf(d):
    s = json.loads((d / "state.json").read_text())
    (d / "raw" / f"{s['last_run_date']}.pdf").unlink()


def sampled_count_off_by_one(d):
    run_date = json.loads((d / "state.json").read_text())["last_run_date"]

    def fn(rows):
        pick = random.Random(run_date).sample(rows, 10)[0]  # same seed spot_check.py uses
        pick["qty"] = str(int(pick["qty"]) + 1)
    edit_csv(d / "stockings_current.csv", fn)


# (name, how to break the data, which script, check id that must flag it, expected level)
CASES = [
    ("stale run (2 days old)",           None,                                                   "run",  "fetch_fresh",      "FAIL"),
    ("parser missed a line",             unparsed,                                               "run",  "parser_complete",  "FAIL"),
    ("unknown county",                   set_field("stockings_current.csv", 5, "county", "Narnia"), "run", "rows_valid",     "FAIL"),
    ("stocking dated after the report",  set_field("stockings_current.csv", 6, "date", "2099-12-25"), "run", "rows_valid",   "FAIL"),
    ("negative fish count",              set_field("stockings_current.csv", 7, "qty", "-40"),     "run",  "rows_valid",       "FAIL"),
    ("impossible fish size",             set_field("stockings_current.csv", 8, "size_in", "90"),  "run",  "rows_valid",       "FAIL"),
    ("new species name",                 set_field("stockings_current.csv", 9, "species", "TIGER TROUT"), "run", "species_known", "WARN"),
    ("history lost 20 rows",             drop_history,                                           "run",  "history_complete", "FAIL"),
    ("report shrank by a third",         shrink,                                                 "run",  "row_count_change", "FAIL"),
    ("saved files disagree",             state_mismatch,                                         "run",  "files_agree",      "FAIL"),
    ("source PDF missing",               no_pdf,                                                 "run",  "source_pdf_saved", "WARN"),
    ("one fish count off by one vs PDF", sampled_count_off_by_one,                               "spot", None,               "FAIL"),
]


def run_checks(script: str, data: Path, now: str | None):
    if script == "run":
        cmd = [sys.executable, str(CHECKS / "check_run.py"), "--json", "--data", str(data)] + (["--now", now] if now else [])
    else:
        cmd = [sys.executable, str(CHECKS / "spot_check.py"), "--json", "--data", str(data)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}


def level_of(result: dict, cid: str) -> str:
    return next((c["level"] for c in result.get("checks", []) if c["id"] == cid), "MISSING")


def main() -> int:
    fetched = json.loads((ROOT / "data" / "fetch_log.json").read_text())["checked_utc"]
    # Judge everything as if we're one hour after the last fetch, so the real data counts as fresh.
    from datetime import datetime, timedelta
    t = datetime.fromisoformat(fetched.replace("Z", "+00:00"))
    fresh_now = (t + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    stale_now = (t + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        # 0. The real data must pass, or every "caught" below means nothing.
        for script in ("run", "spot"):
            code, res = run_checks(script, ROOT / "data", fresh_now)
            ok = code == 0
            failures += not ok
            print(f"[{'ok  ' if ok else 'BAD '}] clean data passes {script}_check")

        for name, breaker, script, cid, want in CASES:
            d = Path(tmp) / "case"
            if d.exists():
                shutil.rmtree(d)
            shutil.copytree(ROOT / "data", d)
            if breaker:
                breaker(d)
            code, res = run_checks(script, d, stale_now if name.startswith("stale") else fresh_now)
            if script == "spot":
                got = "FAIL" if code != 0 else "PASS"
            else:
                got = level_of(res, cid)
            ok = got == want
            failures += not ok
            print(f"[{'ok  ' if ok else 'MISS'}] {name}: {cid or 'spot_check'} -> {got} (expected {want})")

    total = len(CASES) + 2
    print(f"\n{total - failures} of {total} tests passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
