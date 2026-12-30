"""Weekly "is everything working?" email to Daniel only, in plain English.

Opens with a one-line answer ("All good" or "N things need you"), lists each
problem with what to do about it, then a short "this week" recap. The raw numbers
sit in small print at the bottom for troubleshooting.

Sent through Buttondown to subscribers tagged "admin" (add that tag to your own
subscriber in Buttondown). Run by .github/workflows/status.yml, which passes the
recent GitHub run list in runs.json.
"""
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape as h
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alerts  # noqa: E402  (reuses the Buttondown helpers)
from states import S, config, parse_tag  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = S.data
CFG = config()



def still_open(item: str) -> bool:
    """Is an agent's "Needs Daniel" item still waiting on Daniel?

    Agent logs are never edited after a run, so without this the Monday email kept
    repeating questions Daniel had already answered (Dec 5). An item is settled when:
      - it asks him to decide a proposals file, and every row now has a daniel_decision; or
      - it's about a lake match that's no longer waiting in data/waters_review.csv
        and now has an approved override.
    Anything we can't judge stays on the list: better repeated than dropped.
    """
    low = item.lower()
    for path in re.findall(r"`([^`]+proposals\.csv)`", item):
        f = ROOT / path
        if f.exists():
            rows = list(csv.DictReader(f.open(newline="")))
            return any(not (r.get("daniel_decision") or "").strip() for r in rows)
    def names(f):
        if not f.exists():
            return []
        return [(r["water"].lower(), r["town"].lower()) for r in csv.DictReader(f.open(newline=""))]
    review = names(DATA / "waters_review.csv")
    if any(w in low for w, _ in review):
        return True
    overrides = names(S.overrides / "water_matches.csv")
    if any(f"{w}, {t}" in low for w, t in overrides):
        return False
    return True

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
    verifies, verifies_ok, _ = tally("Verify stocking data")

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

    # Subscribers (and how many joined this week) and most-followed waters
    cd_file = DATA / "county_digests.csv"  # Friday county emails (scraper/county_digest.py)
    cd_failed = sorted({r["county"] for r in csv.DictReader(cd_file.open())
                        if r["handled_utc"] >= since and r["status"] in ("partial", "send_failed")}) if cd_file.exists() else []

    subs, new_subs, follows, page, subs_ok = 0, 0, Counter(), "/subscribers?type=regular", True
    county_follows = Counter()
    try:
        tag_names = {v: k for k, v in alerts.tag_ids().items()}
        while page:
            r = alerts.api("GET", page)
            subs = r.get("count", subs)
            for sub in r.get("results", []):
                if (sub.get("creation_date") or "")[:19] >= since[:19]:
                    new_subs += 1
                for t in sub.get("tags") or []:
                    name = t if isinstance(t, str) else (t.get("name") or t.get("id"))
                    name = tag_names.get(name, name)
                    what, where, what_id, _ = parse_tag(name) or ("", "", "", "")
                    if where != S.slug:
                        continue  # not an alert tag, or another state's
                    if what == "water":
                        follows[what_id] += 1
                    else:
                        county_follows[what_id.replace("-", " ").title()] += 1
            nxt = r.get("next")
            page = nxt.replace(alerts.API, "") if nxt else None
    except Exception as ex:
        subs_ok = False
        print(f"Couldn't read subscribers: {ex}")
    name_of = {i["slug"]: i["name"] for i in alerts.load_waters().values()}
    nm = lambda slug: name_of.get(slug, slug)  # noqa: E731

    # ---- What needs Daniel, in plain words, each with what to do
    todo = []
    if fetch.get("checked_utc", "") < (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"):
        todo.append(("The site hasn't been able to read the state's stocking report for over a day.",
                     "New stockings won't show up or trigger alerts until this is fixed. Ask Claude to take a look."))
    elif checks_broken:
        todo.append(("The site's last check of the state's stocking report didn't work.",
                     "It tries again twice a day, so this often fixes itself. If you see this again next week, ask Claude to take a look."))
    if pubs_broken:
        todo.append(("The last website update didn't go live.",
                     "Usually a temporary GitHub glitch that the next update fixes. If it's still here tomorrow, ask Claude to re-run it."))
    if send_failed:
        todo.append((f"Alert emails didn't go out for: {', '.join(nm(x) for x in send_failed[:5])}.",
                     "People who follow those waters may have missed an alert. Ask Claude to check what happened."))
    if cd_failed:
        todo.append((f"The Friday county email didn't go out for: {', '.join(cd_failed[:5])} County.",
                     "People who follow those counties may have missed this week's email. Ask Claude to check what happened."))
    cap = int(CFG.get("subscriber_cap") or 0)
    if subs_ok and cap and isinstance(subs, int) and subs >= 0.8 * cap:
        todo.append((f"You have {subs:,} of your {cap:,} subscriber spots filled.",
                     "At the limit, new sign-ups go to a waitlist. Time to decide whether to upgrade your Buttondown plan."))
    if not subs_ok:
        todo.append(("Couldn't reach Buttondown to count subscribers this week.",
                     "Usually temporary. If it happens two weeks in a row, check that your Buttondown account is in good standing."))

    # ---- Free data checks (ops/checks) and each agent's latest log (ops/runs/<agent>/)
    p = subprocess.run([sys.executable, str(ROOT / "ops" / "checks" / "check_run.py"), "--json"],
                       capture_output=True, text=True)
    try:
        chk = json.loads(p.stdout)
    except ValueError:
        chk = None
    if chk is None:
        todo.append(("The data checks couldn't run this week.",
                     "Ask Claude in the project to look at ops/checks/check_run.py."))
    else:
        # Freshness is already covered by the "hasn't been able to read" item above.
        failed = [c["message"] for c in chk["checks"] if c["level"] == "FAIL" and c["id"] != "fetch_fresh"]
        if failed:
            todo.append((f"{len(failed)} data check{'s' if len(failed) != 1 else ''} failed: " + "; ".join(failed[:3]) + ".",
                         'Ask Claude in the project: "check why the report failed".'))
    # Site tie-outs (needs site/build; status.yml builds it first)
    if (ROOT / "site" / "build" / "index.html").exists():
        p = subprocess.run([sys.executable, str(ROOT / "ops" / "checks" / "check_site.py"), "--json"],
                           capture_output=True, text=True)
        try:
            site_failed = [c["message"] for c in json.loads(p.stdout)["checks"] if c["level"] == "FAIL"]
        except (ValueError, KeyError):
            site_failed = ["the site checks couldn't run"]
        if site_failed:
            todo.append((f"Numbers on the website don't add up ({len(site_failed)} check{'s' if len(site_failed) != 1 else ''}): "
                         + "; ".join(site_failed[:3]) + ".",
                         "Ask Claude in the project to run ops/checks/check_site.py and fix what it finds."))
    # Zoomable map file in Cloudflare R2 (ops/checks/check_map.py): reachable, allowed for the site, speed
    map_line = ""
    if CFG.get("map_tiles"):
        p = subprocess.run([sys.executable, str(ROOT / "ops" / "checks" / "check_map.py"), "--json"], capture_output=True, text=True)
        try:
            mc = json.loads(p.stdout)["checks"]
        except (ValueError, KeyError):
            mc = [{"id": "map", "level": "FAIL", "message": "the map check couldn't run"}]
        bad = [c["message"] for c in mc if c["level"] == "FAIL"]
        speed = next((c for c in mc if c["id"] == "map_speed"), None)
        if bad:
            todo.append(("The zoomable map isn't loading: " + "; ".join(bad[:2]) + ".",
                         'Ask Claude in the project: "the map check failed, can you look?"'))
        elif speed and speed["level"] == "WARN":
            todo.append((f"The map is getting slow: pieces take about {speed['ms']} ms (warning line 800 ms).",
                         "Time to consider putting a Cloudflare Worker in front of the map file (Workers paid plan, about $5/month). Ask Claude."))
        if speed:
            map_line = f"Map file loads in about {speed['ms']} ms (fine under 800)."
    agent_lines = []
    for folder in sorted(p_ for p_ in (ROOT / "ops" / "runs").glob("*") if p_.is_dir()):
        logs = sorted(folder.glob("*.md"))
        if not logs:
            continue
        text = logs[-1].read_text()
        m = re.search(r"\*\*Headline:\*\*\s*(.+)", text)
        when = logs[-1].stem[:10]
        agent_lines.append(f"{folder.name} last ran {when}: {m.group(1).strip() if m else 'no headline'}")
        if when >= since[:10]:
            for item in re.findall(r"^- \*\*Needs Daniel:\*\*\s*(.+)$", text, flags=re.M):
                if still_open(item):
                    todo.append((f"From {folder.name}: {item.strip()}", f"Details in ops/runs/{folder.name}/{logs[-1].name}."))

    verdict = "All good" if not todo else (f"{len(todo)} thing needs you" if len(todo) == 1 else f"{len(todo)} things need you")

    # ---- This week, in plain words
    week = []
    if checks and not checks_broken:
        week.append("The site checked the state's stocking report every day and updated itself.")
    if new_stockings:
        week.append(f"Maine reported {new_stockings:,} new stocking{'s' if new_stockings != 1 else ''}.")
    elif now.month in (12, 1, 2, 3):
        week.append("No new stockings. That's normal: Maine stocks almost nothing from December to March.")
    else:
        week.append("No new stockings were reported this week.")
    if emails:
        people = sum(emails.values())
        week.append(f"Alert emails went to {people:,} {'person' if people == 1 else 'people'}.")
    if subs_ok:
        week.append(f"{subs:,} {'person is' if subs == 1 else 'people are'} signed up for alerts"
                    + (f" ({new_subs} new this week)." if new_subs else " (no new sign-ups this week)."))
    if chk and not chk["fail"]:
        week.append(f"All {chk['pass'] + chk['warn']} data checks ran"
                    + (f"; {chk['warn']} warning{'s' if chk['warn'] != 1 else ''}, none serious." if chk["warn"] else " and passed."))
    if map_line:
        week.append(map_line)
    for line in agent_lines:
        week.append("Agent " + line + ".")
    if follows:
        week.append("Most-followed waters: " + ", ".join(f"{nm(s_)} ({n})" for s_, n in follows.most_common(5)) + ".")
    if county_follows:
        week.append("Most-followed counties (Friday email): "
                    + ", ".join(f"{c} ({n})" for c, n in county_follows.most_common(5)) + ".")

    green, ink, muted = "#1F5C45", "#18211C", "#5B655F"
    if todo:
        head = f'<p style="font-size:18px;color:{ink}"><strong>{len(todo)} thing{"s" if len(todo) != 1 else ""} to look at this week.</strong></p>'
        items = "".join(f'<li style="margin-bottom:10px"><strong>{h(what)}</strong><br>{h(do)}</li>' for what, do in todo)
        head += f"<ol>{items}</ol>"
    else:
        head = f'<p style="font-size:18px;color:{green}"><strong>All good. Nothing needs you this week.</strong></p>'
    recap = "".join(f"<li>{h(x)}</li>" for x in week)
    tech = (f"Report checks {checks_ok}/{checks} · publishes {pubs_ok}/{pubs} · state report dated {latest.get('run_date', '?')} "
            f"({latest.get('rows', '?')} rows) · last read {fetch.get('checked_utc', '?')} · {len(new_versions)} new report versions · "
            f"{len(emails)} alert emails · {len(no_subs)} stocked waters with no followers · cap {cap} · "
            f"verify runs {verifies_ok}/{verifies}" + (f" · checks {chk['pass']}/{chk['warn']}/{chk['fail']} pass/warn/fail" if chk else ""))
    body = f"""<!-- buttondown-editor-mode: fancy -->
{head}
<p style="margin-top:20px"><strong>This week</strong></p>
<ul>{recap}</ul>
<p style="font-size:12px;color:{muted};border-top:1px solid #E2DED4;padding-top:10px;margin-top:24px">For troubleshooting: {h(tech)}.<br>Weekly check-in for Stocking Reports. Only subscribers tagged "admin" get this.</p>
"""
    tid = alerts.tag_ids().get("admin")
    if not tid:
        print("No 'admin' tag in Buttondown yet. Add it to your own subscriber. Status was:\n" + body)
        return 1
    subject = f"Stocking Reports this week: {verdict} ({now:%b} {now.day})"
    r = alerts.api("POST", "/emails", {"subject": subject, "body": body, "status": "about_to_send",
                                       "archival_mode": "disabled", "filters": alerts.tag_filter([tid])}, live=True)
    print(f"Sent {r.get('id')}: {subject}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
