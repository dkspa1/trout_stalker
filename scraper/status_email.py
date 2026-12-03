"""Weekly "is everything working?" email to Daniel only.

Sent through Buttondown to subscribers tagged "admin" (add that tag to your own
subscriber in Buttondown). Run by .github/workflows/status.yml, which passes the
recent GitHub run list in runs.json.
"""
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape as h
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alerts  # noqa: E402  (reuses the Buttondown helpers)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CFG = json.loads((ROOT / "site" / "config.json").read_text())


def main() -> int:
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    runs = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else []

    def tally(name):
        rs = [r for r in runs if r.get("workflowName") == name and r.get("createdAt", "") >= since
              and r.get("conclusion") not in (None, "", "skipped", "cancelled")]
        ok = sum(1 for r in rs if r.get("conclusion") == "success")
        # Only the most recent run decides the headline: a failure that a later run
        # fixed (e.g. a one-off GitHub hiccup) isn't a problem anymore.
        latest = max(rs, key=lambda r: r.get("createdAt", ""), default=None)
        broken = bool(latest) and latest.get("conclusion") != "success"
        return len(rs), ok, broken

    checks, checks_ok, checks_broken = tally("Check Maine stocking report")
    pubs, pubs_ok, pubs_broken = tally("Publish website")

    fetch = json.loads((DATA / "fetch_log.json").read_text())
    versions = list(csv.DictReader((DATA / "report_versions.csv").open()))
    new_versions = [v for v in versions if v["first_seen_utc"] >= since]
    new_stockings = sum(int(v["new_stockings"] or 0) for v in new_versions)
    latest = versions[-1] if versions else {}

    sent = [r for r in csv.DictReader((DATA / "alerts_sent.csv").open())
            if r["handled_utc"] >= since and r["status"] != "baseline"]
    sends_file = DATA / "alert_emails.csv"
    sends = [r for r in csv.DictReader(sends_file.open()) if r["sent_utc"] >= since] if sends_file.exists() else []
    emails = {r["email_id"]: int(r["recipients"] or 0) for r in sends}
    send_failed = sorted({r["slug"] for r in sent if r["status"] in ("partial", "send_failed")})
    no_subs = sorted({r["slug"] for r in sent if r["status"] == "no_subscribers"})

    # Subscribers and most-followed waters
    subs, follows, page = 0, Counter(), "/subscribers?type=regular"
    try:
        tag_names = {v: k for k, v in alerts.tag_ids().items()}
        while page:
            r = alerts.api("GET", page)
            subs = r.get("count", subs)
            for s in r.get("results", []):
                for t in s.get("tags") or []:
                    name = t if isinstance(t, str) else (t.get("name") or t.get("id"))
                    name = tag_names.get(name, name)
                    if str(name).startswith("water:"):
                        follows[str(name)[6:]] += 1
            nxt = r.get("next")
            page = nxt.replace(alerts.API, "") if nxt else None
    except Exception as ex:
        subs = f"couldn't read ({ex})"

    problems = []
    if checks_broken:
        problems.append("the latest report check failed")
    if pubs_broken:
        problems.append("the latest website publish failed")
    if send_failed:
        problems.append(f"alert emails failed to send for {len(send_failed)} water(s): {', '.join(send_failed[:5])}")
    if fetch.get("checked_utc", "") < (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"):
        problems.append("no successful report fetch in the last 24 hours")
    verdict = "All systems normal" if not problems else "Needs a look: " + "; ".join(problems)

    quiet = ""
    if not new_stockings and now.month in (12, 1, 2, 3):
        quiet = " That's normal for December to March; Maine stocks almost nothing until April."

    def row(k, v):
        return f'<tr><td style="padding:6px 10px;color:#5B655F">{h(k)}</td><td style="padding:6px 10px"><strong>{h(str(v))}</strong></td></tr>'

    top = "".join(f"<li>{h(s)}: {n}</li>" for s, n in follows.most_common(10)) or "<li>None yet</li>"
    body = f"""<!-- buttondown-editor-mode: fancy -->
<p><strong>{h(verdict)}.</strong></p>
<table style="border-collapse:collapse">
{row("Report checks (7 days)", f"{checks_ok} of {checks} succeeded")}
{row("Website publishes (7 days)", f"{pubs_ok} of {pubs} succeeded")}
{row("Latest IFW report", f"{latest.get('run_date', '?')} ({latest.get('rows', '?')} rows, newest stocking {latest.get('latest_stocking_date', '?')})")}
{row("Last fetched (UTC)", fetch.get("checked_utc", "?"))}
{row("New report versions (7 days)", len(new_versions))}
{row("New stockings found (7 days)", new_stockings)}
{row("Alert emails sent (7 days)", f"{len(emails)} emails to {sum(emails.values())} people")}
{row("Stocked waters nobody follows yet", len(no_subs))}
{row("Subscribers", f"{subs} (cap {CFG.get('subscriber_cap')})")}
</table>
<p>{h(("No new stockings this week." + quiet) if not new_stockings else "")}</p>
<p><strong>Most-followed waters</strong></p>
<ul>{top}</ul>
<p style="font-size:13px;color:#5B655F">Weekly status for Stocking Reports. Only subscribers tagged "admin" get this.</p>
"""
    tid = alerts.tag_ids().get("admin")
    if not tid:
        print("No 'admin' tag in Buttondown yet. Add it to your own subscriber. Status was:\n" + body)
        return 1
    subject = f"Stocking Reports status: {verdict} ({now:%b} {now.day})"
    r = alerts.api("POST", "/emails", {"subject": subject, "body": body, "status": "about_to_send",
                                       "archival_mode": "disabled", "filters": alerts.tag_filter(tid)}, live=True)
    print(f"Sent {r.get('id')}: {subject}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
