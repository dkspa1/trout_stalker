"""Send stocking alert emails through Buttondown.

One email per stocked water, sent only to subscribers tagged "water:<slug>"
(the tag the lake page's "Alert me" form adds).

Safety rules
- Nothing is sent unless the repo variable ALERTS_LIVE is "true". Otherwise the run
  only prints what it would send.
- First run (no data/alerts_sent.csv yet) records every existing stocking as already
  handled, so the backlog never goes out.
- A stocking dated after the report's run date is held until that date arrives.
- Before each send we count the water's tagged subscribers. Zero means no email; a
  failed count means no email (never risk sending to the whole list).
- At most MAX_EMAILS_PER_RUN emails per run.

Test mode: `python scraper/alerts.py --draft <slug>` creates an unsent DRAFT in
Buttondown for that water (latest stockings), to preview in Buttondown > Emails.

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
from names import SPECIES  # noqa: E402

SENT = DATA / "alerts_sent.csv"
SENT_FIELDS = ["event_key", "slug", "status", "handled_utc", "email_id", "recipients"]
API = "https://api.buttondown.com/v1"
MAX_EMAILS_PER_RUN = 60
LOOKBACK_DAYS = 21  # only alert on stockings first seen recently
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

CFG = json.loads((SITE / "config.json").read_text())
ST = CFG["state"]
BASE = CFG["base_url"].rstrip("/")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def key_str(ev: dict) -> str:
    return "|".join(str(x) for x in event_key(ev))


def d_long(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def sp(code: str) -> str:
    return SPECIES.get(code, (code.title(), ""))[0]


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


def tag_filter(tag_id: str) -> dict:
    return {"predicate": "and", "groups": [], "filters": [{"field": "subscriber.tags", "operator": "contains", "value": tag_id}]}


def count_tagged(tag: str, tag_id: str) -> int:
    q = urllib.parse.urlencode({"tag": tag_id, "type": "regular"})
    r = api("GET", f"/subscribers?{q}")
    results = r.get("results", [])
    # Belt and braces: confirm the API really filtered by our tag.
    for s in results:
        tags = [t if isinstance(t, str) else (t.get("id") or t.get("name")) for t in (s.get("tags") or [])]
        if tag not in tags and tag_id not in tags:
            raise RuntimeError(f"subscriber filter for {tag} returned untagged subscribers; refusing to send")
    return int(r.get("count", len(results)))


# --------------------------------------------------------------------------- content

def compose(name: str, town: str, county: str, path: str, evs: list[dict], run_date: str) -> tuple[str, str]:
    """Subject + HTML body (HTML renders the same in every Buttondown editor mode)."""
    from html import escape as h
    fish = sum(int(e["qty"]) for e in evs)
    if len(evs) == 1:
        e = evs[0]
        subject = f"Stocked: {name}, {int(e['qty']):,} {sp(e['species']).lower()}"
    else:
        subject = f"Stocked: {name}, {fish:,} fish in {len(evs)} stockings"
    where = ", ".join(x for x in [town, f"{county} County"] if x)
    url = f"{BASE}{path}"
    th = 'style="text-align:left;padding:6px 10px;border-bottom:1px solid #E2DED4;font-size:13px;color:#5B655F"'
    td = 'style="padding:8px 10px;border-bottom:1px solid #EEEBE4"'
    tdr = 'style="padding:8px 10px;border-bottom:1px solid #EEEBE4;text-align:right"'
    rows = "".join(
        f"<tr><td {td}>{h(d_long(e['date']))}</td><td {td}>{h(sp(e['species']))}</td>"
        f"<td {tdr}>{h(size(e['size_in']))} in</td><td {tdr}>{int(e['qty']):,}</td></tr>" for e in evs)
    support = ""
    if CFG.get("support_url"):
        support = (f' Find these alerts useful? <a href="{h(CFG["support_url"])}">Buy us a coffee</a>'
                   " to help cover the costs of running them.")
    body = f"""<!-- buttondown-editor-mode: fancy -->
