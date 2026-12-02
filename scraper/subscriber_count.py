"""Count active Buttondown subscribers for the sign-up cap.

Writes site/subscriber_count.json ({"count": N, "checked_utc": ...}), which
site/build_site.py reads: at or above `subscriber_cap` in site/config.json the
lake-page forms switch to the waitlist. Runs in the "Publish website" workflow.
If the count can't be read, the file isn't written and forms stay open.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "site" / "subscriber_count.json"


def count(kind: str, key: str) -> int:
    req = urllib.request.Request(f"https://api.buttondown.com/v1/subscribers?type={kind}",
                                 headers={"Authorization": f"Token {key}", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return int(json.loads(r.read())["count"])


def main() -> int:
    key = os.environ.get("BUTTONDOWN_API_KEY", "")
    if not key:
        print("No BUTTONDOWN_API_KEY; skipping (forms stay open).")
        return 0
    try:
        # Confirmed subscribers plus people who signed up but haven't clicked confirm yet.
        n = count("regular", key) + count("unactivated", key)
    except Exception as ex:
        print(f"Couldn't read subscriber count ({ex}); forms stay open.")
        return 0
    OUT.write_text(json.dumps({"count": n, "checked_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}))
    print(f"Subscribers: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
