"""Tell Bing (and other IndexNow search engines) which pages changed, so they re-crawl fast.
Bing's index also feeds ChatGPT search, Copilot and DuckDuckGo. Runs after each live publish."""
import json
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "site" / "config.json").read_text())
plan = json.loads((ROOT / "site" / "seo" / "pages.json").read_text())
key, base = CFG.get("indexnow_key"), CFG["base_url"].rstrip("/")
if not key:
    print("No indexnow_key; skipping."); sys.exit(0)
since = (date.fromisoformat(plan["updated"]) - timedelta(days=2)).isoformat()
urls = [base + p["path"] for p in plan["pages"] if p["type"] in ("home", "state", "map") or p.get("lastmod", "") >= since]
body = json.dumps({"host": base.split("//", 1)[1], "key": key, "keyLocation": f"{base}/{key}.txt", "urlList": urls[:10000]}).encode()
req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, method="POST",
                             headers={"Content-Type": "application/json; charset=utf-8"})
try:
    with urllib.request.urlopen(req, timeout=30) as r:
        print(f"IndexNow: {r.status} for {len(urls)} URLs")
except Exception as ex:  # never fail the publish over this
    print(f"IndexNow ping failed: {ex}")
