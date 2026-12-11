"""Weekly county digest: one email on Friday morning listing every water in the
counties a subscriber follows that the state added to its stocking report that week.

What people follow (Buttondown tags, added by the sign-up forms):
  county:<county>          every stocked water in the county, e.g. county:penobscot
  county:<county>:lakes    lakes and ponds only
  county:<county>:rivers   rivers and streams only
Someone can mix them (rivers in one county, everything in another). This is separate
from the per-water alerts in alerts.py, which go out on every run: someone following a
water and its county gets both.

When it sends
- Runs after every scrape (scrape.yml) but only does anything from Friday 5am ET
  (the ~6:17am scrape), with Saturday and Sunday as catch-up if Friday's runs fail.
- One digest per week, recorded in data/county_digests.csv. The "(all)" row for a
  week marks it done; nothing is ever re-sent for that week.
- Covers stockings first seen since the last digest (first digest: the last 7 days),
  so a stocking the state posts weeks late still shows up once. A stocking dated in the
  future is held until its date.
- Nothing new for what someone follows means no email for them that week.

How it sends (same approach and safety rules as alerts.py)
- Group subscribers by exactly which of this week's county tags they have; one Buttondown
  email per group, filtered to "has these tags AND none of this week's other county tags".
- Nothing is sent unless ALERTS_LIVE is "true". If listing followers fails, nothing is sent
  and the next run retries. More than MAX_EMAILS_PER_RUN groups: nothing sent, run fails.

Test modes (no ledger changes):
  python scraper/county_digest.py --preview penobscot,hancock:rivers [--days 7] > out.html
      prints the email for the last N days of newly reported stockings (no API)
  python scraper/county_digest.py --draft penobscot [--days 7]
      creates an unsent DRAFT in Buttondown > Emails to preview
  python scraper/county_digest.py --dry-run [--now 2026-12-11T11:20:00Z]
      shows what a live run would send at that time
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from html import escape as h
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alerts as A  # noqa: E402  (reuses the Buttondown helpers and wording helpers)
from events import load_events  # noqa: E402
import estimates as EST  # noqa: E402  (next-stocking estimates)

LEDGER = A.DATA / "county_digests.csv"
LEDGER_FIELDS = ["week", "county", "status", "stockings", "waters", "email_id", "recipients",
                 "window_start", "window_end", "handled_utc"]
ET = ZoneInfo("America/New_York")
SEND_DAY = 4          # Friday (Mon=0)
SEND_HOUR_ET = 5      # from 5am ET, i.e. the ~6:17am scrape
CATCH_UP_DAYS = 2     # Saturday and Sunday retry if Friday's runs didn't finish
ALL = "(all)"
KINDS = ("lakes", "rivers")
KIND_TXT = {"lakes": "lakes and ponds", "rivers": "rivers and streams"}
# Report abbreviations for rivers/streams, for the rare stocking with no water page.
RIVERISH = re.compile(r"\b(R|RIV|RIVER|STR|STREAM|B|BK|BROOK|CANAL)\b\.?$|\b(RIVER|STREAM|BROOK)\b", re.I)


def county_slug(name: str) -> str:
    return name.strip().lower().replace(" ", "-")


def tag(county: str, kind: str | None = None) -> str:
    return f"county:{county_slug(county)}" + (f":{kind}" if kind else "")


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def week_of(now: datetime) -> str | None:
    """The Friday this digest belongs to, if one is due now; else None."""
    local = now.astimezone(ET)
    back = (local.weekday() - SEND_DAY) % 7
    if back > CATCH_UP_DAYS or (back == 0 and local.hour < SEND_HOUR_ET):
        return None
    return (local.date() - timedelta(days=back)).isoformat()


def effective(e: dict) -> str:
    """When a stocking becomes reportable: when we first saw it, or its date if that's later."""
    return max(e["first_seen_utc"], e["date"] + "T12:00:00Z")


def kind_of(info: dict, e: dict) -> str:
    if info.get("kind"):
        return "rivers" if info["kind"] == "river/stream" else "lakes"
    return "rivers" if RIVERISH.search(e["water"].strip()) else "lakes"