<p><strong>{h(name)}</strong> ({h(where)}) was stocked, according to the {h(ST['agency'])} report dated {h(d_long(run_date))}.</p>
<table style="border-collapse:collapse;width:100%;max-width:560px;margin:8px 0 16px">
<thead><tr><th {th}>Date</th><th {th}>Species</th><th {th.replace('text-align:left', 'text-align:right')}>Length</th><th {th.replace('text-align:left', 'text-align:right')}>Fish</th></tr></thead>
<tbody>{rows}</tbody>
</table>
<p><a href="{h(url)}" style="display:inline-block;background:#1F5C45;color:#FFFFFF !important;padding:10px 16px;border-radius:5px;text-decoration:none;font-weight:600"><span style="color:#FFFFFF !important">See {h(name)} and its stocking history</span></a></p>
<p>Check the <a href="{h(ST['rules_page'])}">special fishing laws</a> for this water before you go.</p>
<p style="font-size:13px;color:#5B655F;border-top:1px solid #E2DED4;padding-top:12px;margin-top:20px">You're getting this because you asked for alerts on {h(name)}. Stocking Reports is independent and not affiliated with the {h(ST['agency'])}; always confirm details in the <a href="{h(ST['source_report'])}">official report</a>.{support}</p>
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
                "town": e["towns"][0] if e["towns"] else "", "county": e["county"]}
        for wk, tk in e["row_keys"]:
            out[(wk, tk)] = info
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", help="create an unsent draft for this water slug (test)")
    ap.add_argument("--simulate", help="really send a [TEST] alert for this water slug through the live path "
                                       "(tag lookup, subscriber count, filtered send). Ignores ALERTS_LIVE; records nothing.")
    args = ap.parse_args()

    events = list(csv.DictReader((DATA / "stocking_events.csv").open()))
    run_date = json.loads((DATA / "state.json").read_text())["last_run_date"]
    waters = load_waters()

    if args.draft:
        info = next((v for v in waters.values() if v["slug"] == args.draft), None)
        if not info:
            print(f"No water page with slug {args.draft}")
            return 1
        evs = [e for e in events if waters.get((e["water"], e["town"])) is info]
        evs.sort(key=lambda e: e["date"], reverse=True)
        subject, body = compose(info["name"], info["town"], info["county"], info["path"], evs[:3], run_date)
        tag = f"water:{info['slug']}"
        payload = {"subject": "[TEST, don't send to list] " + subject, "body": body, "status": "draft", "archival_mode": "disabled"}
        try:
            tid = tag_ids().get(tag)
            if not tid:
                tid = api("POST", "/tags", {"name": tag, "color": "#2F7D5B"})["id"]
                print(f"Created tag {tag} ({tid})")
            payload["filters"] = tag_filter(tid)
        except RuntimeError as ex:
            print(f"NOTE: tags unavailable on this Buttondown plan ({ex}). Draft has no audience filter; preview only.")
        r = api("POST", "/emails", payload)
        print(f"Draft created: {r.get('id')} -> check Buttondown > Emails > Drafts\n\n{subject}\n\n{body}")
        return 0

    if args.simulate:
        info = next((v for v in waters.values() if v["slug"] == args.simulate), None)
        if not info:
            print(f"No water page with slug {args.simulate}")
            return 1
        evs = sorted((e for e in events if waters.get((e["water"], e["town"])) is info), key=lambda e: e["date"], reverse=True)[:3]
        tag = f"water:{info['slug']}"
        tid = tag_ids().get(tag)
        if not tid:
            print(f"Tag {tag} doesn't exist yet: no one has subscribed to this water. Nothing sent.")
            return 1
        n = count_tagged(tag, tid)
        print(f"{n} subscriber(s) tagged {tag}")
        if n == 0:
            print("Nothing sent.")
            return 1
        subject, body = compose(info["name"], info["town"], info["county"], info["path"], evs, run_date)
        r = api("POST", "/emails", {"subject": "[TEST] " + subject, "body": body, "status": "about_to_send",
                                     "archival_mode": "disabled", "filters": tag_filter(tid)}, live=True)
        print(f"Sent test {r.get('id')} to {n} subscriber(s) tagged {tag}: {subject}")
        return 0

    live = os.environ.get("ALERTS_LIVE", "").lower() == "true"
    first_run = not SENT.exists()
    sent = {}
    if not first_run:
        sent = {r["event_key"]: r for r in csv.DictReader(SENT.open())}

    new_rows = []
    if first_run:
        for e in events:
            new_rows.append({"event_key": key_str(e), "slug": (waters.get((e["water"], e["town"])) or {}).get("slug", ""),
                             "status": "baseline", "handled_utc": now(), "email_id": "", "recipients": ""})
        print(f"First run: recorded {len(new_rows)} existing stockings as already handled. Nothing sent.")
    else:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        todo = defaultdict(list)
        for e in events:
            k = key_str(e)
            if k in sent or e["first_seen_utc"] < cutoff:
                continue
            if e["date"] > run_date:
                print(f"Holding (dated after report): {e['water']} {e['date']}")
                continue
            info = waters.get((e["water"], e["town"]))
            if not info:
                new_rows.append({"event_key": k, "slug": "", "status": "no_page", "handled_utc": now(), "email_id": "", "recipients": ""})
                continue
            todo[info["slug"]].append((info, e))

        print(f"{len(todo)} waters with new stockings. Live sending: {live}")
        n_sent = 0
        for slug, items in sorted(todo.items()):
            info = items[0][0]
            evs = sorted((e for _, e in items), key=lambda e: e["date"], reverse=True)
            tag = f"water:{slug}"
            subject, body = compose(info["name"], info["town"], info["county"], info["path"], evs, run_date)
            if not live:
                print(f"[dry run] {subject}  -> tag {tag}")
                continue  # not recorded, so it sends once alerts go live (if still recent)
            if n_sent >= MAX_EMAILS_PER_RUN:
                print(f"Per-run cap reached; {slug} waits for next run")
                continue
            try:
                tid = tag_ids().get(tag)
                n = count_tagged(tag, tid) if tid else 0
            except Exception as ex:  # never fall back to an unfiltered send
                print(f"Skip {slug}: could not count subscribers ({ex})")
                continue
            status, email_id = "no_subscribers", ""
            if n > 0:
                r = api("POST", "/emails", {"subject": subject, "body": body, "status": "about_to_send",
                                             "archival_mode": "disabled", "filters": tag_filter(tid)}, live=True)
                status, email_id = "sent", r.get("id", "")
                n_sent += 1
                print(f"Sent to {n}: {subject}")
            for e in evs:
                new_rows.append({"event_key": key_str(e), "slug": slug, "status": status, "handled_utc": now(),
                                 "email_id": email_id, "recipients": n})
        print(f"Emails sent this run: {n_sent}")

    if new_rows:
        write_header = not SENT.exists()
        with SENT.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=SENT_FIELDS)
            if write_header:
                w.writeheader()
            w.writerows(new_rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
