"""Send stocking alert emails through Buttondown.

One email per person per run (a digest). Each subscriber gets a single email that
covers every water they follow that has new stockings, never one email per water.
Followers are the subscribers tagged "water:<slug>" (the tag the "Alert me" form adds).

How the digest is sent (Buttondown only sends to filtered groups, not to one person):
- List the followers of every stocked water, then group subscribers by exactly which
  stocked waters they follow. Each group gets one email, filtered to "has all of these
  water tags AND none of the other stocked water tags", so every subscriber lands in
  exactly one group.

Safety rules
- Nothing is sent unless the repo variable ALERTS_LIVE is "true". Otherwise the run
  only prints what it would send.
- First run (no data/alerts_sent.csv yet) records every existing stocking as already
  handled, so the backlog never goes out.
- A stocking dated after the report's run date is held until that date arrives.
- Every send is filtered by water tags. If listing followers fails for any water,
  nothing is sent this run (it retries next run); we never fall back to an
  unfiltered send.
- More than MAX_EMAILS_PER_RUN groups in one run means something is off: nothing is
  sent and the run fails loudly.

Test mode: `python scraper/alerts.py --draft <slug>[,<slug>...]` creates an unsent
DRAFT in Buttondown (latest stockings for each water) to preview in Buttondown >
Emails. Give two or more slugs to preview the combined email.

Needs env BUTTONDOWN_API_KEY (GitHub secret).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SITE = ROOT / "site"
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(SITE))

from run import event_key  # noqa: E402
from events import load_events, stocking_key  # noqa: E402
from names import SPECIES, town_name  # noqa: E402

SENT = DATA / "alerts_sent.csv"
SENT_FIELDS = ["event_key", "slug", "status", "handled_utc", "email_id", "recipients"]
API = "https://api.buttondown.com/v1"
SENDS = DATA / "alert_emails.csv"  # one row per email actually sent
SENDS_FIELDS = ["email_id", "sent_utc", "waters", "recipients", "subject"]
MAX_EMAILS_PER_RUN = 150
LOOKBACK_DAYS = 21  # only alert on stockings first seen recently
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

CFG = json.loads((SITE / "config.json").read_text())
ST = CFG["state"]
BASE = CFG["base_url"].rstrip("/")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def key_str(ev: dict) -> str:
    # A stocking whose size the state later corrected keeps its original key, so it
    # matches what was already handled and never alerts twice (see events.py).
    return "|".join(str(x) for x in event_key({**ev, "size_in": ev.get("size_in_first") or ev["size_in"]}))


def d_long(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def sp(code: str) -> str:
    return SPECIES.get(code, (code.title(), ""))[0]


def d_short(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}"


NUM = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]


def manage_line() -> str:
    """'Manage my alerts' link for email footers, once the manage page is live (manage_api in config).
    Buttondown fills in {{ subscriber.id }} for each reader, so the link opens only their own choices."""
    if not CFG.get("manage_api"):
        return ""
    url = BASE + "/manage/#{{ subscriber.id }}"
    return (f' <a href="{url}">Manage my alerts</a> to drop or add waters and counties.')


def possessive(name: str) -> str:
    return name + ("'" if name.endswith("s") else "'s")


def size(x: str) -> str:
    f = float(x)
    return f"{int(f)}" if f.is_integer() else f"{f}"


# --------------------------------------------------------------------------- Buttondown

def api(method: str, path: str, body: dict | None = None, live: bool = False) -> dict:
    key = os.environ.get("BUTTONDOWN_API_KEY", "")
    if not key:
        raise RuntimeError("BUTTONDOWN_API_KEY is not set")
    headers = {"Authorization": f"Token {key}", "Content-Type": "application/json", "Accept": "application/json"}
    if live:
        headers["X-Buttondown-Live-Dangerously"] = "true"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path} -> {e.code}: {e.read()[:400]!r}") from None


_TAGS: dict | None = None


def tag_ids() -> dict:
    """Tag name -> Buttondown tag id (tags only exist once someone has used them)."""
    global _TAGS
    if _TAGS is None:
        _TAGS, page = {}, "/tags"
        while page:
            r = api("GET", page)
            for t in r.get("results", []):
                _TAGS[t["name"]] = t["id"]
            nxt = r.get("next")
            page = nxt.replace(API, "") if nxt else None
    return _TAGS


def tag_filter(include: list[str], exclude: list[str] = ()) -> dict:
    """Subscribers who have every `include` tag and none of the `exclude` tags."""
    f = [{"field": "subscriber.tags", "operator": "contains", "value": t} for t in include]
    f += [{"field": "subscriber.tags", "operator": "not_contains", "value": t} for t in exclude]
    return {"predicate": "and", "groups": [], "filters": f}


def followers(tag: str, tag_id: str) -> set[str]:
    """Ids of confirmed subscribers tagged `tag` (all pages)."""
    names = {v: k for k, v in tag_ids().items()}
    out, page = set(), "/subscribers?" + urllib.parse.urlencode({"tag": tag_id, "type": "regular"})
    while page:
        r = api("GET", page)
        for sub in r.get("results", []):
            tags = set()
            for t in sub.get("tags") or []:
                v = t if isinstance(t, str) else (t.get("name") or t.get("id"))
                tags.add(names.get(v, v))
            # Belt and braces: confirm the API really filtered by our tag.
            if tag not in tags and tag_id not in tags:
                raise RuntimeError(f"subscriber filter for {tag} returned untagged subscribers; refusing to send")
            out.add(sub["id"])
        nxt = r.get("next")
        page = nxt.replace(API, "") if nxt else None
    return out


# --------------------------------------------------------------------------- content

def compose(items: list[tuple[dict, list[dict]]], run_date: str) -> tuple[str, str]:
    """Subject + HTML body for one email covering one or more waters.

    items: (water info, its new stockings). HTML renders the same in every Buttondown
    editor mode.
    """
    from html import escape as h
    items = sorted(items, key=lambda x: x[0]["name"])
    names = [i["name"] for i, _ in items]
    n = len(items)
    link = "color:#1F5C45;font-weight:600"

    def towns(evs: list[dict]) -> list[str]:
        return list(dict.fromkeys(town_name(e["town"]) for e in sorted(evs, key=lambda e: e["date"], reverse=True)))

    def where(i: dict, evs: list[dict]) -> str:
        # The towns these stockings were made in, not the water's biggest town: a river
        # stocked in Minot must not read as Auburn.
        t = ", ".join(towns(evs)) or i["town"]
        return ", ".join(x for x in [t, f"{i['county']} County" if i["county"] else ""] if x)

    def lines(evs: list[dict]) -> str:
        evs = sorted(evs, key=lambda e: e["date"], reverse=True)
        many = len(towns(evs)) > 1  # name the town on each line when they differ
        return "<br>".join(
            f"Stocked {h(d_short(e['date']))}{' in ' + h(town_name(e['town'])) if many else ''} · {h(sp(e['species']))} · "
            f"{h(size(e['size_in']))} in · {int(e['qty']):,} fish"
            for e in evs)

    if n == 1:
        info, evs = items[0]
        subject = f"New stocking reported at {info['name']}"
        url = f"{BASE}{info['path']}"
        main = f"""<p>The state just reported a new stocking at <strong>{h(info['name'])}</strong> ({h(where(info, evs))}).</p>