def gather(events: list[dict], waters: dict, start: str, end: str, run_date: str) -> dict:
    """county name -> list of (water info, its new stockings), newest stocking first.
    Each info carries "k": "lakes" or "rivers"."""
    by = defaultdict(lambda: defaultdict(list))
    info_of = {}
    for e in events:
        if not (start < effective(e) <= end) or e["date"] > run_date:
            continue
        info = waters.get((e["water"], e["town"])) or {
            "slug": "", "path": "", "name": e["water"].title(), "town": e["town"], "county": e["county"]}
        k = info["slug"] or info["name"]
        info_of[k] = {**info, "k": kind_of(info, e)}
        by[e["county"]][k].append(e)
    out = {}
    for county, ws in by.items():
        items = [(info_of[k], sorted(evs, key=lambda e: e["date"], reverse=True)) for k, evs in ws.items()]
        items.sort(key=lambda x: (x[1][0]["date"], x[0]["name"]), reverse=True)
        out[county] = items
    return out


def week_tags(by_county: dict, soon: dict | None = None) -> dict:
    """Every county tag this week's stockings, or waters usually stocked soon, could matter to
    -> (county, kind or None)."""
    soon = soon or {}
    out = {}
    for c in set(by_county) | set(soon):
        ks = {i["k"] for i, _ in by_county.get(c, [])} | {i["k"] for i, _ in soon.get(c, [])}
        out[tag(c)] = (c, None)
        for k in KINDS:
            if k in ks:
                out[tag(c, k)] = (c, k)
    return out


def content(units, by_county: dict, soon: dict | None = None) -> dict:
    """What one subscriber gets: county -> (kind label, its new items), from the tags they follow.
    A county with nothing new is still included when waters there are usually stocked soon
    (its items list is then empty and the email shows only the "Usually stocked soon" list)."""
    soon = soon or {}
    want = defaultdict(set)
    for c, k in units:
        want[c] |= set(KINDS) if k is None else {k}
    out = {}
    for c, kinds in want.items():
        items = [(i, evs) for i, evs in by_county.get(c, []) if i["k"] in kinds]
        due = [1 for i, _ in soon.get(c, []) if i["k"] in kinds]
        if items or due:
            out[c] = ("both" if kinds == set(KINDS) else next(iter(kinds)), items)
    return out


def soon_by_county(events: list[dict], today) -> dict:
    """county -> [(water info, estimate)] usually first stocked in the next 2 weeks and not yet
    stocked this season (scraper/estimates.py). Empty if the page plan isn't there."""
    f = A.SITE / "seo" / "pages.json"
    try:  # an estimate problem must never stop the Friday email
        pages = json.loads(f.read_text())["pages"]
        est = EST.for_pages(pages, events, today)
    except Exception as ex:
        print(f"Coming up section skipped ({ex}).", file=sys.stderr)
        return {}
    info = {v["path"]: v for v in A.load_waters().values()}
    out = defaultdict(list)
    for path, x in EST.coming_up(est, today):
        if path in info:
            i = info[path]
            out[i["county"]].append(({**i, "k": "rivers" if i["kind"] == "river/stream" else "lakes"}, x))
    return dict(out)


# --------------------------------------------------------------------------- content

