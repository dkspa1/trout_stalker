"""Map file check: can the site read the zoomable map's file, and is it fast enough?

The map file (maine.pmtiles, built by .github/workflows/map-tiles.yml) lives in Cloudflare R2
at maps.stockingreports.com (option A: public bucket, no Worker). The browser reads small
pieces of it with range requests, so this asks for pieces the same way:

  - the file answers a range request (206) and starts with "PMTiles"   -> else FAIL
  - it allows the site to read it (CORS for https://stockingreports.com) -> else FAIL
  - typical time per piece (median of 8 reads at spread-out spots) > 800 ms -> WARN
    That's the sign to move to option C (a Worker in front, Workers paid plan ~$5/month).

    python ops/checks/check_map.py          # readable
    python ops/checks/check_map.py --json   # for the Monday status email
"""
import argparse
import json
import statistics
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLOW_MS = 800
ORIGIN = "https://stockingreports.com"
ORIGINS = [ORIGIN, "https://stockingreports-preview.pages.dev"]  # live site and private preview


def url() -> str:
    cfg = json.loads((ROOT / "states" / "maine" / "state.json").read_text())
    return cfg.get("map_tiles") or "https://maps.stockingreports.com/maine.pmtiles"


def get(u: str, start: int, end: int, origin: str = ORIGIN):
    req = urllib.request.Request(u, headers={"Range": f"bytes={start}-{end}", "Origin": origin,
                                             "User-Agent": "stockingreports-check/1.0"})
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read()
        ms = (time.perf_counter() - t) * 1000
        return r.status, dict(r.headers), body, ms


def run() -> list[dict]:
    u = url()
    out = []
    try:
        status, hdr, body, _ = get(u, 0, 16383)
    except Exception as ex:
        return [{"id": "map_reachable", "level": "FAIL", "message": f"the map file at {u} couldn't be read ({ex})"}]
    hdr = {k.lower(): v for k, v in hdr.items()}
    ok = status == 206 and body[:7] == b"PMTiles"
    out.append({"id": "map_reachable", "level": "PASS" if ok else "FAIL",
                "message": "the map file answers piece-by-piece reads" if ok
                else f"the map file answered {status} and isn't a PMTiles file"})
    for o in ORIGINS:
        try:
            h2 = {k.lower(): v for k, v in get(u, 0, 16383, o)[1].items()}
        except Exception as ex:
            h2 = {"error": str(ex)}
        allow = h2.get("access-control-allow-origin", "")
        cors = allow in (o, "*")
        out.append({"id": "map_cors", "level": "PASS" if cors else "FAIL",
                    "message": (f"{o} is allowed to read the map file" if cors
                                else f"{o} isn't allowed to read the map file (check the R2 bucket's CORS policy)")
                    + f" [allow-origin={allow or '-'}, vary={h2.get('vary', '-')}, cache={h2.get('cf-cache-status', '-')}]"})
    if not ok:
        return out
    size = int(hdr.get("content-range", "/0").split("/")[-1] or 0)
    times = []
    for i in range(8):  # pieces spread through the file, like a reader zooming around
        start = max(16384, int(size * (i + 0.5) / 8) - 30000)
        try:
            times.append(get(u, start, start + 30000)[3])
        except Exception:
            times.append(20000.0)
    med = statistics.median(times)
    out.append({"id": "map_speed", "level": "WARN" if med > SLOW_MS else "PASS", "ms": round(med),
                "message": f"map pieces load in about {med:.0f} ms" + (
                    f" (over {SLOW_MS} ms: time to consider a Worker in front, about $5/month)" if med > SLOW_MS else "")})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    res = run()
    counts = {k: sum(r["level"] == k for r in res) for k in ("PASS", "WARN", "FAIL")}
    if a.json:
        print(json.dumps({"pass": counts["PASS"], "warn": counts["WARN"], "fail": counts["FAIL"], "checks": res}, indent=2))
    else:
        for r in res:
            print(f"{r['level']:5} {r['message']}")
        print(f"{counts['PASS']} passed, {counts['WARN']} warnings, {counts['FAIL']} failed")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