<p>{lines(evs)}</p>
<p><a href="{h(url)}" style="display:inline-block;background:#1F5C45;color:#FFFFFF !important;padding:10px 16px;border-radius:5px;text-decoration:none;font-weight:600"><span style="color:#FFFFFF !important">See {h(possessive(info['name']))} stocking history</span></a></p>"""
        these = "this water"
    else:
        if n == 2:
            subject = f"New stockings reported at 2 of your waters: {names[0]} and {names[1]}"
        else:
            subject = f"New stockings reported at {n} of your waters: {names[0]}, {names[1]} and {n - 2} more"
        count = NUM[n] if n < len(NUM) else str(n)
        sections = "\n".join(
            f"""<p style="margin:18px 0 0"><strong>{h(i['name'])}</strong> ({h(where(i, evs))})<br>
{lines(evs)}<br>
<a href="{h(BASE + i['path'])}" style="{link}">See {h(possessive(i['name']))} stocking history</a></p>"""
            for i, evs in items)
        main = f"<p>The state just reported new stockings at {count.lower()} of the waters you follow.</p>\n{sections}"
        these = "these waters"

    support = ""
    if CFG.get("support_url"):
        support = (f' Find these alerts useful? <a href="{h(CFG["support_url"])}">Buy us a lure</a>'
                   " to help cover the costs of running them.")
    body = f"""<!-- buttondown-editor-mode: fancy -->
{main}
<p style="margin-top:18px">Check the <a href="{h(ST['rules_page'])}">special fishing laws</a> for {these} before you go.</p>
<p style="font-size:13px;color:#5B655F;border-top:1px solid #E2DED4;padding-top:12px;margin-top:20px">You're getting this because you asked for alerts on {these}. We email as soon as the state posts a stocking to its report, which can be days or weeks after the fish go in. Details come from the state's stocking report dated {h(d_long(run_date))}. Always confirm in the <a href="{h(ST['source_report'])}">official report</a>. {h(CFG['brand'])} isn't affiliated with the State of {h(ST['name'])}.{manage_line()}{support}</p>
"""
    return subject, body


# --------------------------------------------------------------------------- main

def load_waters() -> dict:
    """(water, town) report row -> water page info."""
    plan = json.loads((SITE / "seo" / "pages.json").read_text())
    out = {}
    for p in plan["pages"]:
        if p["type"] != "water":
            continue
        e = p["entity"]
        info = {"slug": p["path"].strip("/").split("/")[-1], "path": p["path"], "name": e["name"],
                "town": e["towns"][0] if e["towns"] else "", "county": e["county"], "kind": e["kind"]}
        for wk, tk in e["row_keys"]:
            out[(wk, tk)] = info
    return out


def latest_for(slugs: str, waters: dict, events: list[dict]) -> list[tuple[dict, list[dict]]] | None:
    """Test helper: (info, latest 3 stockings) for each comma-separated slug."""
    items = []
    for slug in [x.strip() for x in slugs.split(",") if x.strip()]:
        info = next((v for v in waters.values() if v["slug"] == slug), None)
        if not info:
            print(f"No water page with slug {slug}")
            return None
        evs = sorted((e for e in events if waters.get((e["water"], e["town"])) is info), key=lambda e: e["date"], reverse=True)
        items.append((info, evs[:3]))
    return items


def append_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    if not rows:
        return
    write_header = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if write_header:
            w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", help="create an unsent draft for these water slugs, comma-separated (test)")
    ap.add_argument("--simulate", help="really send a [TEST] alert for these water slugs (comma-separated) to "
                                       "subscribers who follow all of them, through the live path. "
                                       "Ignores ALERTS_LIVE; records nothing.")
    args = ap.parse_args()

    events = load_events(DATA)
    run_date = json.loads((DATA / "state.json").read_text())["last_run_date"]
    waters = load_waters()

    if args.draft:
        items = latest_for(args.draft, waters, events)
        if not items:
            return 1
        subject, body = compose(items, run_date)
        payload = {"subject": "[TEST, don't send to list] " + subject, "body": body, "status": "draft", "archival_mode": "disabled"}
        try:
            tids = []
            for info, _ in items:
                tag = f"water:{info['slug']}"
                tid = tag_ids().get(tag)
                if not tid:
                    tid = api("POST", "/tags", {"name": tag, "color": "#2F7D5B"})["id"]
                    print(f"Created tag {tag} ({tid})")
                tids.append(tid)
            payload["filters"] = tag_filter(tids)
        except RuntimeError as ex:
            print(f"NOTE: tags unavailable on this Buttondown plan ({ex}). Draft has no audience filter; preview only.")
        r = api("POST", "/emails", payload)
        print(f"Draft created: {r.get('id')} -> check Buttondown > Emails > Drafts\n\n{subject}\n\n{body}")
        if len(items) > 1 and "filters" in payload:
            # Exercise the "doesn't have tag" filter the digest relies on: followers of the
            # first water who follow none of the others.
            s1, b1 = compose(items[:1], run_date)
            r = api("POST", "/emails", {"subject": "[TEST, exclusion check] " + s1, "body": b1, "status": "draft",
                                         "archival_mode": "disabled", "filters": tag_filter(tids[:1], tids[1:])})
            print(f"Exclusion-check draft created: {r.get('id')} (audience: followers of {items[0][0]['name']} only)")
        return 0

    if args.simulate:
        items = latest_for(args.simulate, waters, events)
        if not items:
            return 1
        tids, people = [], None
        for info, _ in items:
            tag = f"water:{info['slug']}"
            tid = tag_ids().get(tag)
            if not tid:
                print(f"Tag {tag} doesn't exist yet: no one has subscribed to this water. Nothing sent.")
                return 1
            tids.append(tid)
            ids = followers(tag, tid)
            people = ids if people is None else people & ids
        print(f"{len(people)} subscriber(s) follow all of: {args.simulate}")
        if not people:
            print("Nothing sent.")
            return 1
        subject, body = compose(items, run_date)
        r = api("POST", "/emails", {"subject": "[TEST] " + subject, "body": body, "status": "about_to_send",
                                     "archival_mode": "disabled", "filters": tag_filter(tids)}, live=True)
        print(f"Sent test {r.get('id')} to {len(people)} subscriber(s): {subject}")
        return 0

    live = os.environ.get("ALERTS_LIVE", "").lower() == "true"
    first_run = not SENT.exists()
    sent = {}
    if not first_run:
        sent = {r["event_key"]: r for r in csv.DictReader(SENT.open())}

    if first_run:
        rows = [{"event_key": key_str(e), "slug": (waters.get((e["water"], e["town"])) or {}).get("slug", ""),
                 "status": "baseline", "handled_utc": now(), "email_id": "", "recipients": ""} for e in events]
        append_csv(SENT, SENT_FIELDS, rows)
        print(f"First run: recorded {len(rows)} existing stockings as already handled. Nothing sent.")
        return 0

    new_rows = []
    cutoff = (datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    todo = defaultdict(list)  # slug -> new stockings
    info_of = {}
    handled = {tuple(k.split("|")[:4]) for k in sent}  # water|town|species|date already alerted or recorded
    for e in events:
        k = key_str(e)
        if k in sent or e["first_seen_utc"] < cutoff:
            continue
        if tuple(str(x) for x in stocking_key(e)) in handled:
            # the state edited the count or size, or split the row: same stocking, no new email
            new_rows.append({"event_key": k, "slug": "", "status": "edited", "handled_utc": now(), "email_id": "", "recipients": ""})
            continue
        if e["date"] > run_date:
            print(f"Holding (dated after report): {e['water']} {e['date']}")
            continue
        info = waters.get((e["water"], e["town"]))
        if not info:
            new_rows.append({"event_key": k, "slug": "", "status": "no_page", "handled_utc": now(), "email_id": "", "recipients": ""})
            continue
        todo[info["slug"]].append(e)
        info_of[info["slug"]] = info

    print(f"{len(todo)} waters with new stockings. Live sending: {live}")
    if not live:
        for slug in sorted(todo):
            print(f"[dry run] new stockings at {info_of[slug]['name']} -> followers of water:{slug}")
        append_csv(SENT, SENT_FIELDS, new_rows)  # no_page rows only; the rest send once alerts go live
        return 0

    # 1. Who follows each stocked water. Any failure here: send nothing, retry next run.
    tid_of, follows = {}, defaultdict(set)  # slug -> tag id; subscriber id -> stocked slugs they follow
    try:
        for slug in sorted(todo):
            tag = f"water:{slug}"
            tid = tag_ids().get(tag)
            if not tid:
                continue  # nobody has ever followed it
            tid_of[slug] = tid
            for sid in followers(tag, tid):
                follows[sid].add(slug)
    except Exception as ex:  # never fall back to an unfiltered send
        print(f"Could not list followers ({ex}). Nothing sent; will retry next run.")
        append_csv(SENT, SENT_FIELDS, new_rows)
        return 1

    # 2. Group people by exactly which stocked waters they follow: one email per group.
    groups = defaultdict(int)
    for slugs in follows.values():
        groups[frozenset(slugs)] += 1
    if len(groups) > MAX_EMAILS_PER_RUN:
        print(f"ERROR: {len(groups)} different emails needed, over the {MAX_EMAILS_PER_RUN} safety cap. Nothing sent.")
        append_csv(SENT, SENT_FIELDS, new_rows)
        return 1

    # 3. Send.
    ids_for, people_for, failed = defaultdict(list), defaultdict(int), set()
    send_rows = []
    for group, n in sorted(groups.items(), key=lambda g: (-g[1], sorted(g[0]))):
        items = [(info_of[s], todo[s]) for s in group]
        others = [tid_of[s] for s in tid_of if s not in group]
        subject, body = compose(items, run_date)
        try:
            r = api("POST", "/emails", {"subject": subject, "body": body, "status": "about_to_send", "archival_mode": "disabled",
                                         "filters": tag_filter([tid_of[s] for s in group], others)}, live=True)
        except Exception as ex:
            print(f"SEND FAILED for {sorted(group)} ({n} people): {ex}")
            failed |= group
            continue
        eid = r.get("id", "")
        print(f"Sent to {n}: {subject}")
        send_rows.append({"email_id": eid, "sent_utc": now(), "waters": " ".join(sorted(group)), "recipients": n, "subject": subject})
        for s in group:
            ids_for[s].append(eid)
            people_for[s] += n

    # 4. Record every stocking as handled (no automatic resend: a retry would double-send to
    #    the groups that already got it). Failures show up in the weekly status email.
    for slug, evs in todo.items():
        if slug in failed:
            status = "partial" if ids_for[slug] else "send_failed"
        else:
            status = "sent" if ids_for[slug] else "no_subscribers"
        for e in evs:
            new_rows.append({"event_key": key_str(e), "slug": slug, "status": status, "handled_utc": now(),
                             "email_id": ";".join(ids_for[slug]), "recipients": people_for[slug]})
    append_csv(SENT, SENT_FIELDS, new_rows)
    append_csv(SENDS, SENDS_FIELDS, send_rows)
    print(f"Emails sent this run: {len(send_rows)} (to {sum(groups.values())} people)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
