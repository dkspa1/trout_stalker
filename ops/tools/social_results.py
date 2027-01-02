"""Count sign-ups per social post from the src: tags on Buttondown subscribers.

Writes content/results.csv (counts only: the repo is public). Run weekly by
.github/workflows/social-results.yml; needs BUTTONDOWN_API_KEY. How agents may read the
numbers: content/README.md.

A post link carries ?src=<channel>-<mmdd>, e.g. fb-1207 or grp-mainetrout-1209; site/assets/picks.js
turns it into the tag src:<value>. Buttondown only ever adds tags, so an existing subscriber who
signs up again from a newer post gets that post's tag too. We count them separately:
- new: subscribed on or after the post date (attributed to the latest dated src at or before
  their sign-up; an undated src like fb-page only when no dated one fits)
- resignup: already subscribed more than a day before that post's date

A tag has no year, so a post's date is, in order: its row in content/src_dates.csv (needed when a
link starts running on a different day than its label says), the date already in results.csv (so it
doesn't jump forward a year when its month and day come round again), then a guess from the label.
"""
import csv
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scraper"))
import alerts  # noqa: E402  (Buttondown helpers)

OUT = ROOT / "content" / "results.csv"
STARTS = ROOT / "content" / "src_dates.csv"
MIN_POSTS, MIN_SIGNUPS, MIN_ROW = 20, 100, 5  # gates from the social plan; see content/README.md
FIELDS = ["src", "channel", "post_date", "new_confirmed", "new_pending", "resignups", "last_signup", "can_judge"]


def post_date(src: str, today: date) -> date | None:
    """Trailing -MMDD -> the most recent such date not after tomorrow."""
    m = re.search(r"-(\d{2})(\d{2})$", src)
    if not m:
        return None
    for y in (today.year, today.year - 1):
        try:
            d = date(y, int(m[1]), int(m[2]))
        except ValueError:
            return None
        if d <= today + timedelta(days=1):
            return d
    return None


def known_dates() -> dict[str, date]:
    """Dates we don't have to guess: last run's, overridden by src_dates.csv."""
    out = {}
    for path, col in ((OUT, "post_date"), (STARTS, "start_date")):
        if path.exists():
            with path.open(newline="") as f:
                out.update({r["src"]: date.fromisoformat(r[col]) for r in csv.DictReader(f) if r.get(col)})
    return out


def subscribers(kind: str):
    names = {v: k for k, v in alerts.tag_ids().items()}
    page = "/subscribers?type=" + kind
    while page:
        r = alerts.api("GET", page)
        for sub in r.get("results", []):
            tags = []
            for t in sub.get("tags") or []:
                n = t if isinstance(t, str) else (t.get("name") or t.get("id"))
                tags.append(str(names.get(n, n)))
            yield (sub.get("creation_date") or "")[:10], [t[4:] for t in tags if t.startswith("src:")]
        nxt = r.get("next")
        page = nxt.replace(alerts.API, "") if nxt else None


def main(today: date | None = None) -> None:
    today = today or datetime.now(timezone.utc).date()
    known = known_dates()

    def dated_on(src: str) -> date | None:
        return known.get(src) or post_date(src, today)

    rows = defaultdict(lambda: {"new_confirmed": 0, "new_pending": 0, "resignups": 0, "last_signup": ""})
    for kind, col in (("regular", "new_confirmed"), ("unactivated", "new_pending")):
        for created, srcs in subscribers(kind):
            if not srcs or not created:
                continue
            c = date.fromisoformat(created)
            dated = {s: dated_on(s) for s in srcs}
            fits = [s for s, d in dated.items() if d and d <= c + timedelta(days=1)]
            undated = [s for s, d in dated.items() if not d]
            chosen = max(fits, key=lambda s: dated[s]) if fits else (sorted(undated)[0] if undated else None)
            for s, d in dated.items():
                if s == chosen:
                    rows[s][col] += 1
                    rows[s]["last_signup"] = max(rows[s]["last_signup"], created)
                elif d and d > c + timedelta(days=1):
                    rows[s]["resignups"] += 1
                else:
                    rows[s]  # seen, but attributed elsewhere
    posts = sum(1 for s in rows if dated_on(s))
    total = sum(r["new_confirmed"] for r in rows.values())
    early = posts < MIN_POSTS and total < MIN_SIGNUPS
    out = []
    for s, r in rows.items():
        d = dated_on(s)
        if early:
            judge = f"no: too early ({posts} tracked posts, {total} sign-ups; need {MIN_POSTS} posts or {MIN_SIGNUPS} sign-ups)"
        elif r["new_confirmed"] < MIN_ROW:
            judge = f"no: under {MIN_ROW} sign-ups, can't tell from noise"
        else:
            judge = "yes, against posts of the same channel and format"
        out.append({"src": s, "channel": s.split("-")[0], "post_date": d.isoformat() if d else "",
                     **r, "can_judge": judge})
    out.sort(key=lambda r: (r["post_date"], r["src"]), reverse=True)
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)
    print(f"{len(out)} src tags, {posts} dated posts, {total} new confirmed sign-ups -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
