"""Hard checks on the latest scrape run. Each check returns PASS, WARN or FAIL.

This is the verification layer for the agents: an agent must run this and
report its result as-is. It can investigate a WARN or FAIL and explain it,
but it can't mark a check as passed. Only this script decides that.

Usage:
  python ops/checks/check_run.py              # readable summary
  python ops/checks/check_run.py --json       # machine-readable
  python ops/checks/check_run.py --data DIR   # check a copy of data/ (for testing)
  python ops/checks/check_run.py --now 2026-12-04T22:00:00Z

Exit code: 0 = no FAILs, 1 = at least one FAIL.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scraper"))
from states import S  # noqa: E402
from run import event_key  # noqa: E402  same "is this the same stocking?" rule the scraper uses

COUNTIES = {
    "Androscoggin", "Aroostook", "Cumberland", "Franklin", "Hancock", "Kennebec", "Knox", "Lincoln",
    "Oxford", "Penobscot", "Piscataquis", "Sagadahoc", "Somerset", "Waldo", "Washington", "York",
}
# Species seen so far. A new one is a WARN (could be real), not a FAIL.
SPECIES = {"BROOK TROUT", "BROWN TROUT", "L.L. SALMON", "LAKE TROUT", "RAINBOW TROUT", "SPLAKE"}

results: list[dict] = []



def latest_pdf(raw: Path, run_date: str) -> Path:
    """The newest archived version of a report: <run-date>.pdf, or -v2, -v3 ... if the state reissued it."""
    vs = sorted(raw.glob(f"{run_date}-v*.pdf"), key=lambda q: int(q.stem.rsplit("-v", 1)[1]))
    return vs[-1] if vs else raw / f"{run_date}.pdf"

def check(cid: str, level: str, msg: str, **details):
    results.append({"id": cid, "level": level, "message": msg, **({"details": details} if details else {})})


def read_csv(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open(newline=""))) if p.exists() else []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(S.data))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--now")
    a = ap.parse_args()
    data = Path(a.data)
    now = (datetime.fromisoformat(a.now.replace("Z", "+00:00")) if a.now else datetime.now(timezone.utc))

    fetch = json.loads((data / "fetch_log.json").read_text())
    state = json.loads((data / "state.json").read_text())
    current = read_csv(data / "stockings_current.csv")
    events = read_csv(data / "stocking_events.csv")
    versions = read_csv(data / "report_versions.csv")
    run_date = date.fromisoformat(state["last_run_date"])

    # 1. Did the scraper run recently? (It runs every ~11-13 hours.)
    age_h = (now - datetime.fromisoformat(fetch["checked_utc"].replace("Z", "+00:00"))).total_seconds() / 3600
    lvl = "PASS" if age_h <= 14 else "WARN" if age_h <= 26 else "FAIL"
    check("fetch_fresh", lvl, f"Last check ran {age_h:.1f} hours ago", checked_utc=fetch["checked_utc"])

    # 2. Could we reach the state's site at all?
    ok_hosts = [h["host"] for h in fetch.get("hosts", []) if h.get("ok")]
    check("hosts_ok", "PASS" if ok_hosts else "FAIL",
          f"{len(ok_hosts)} of {len(fetch.get('hosts', []))} maine.gov hosts answered", ok=ok_hosts)

    # 3. How old is the state's report itself? (Info: the state updates on its own schedule.)
    rep_age = (now.date() - run_date).days
    check("report_age", "PASS" if rep_age <= 30 else "WARN", f"State report is dated {run_date} ({rep_age} days old)")

    # 4. Did the parser read every line?
    unparsed = [l for l in (data / "unparsed_lines.txt").read_text().splitlines() if l.strip()] \
        if (data / "unparsed_lines.txt").exists() else []
    check("parser_complete", "FAIL" if unparsed else "PASS",
          f"{len(unparsed)} lines the parser couldn't read", **({"first": unparsed[:5]} if unparsed else {}))

    # 5. Do the saved files agree with each other?
    mismatch = []
    if state["last_row_count"] != len(current):
        mismatch.append(f"state.json says {state['last_row_count']} rows, current report has {len(current)}")
    if fetch.get("hosts") and state["last_run_date"] not in {h.get("run_date") for h in fetch["hosts"] if h.get("ok")}:
        mismatch.append("state.json run date doesn't match any fetched copy")
    check("files_agree", "FAIL" if mismatch else "PASS", "; ".join(mismatch) or "state, fetch log and current report agree")

    # 6. Is every row well-formed?
    bad = []
    for i, r in enumerate(current, start=2):
        problems = []
        if r["county"] not in COUNTIES:
            problems.append(f"unknown county {r['county']!r}")
        if not r["water"].strip() or not r["town"].strip():
            problems.append("blank water or town")
        try:
            d = date.fromisoformat(r["date"])
            if d > run_date:
                problems.append(f"stocked {d} is after the report date {run_date}")
            if d.year < run_date.year - 1:
                problems.append(f"date {d} is too old for the current report")
        except ValueError:
            problems.append(f"bad date {r['date']!r}")
        try:
            q = int(r["qty"])
            if q <= 0:
                problems.append(f"fish count {q}")
        except ValueError:
            problems.append(f"bad fish count {r['qty']!r}")
        try:
            s = float(r["size_in"])
            if not 0 < s <= 36:
                problems.append(f"size {s} in")
        except ValueError:
            problems.append(f"bad size {r['size_in']!r}")
        if problems:
            bad.append(f"line {i} ({r['water']}, {r['town']}): " + "; ".join(problems))
    check("rows_valid", "FAIL" if bad else "PASS", f"{len(bad)} of {len(current)} rows have problems",
          **({"first": bad[:10]} if bad else {}))

    # 7. Any species we've never seen? Any oddly huge fish counts?
    new_species = sorted({r["species"] for r in current} - SPECIES)
    check("species_known", "WARN" if new_species else "PASS",
          f"New species names: {', '.join(new_species)}" if new_species else "All species names are known")
    big = [f"{r['water']} ({r['town']}) {r['species']} x{r['qty']}" for r in current
           if r["qty"].isdigit() and int(r["qty"]) > 20000]
    check("counts_plausible", "WARN" if big else "PASS",
          f"{len(big)} stockings over 20,000 fish" if big else "No unusually large fish counts", **({"rows": big[:10]} if big else {}))

    # 8. Is everything in the current report also in the history? (History must never lose rows.)
    hist = Counter(event_key(r) for r in events)
    missing = [f"{r['water']}, {r['town']}, {r['species']}, {r['date']}" for r in current if event_key(r) not in hist]
    check("history_complete", "FAIL" if missing else "PASS",
          f"{len(missing)} current rows missing from history", **({"first": missing[:10]} if missing else {}))

    # 9. Is every "new stocking" (the alert feed) really in the history?
    new = json.loads((data / "new_stockings.json").read_text())
    orphan = [s for s in new.get("stockings", []) if event_key(s) not in hist]
    check("new_in_history", "FAIL" if orphan else "PASS",
          f"{new.get('count', 0)} new stockings this run; {len(orphan)} not found in history")

    # 10. Did the report shrink compared with the previous version? (It resets every January.)
    if len(versions) >= 2:
        prev, last = int(versions[-2]["rows"]), int(versions[-1]["rows"])
        change = (last - prev) / prev if prev else 0
        if change < -0.05:
            lvl = "WARN" if now.month in (1, 2) else "FAIL"
            check("row_count_change", lvl, f"Report shrank {prev} -> {last} rows ({change:+.0%})"
                  + (" — January reset is expected" if lvl == "WARN" else ""))
        else:
            check("row_count_change", "PASS", f"Report rows {prev} -> {last} ({change:+.1%})")

    # 11. Do we have the source PDF so a person (or agent) can verify rows?
    pdf = latest_pdf(data / "raw", run_date)
    check("source_pdf_saved", "PASS" if pdf.exists() else "WARN", f"Source PDF {'saved' if pdf.exists() else 'missing'}: raw/{pdf.name}")

    # 12. How many lakes/ponds are matched to a DEP lake?
    waters = [w for w in read_csv(data / "waters.csv") if w["water_kind"] == "lake/pond"]
    if waters:
        unmatched = [w for w in waters if w["match"] == "UNMATCHED"]
        rate = 1 - len(unmatched) / len(waters)
        check("lake_match_rate", "PASS" if rate >= 0.95 else "WARN",
              f"{rate:.1%} of {len(waters)} stocked lakes/ponds matched ({len(unmatched)} unmatched)")

    # 13. Did any alert emails fail in the last 3 days?
    since = now.timestamp() - 3 * 86400
    failed = [r for r in read_csv(data / "alerts_sent.csv")
              if r["status"] in ("send_failed", "partial")
              and datetime.fromisoformat(r["handled_utc"].replace("Z", "+00:00")).timestamp() >= since]
    real = sum(1 for r in read_csv(data / "alerts_sent.csv") if r["status"] in ("sent", "partial", "send_failed"))
    check("alerts_sent_ok", "FAIL" if failed else "PASS",
          f"{len(failed)} alert sends failed in the last 3 days ({real} real sends ever"
          + (" — the send path hasn't been tested live yet" if real == 0 else "") + ")", **({"slugs": sorted({r['slug'] for r in failed})} if failed else {}))

    counts = Counter(r["level"] for r in results)
    summary = {"checked_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "report_run_date": str(run_date),
               "pass": counts["PASS"], "warn": counts["WARN"], "fail": counts["FAIL"], "checks": results}
    if a.json:
        print(json.dumps(summary, indent=2))
    else:
        icon = {"PASS": "ok  ", "WARN": "WARN", "FAIL": "FAIL"}
        for r in results:
            print(f"[{icon[r['level']]}] {r['id']}: {r['message']}")
            for k, v in r.get("details", {}).items():
                for item in (v if isinstance(v, list) else [v]):
                    print(f"         {k}: {item}")
        print(f"\n{counts['PASS']} passed, {counts['WARN']} warnings, {counts['FAIL']} failed")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