def span(start: str, end: str) -> str:
    """'Friday morning, Dec 4': when the window starts (Eastern time). The window runs from
    the last digest's send time (Friday morning), so a stocking we saw later that Friday is in
    it. A plain 'Dec 5–11' range hid that day (Dec 11, 2026 email: a Dec 4 posting looked wrong)."""
    a = datetime.fromisoformat(start.replace("Z", "+00:00")).astimezone(ET)
    part = "morning" if a.hour < 12 else "afternoon" if a.hour < 17 else "evening"
    return f"{a.strftime('%A')} {part}, {A.MONTHS[a.month - 1]} {a.day}"


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def compose(got: dict, start: str, end: str, run_date: str, soon: dict | None = None) -> tuple[str, str]:
    """got: county -> (kind label "both"/"lakes"/"rivers", items). soon: soon_by_county()."""
    counties = sorted(got)
    link = "color:#1F5C45;font-weight:600"
    when = span(start, end)

    def towns(evs):
        return list(dict.fromkeys(A.town_name(e["town"]) for e in evs))

    def water(info, evs):
        many = len(towns(evs)) > 1
        rows = "<br>".join(
            f"Stocked {h(A.d_short(e['date']))}{' in ' + h(A.town_name(e['town'])) if many else ''} · "
            f"{h(A.sp(e['species']))} · {h(A.size(e['size_in']))} in · {int(e['qty']):,} fish" for e in evs)
        name = (f'<a href="{h(A.BASE + info["path"])}" style="{link}">{h(info["name"])}</a>' if info["path"]
                else f"<strong>{h(info['name'])}</strong>")
        where = "" if many else f" ({h(', '.join(towns(evs)))})"
        return f'<p style="margin:12px 0 0">{name}{where}<br>{rows}</p>'

    def what(c):  # "Penobscot County" or "rivers and streams in Penobscot County"
        k = got[c][0]
        return f"{c} County" if k == "both" else f"{KIND_TXT[k]} in {c} County"

    def section(c):
        k, items = got[c]
        only = "" if k == "both" else f" · {KIND_TXT[k]} only"
        count = plural(len(items), "water") if items else "nothing new this week"
        head = (f'<p style="margin:22px 0 0;font-size:18px"><strong>{h(c)} County</strong> · '
                f"{count}{only}</p>") if len(counties) > 1 else ""
        return head + "\n".join(water(i, evs) for i, evs in items) + coming(c)

    def coming(c):  # "Usually stocked soon in X County": up to 8 waters usually stocked in the next 2 weeks
        k = got[c][0]
        xs = [(i, x) for i, x in (soon or {}).get(c, []) if k == "both" or i["k"] == k]
        if not xs:
            return ""
        rows = "<br>".join(
            f'<a href="{h(A.BASE + i["path"])}" style="{link}">{h(i["name"])}</a>'
            f"{' (' + h(A.town_name(i['town'])) + ')' if i['town'] else ''} · <span style=\"white-space:nowrap\">usually {h(EST.fmt_range(x))}</span>"
            for i, x in xs[:8])
        page = f'{A.BASE}/{A.ST["slug"]}/{county_slug(c)}-county/'
        more = (f'<br>and <a href="{h(page)}" style="{link}">{len(xs) - 8} more on the {h(c)} County page</a>'
                if len(xs) > 8 else "")
        return (f'<p style="margin:18px 0 0"><strong>Usually stocked soon in {h(c)} County</strong> · '
                f"in the next 2 weeks*</p><p style=\"margin:6px 0 0\">{rows}{more}</p>")

    any_soon = any(coming(c) for c in counties)
    n = {c: len(got[c][1]) for c in counties}
    news = [c for c in counties if n[c]]
    if not news:  # only waters usually stocked soon, no new stockings
        c = counties[0]
        k = got[c][0]
        kind = "" if k == "both" else " (" + KIND_TXT[k] + ")"
        if len(counties) == 1:
            subject = f"Usually stocked soon in {c} County{kind}"
            intro = (f"Nothing new for <strong>{h(c)} County</strong>{h(kind)} on the state's stocking report this week. "
                     "These waters are usually first stocked in the next 2 weeks, going by past years.")
        else:
            subject = "Usually stocked soon: " + (", ".join(counties[:-1]) + " and " + counties[-1] if len(counties) < 4
                                                   else ", ".join(counties[:3]) + f" and {len(counties) - 3} more")
            intro = ("Nothing new on the state's stocking report this week in the counties you follow. "
                     "These waters are usually first stocked in the next 2 weeks, going by past years.")
    elif len(counties) == 1:
        c = counties[0]
        k = got[c][0]
        subject = f"{c} County stocking report{'' if k == 'both' else ' (' + KIND_TXT[k] + ')'}: {plural(n[c], 'water')} this week"
        intro = (f"The state added {plural(n[c], 'water')} {'' if k == 'both' else '(' + KIND_TXT[k] + ') '}in "
                 f"<strong>{h(c)} County</strong> to its stocking report since {h(when)}.")
    else:
        parts = [f"{c} ({n[c]})" for c in news]
        subject = "Weekly stocking report: " + (parts[0] if len(parts) == 1 else
                                                 ", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) < 4
                                                 else ", ".join(parts[:3]) + f" and {len(parts) - 3} more")
        intro = f"Here's every water the state added to its stocking report in the counties you follow since {h(when)}."
    names = [what(c) for c in counties]
    these = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

    support = ""
    if A.CFG.get("support_url"):
        support = (f' Find these emails useful? <a href="{h(A.CFG["support_url"])}">Buy us a lure</a>'
                   " to help cover the costs of running them.")
    est_note = (f' *Usual dates are estimates from past state reports, not a schedule. '
                f'<a href="{h(A.BASE)}/{h(A.ST["slug"])}/#faq-estimates">How we estimate</a>.') if any_soon else ""
    body = f"""<!-- buttondown-editor-mode: fancy -->
<p>{intro}</p>
{chr(10).join(section(c) for c in counties)}
<p style="margin-top:20px">Check the <a href="{h(A.ST['rules_page'])}">special fishing laws</a> for any water before you go.</p>
<p style="font-size:13px;color:#5B655F;border-top:1px solid #E2DED4;padding-top:12px;margin-top:20px">You're getting this Friday email because you asked for {h(these)}. It lists every stocking the state posted to its report this week; the fish may have gone in days or weeks earlier, so check each date. Weeks with nothing new and nothing usually due get no email. Details come from the state's stocking report dated {h(A.d_long(run_date))}. Always confirm in the <a href="{h(A.ST['source_report'])}">official report</a>. {h(A.CFG['brand'])} isn't affiliated with the State of {h(A.ST['name'])}.{est_note}{A.manage_line()}{support}</p>
"""
    return subject, body


