"""social_results.py keeps crediting a post after its month and day come round again. Run: python ops/checks/test_social_results.py"""
import csv
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import social_results as sr  # noqa: E402

SUBS = {"regular": [("2026-12-31", ["ad-demo-0115"]), ("2027-01-01", ["ad-demo-0115"]), ("2026-12-08", ["fb-1207"]),
                    ("2027-01-01", ["fb-page"]), ("2026-12-02", ["ad-demo-0115"]), ("2027-01-01", [])],
        "unactivated": [("2026-12-31", ["ad-demo-0115"]), ("2027-01-01", ["fb-page"])]}


def main() -> int:
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        sr.ROOT = Path(tmp)
        sr.OUT, sr.STARTS = sr.ROOT / "results.csv", sr.ROOT / "src_dates.csv"
        sr.STARTS.write_text("src,start_date\nad-demo-0115,2026-12-29\n")
        sr.subscribers = lambda kind: iter(SUBS[kind])
        want = {"ad-demo-0115": ("2026-12-29", "2", "1", "1"), "fb-1207": ("2026-12-07", "1", "0", "0"), "fb-page": ("", "1", "1", "0")}
        for day in (date(2027, 1, 2), date(2027, 1, 13), date(2027, 1, 14), date(2027, 1, 15), date(2027, 12, 6), date(2028, 2, 1)):
            sr.main(day)
            with sr.OUT.open(newline="") as f:
                got = {r["src"]: (r["post_date"], r["new_confirmed"], r["new_pending"], r["resignups"]) for r in csv.DictReader(f)}
            if got != want:
                bad += 1
                print(f"FAIL on {day}: {got}")
    print("FAILED" if bad else "OK: same counts on every date")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