# --------------------------------------------------------------------------- main

def read_ledger() -> list[dict]:
    return list(csv.DictReader(LEDGER.open())) if LEDGER.exists() else []


def parse_units(arg: str, by_county: dict, soon: dict | None = None) -> list:
    """'penobscot,hancock:rivers' -> [(county, kind or None)] for counties with stockings or waters due."""
    names = {county_slug(c): c for c in set(by_county) | set(soon or {})}
    out = []
    for x in [x.strip().lower() for x in arg.split(",") if x.strip()]:
        slug, _, k = x.partition(":")
        if slug not in names or (k and k not in KINDS):
            print(f"Skipping {x}: no newly reported stockings or waters due there (try a bigger --days or --now) or unknown kind", file=sys.stderr)
            continue
        out.append((names[slug], k or None))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="print the email for these counties, e.g. penobscot,hancock:rivers; no API")
    ap.add_argument("--draft", help="create an unsent Buttondown draft for these counties")
    ap.add_argument("--days", type=int, default=7, help="window for --preview/--draft (default 7)")
    ap.add_argument("--dry-run", action="store_true", help="show what would send; never sends or records")
    ap.add_argument("--now", help="pretend it's this UTC time (dry runs and previews only)")
    args = ap.parse_args()

    if args.now and not (args.preview or args.draft or args.dry_run):
        print("--now only works with --preview, --draft or --dry-run")
        return 1
    now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else datetime.now(timezone.utc)
    events = load_events(A.DATA)  # size corrections folded in, so a corrected stocking isn't listed twice
    run_date = json.loads((A.DATA / "state.json").read_text())["last_run_date"]
    waters = A.load_waters()

    if args.preview or args.draft:
        start, end = iso(now - timedelta(days=args.days)), iso(now)
        by_county = gather(events, waters, start, end, run_date)
        soon = soon_by_county(events, now.astimezone(ET).date())
        units = parse_units(args.preview or args.draft, by_county, soon)
        got = content(units, by_county, soon)
        if not got:
            print("Nothing to show.", file=sys.stderr)
            return 1
        subject, body = compose(got, start, end, run_date, soon)
        if args.preview:
            print(f"<!-- Subject: {h(subject)} -->\n{body}")
            return 0
        payload = {"subject": "[TEST, don't send to list] " + subject, "body": body, "status": "draft",
                   "archival_mode": "disabled"}
        tids = [A.tag_ids().get(tag(c, k)) for c, k in units]
        if tids and all(tids):
            payload["filters"] = A.tag_filter(tids)
        r = A.api("POST", "/emails", payload)
        print(f"Draft created: {r.get('id')} -> Buttondown > Emails > Drafts\n{subject}")
        return 0

    live = os.environ.get("ALERTS_LIVE", "").lower() == "true" and not args.dry_run
    week = week_of(now)
    if not week:
        print("County digest: not due (sends Friday from 5am ET).")
        return 0
    ledger = read_ledger()
    if any(r["week"] == week and r["county"] == ALL for r in ledger):
        print(f"County digest for the week of {week} already done.")
        return 0

    done = [r["window_end"] for r in ledger if r["county"] == ALL and r["window_end"]]
    start = max(done) if done else iso(now - timedelta(days=7))
    end = iso(now)
    by_county = gather(events, waters, start, end, run_date)
    soon = soon_by_county(events, now.astimezone(ET).date())
    print(f"County digest, week of {week}: window {start} to {end}; {len(by_county)} counties with new "
          f"stockings, {len(soon)} with waters usually stocked soon. Live sending: {live}")

    def mark(status: str, rows: list[dict]) -> None:
        rows.append({"week": week, "county": ALL, "status": status, "window_start": start, "window_end": end,
                     "stockings": sum(len(evs) for items in by_county.values() for _, evs in items),
                     "waters": sum(len(items) for items in by_county.values()), "email_id": "",
                     "recipients": "", "handled_utc": A.now()})
        A.append_csv(LEDGER, LEDGER_FIELDS, rows)

    if not by_county and not soon:
        if live:
            mark("nothing_new", [])
        print("Nothing new and nothing usually due this week; no emails.")
        return 0

    # 1. Who follows each of this week's county tags. Any failure: send nothing, retry next run.
    wt = week_tags(by_county, soon)
    tid_of, follows = {}, defaultdict(set)  # tag -> id; subscriber id -> this week's tags they have
    try:
        for t in sorted(wt):
            tid = A.tag_ids().get(t)
            if not tid:
                continue  # nobody has ever followed it
            tid_of[t] = tid
            for sid in A.followers(t, tid):
                follows[sid].add(t)
    except Exception as ex:
        print(f"Could not list county followers ({ex}). Nothing sent; will retry next run.")
        return 1

    # 2. Group people by exactly which of those tags they have. A group whose tags turn up
    #    nothing (e.g. rivers-only, and only lakes were stocked) gets no email.
    groups = defaultdict(int)
    for ts in follows.values():
        groups[frozenset(ts)] += 1
    plan = {g: content([wt[t] for t in g], by_county, soon) for g in groups}
    plan = {g: got for g, got in plan.items() if got}
    if len(plan) > A.MAX_EMAILS_PER_RUN:
        print(f"ERROR: {len(plan)} different emails needed, over the {A.MAX_EMAILS_PER_RUN} safety cap. Nothing sent.")
        return 1

    if not live:
        for g, got in sorted(plan.items(), key=lambda x: -groups[x[0]]):
            print(f"[dry run] to {groups[g]} ({', '.join(sorted(g))}): {compose(got, start, end, run_date, soon)[0]}")
        for c in sorted(set(by_county) - {wt[t][0] for t in tid_of}):
            print(f"[dry run] {c}: {len(by_county[c])} waters, no followers")
        return 0

    # 3. Send one email per group.
    ids_for, people_for, failed, send_rows = defaultdict(list), defaultdict(int), set(), []
    for g, got in sorted(plan.items(), key=lambda x: (-groups[x[0]], sorted(x[0]))):
        n = groups[g]
        subject, body = compose(got, start, end, run_date, soon)
        others = [tid_of[t] for t in tid_of if t not in g]
        try:
            r = A.api("POST", "/emails", {"subject": subject, "body": body, "status": "about_to_send",
                                           "archival_mode": "disabled",
                                           "filters": A.tag_filter([tid_of[t] for t in g], others)}, live=True)
        except Exception as ex:
            print(f"SEND FAILED for {sorted(g)} ({n} people): {ex}")
            failed |= set(got)
            continue
        eid = r.get("id", "")
        print(f"Sent to {n}: {subject}")
        send_rows.append({"email_id": eid, "sent_utc": A.now(), "waters": " ".join(sorted(g)),
                          "recipients": n, "subject": subject})
        for c in got:
            ids_for[c].append(eid)
            people_for[c] += n

    # 4. Record the week as done (never re-sent: a retry would double-send to groups that got it).
    rows = []
    for c, items in sorted(by_county.items()):
        status = ("partial" if ids_for[c] else "send_failed") if c in failed else (
            "sent" if ids_for[c] else "no_subscribers")
        rows.append({"week": week, "county": c, "status": status, "window_start": start, "window_end": end,
                     "stockings": sum(len(evs) for _, evs in items), "waters": len(items),
                     "email_id": ";".join(ids_for[c]), "recipients": people_for[c], "handled_utc": A.now()})
    mark("failed" if failed else "done", rows)
    A.append_csv(A.SENDS, A.SENDS_FIELDS, send_rows)
    print(f"County digest emails sent: {len(send_rows)} (to {sum(groups[g] for g in plan)} people)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
