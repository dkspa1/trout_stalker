"""What do anglers search for when they look for stocking info?

1. Google autocomplete suggestions for seed phrases (what people actually type).
2. Google Trends relative interest (Maine and US), if Trends allows the request.

Output: data/research/search_autocomplete.csv, data/research/search_trends.json
"""

from __future__ import annotations

import csv
import json
import string
import sys
import time
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parent.parent / "data" / "research"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}

SEEDS = [
    "maine trout stocking", "maine fish stocking", "maine stocking report", "maine stocked ponds",
    "maine ifw stocking", "trout stocking", "fish stocking", "stocking report", "trout stocking report",
    "stocked ponds", "stocked trout", "stocked lakes", "where are trout stocked", "where to fish stocked trout",
    "what's stocked", "whats stocked", "newly stocked", "recently stocked", "just stocked",
    "trout stocking near me", "stocked ponds near me", "ice fishing stocked", "fall trout stocking",
    "nh trout stocking", "mass trout stocking", "stocked",
]
ALPHA_SEEDS = ["maine trout stocking", "trout stocking", "stocked ponds", "maine stocking"]


def suggest(q: str) -> list[str]:
    for attempt in range(3):
        try:
            r = requests.get(
                "https://suggestqueries.google.com/complete/search",
                params={"client": "firefox", "hl": "en", "gl": "us", "q": q},
                headers=UA, timeout=20,
            )
            if r.status_code == 200:
                return r.json()[1]
        except Exception:
            pass
        time.sleep(2 * (attempt + 1))
    return []


def autocomplete() -> None:
    rows = []
    queries = [(s, s) for s in SEEDS] + [(s, f"{s} {c}") for s in ALPHA_SEEDS for c in string.ascii_lowercase]
    for seed, q in queries:
        for rank, sug in enumerate(suggest(q), 1):
            rows.append({"seed": seed, "query": q, "rank": rank, "suggestion": sug})
        time.sleep(0.4)
    with (OUT / "search_autocomplete.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["seed", "query", "rank", "suggestion"])
        w.writeheader()
        w.writerows(rows)
    print(f"autocomplete: {len(rows)} suggestions")


def trends() -> None:
    result = {}
    try:
        from pytrends.request import TrendReq
    except Exception as e:
        result["error"] = f"pytrends not installed: {e}"
        (OUT / "search_trends.json").write_text(json.dumps(result, indent=2))
        return
    groups = {
        "core_terms": ["trout stocking", "fish stocking", "stocking report", "stocked ponds", "stocked trout"],
        "brand_phrases": ["trout stocking", "whats stocked", "newly stocked", "recently stocked", "just stocked"],
    }
    for geo in ("US-ME", "US"):
        for gname, kw in groups.items():
            key = f"{geo}:{gname}"
            for attempt in range(3):
                try:
                    py = TrendReq(hl="en-US", tz=300, timeout=(10, 30))
                    py.build_payload(kw, timeframe="today 5-y", geo=geo)
                    df = py.interest_over_time()
                    if df is not None and not df.empty:
                        df = df.drop(columns=[c for c in df.columns if c == "isPartial"])
                        result[key] = {
                            "mean": {k: round(float(df[k].mean()), 1) for k in kw},
                            "by_month": {k: {str(m): round(float(v), 1) for m, v in df[k].groupby(df.index.month).mean().items()} for k in kw},
                        }
                        if gname == "core_terms":
                            try:
                                rq = py.related_queries()
                                result[key]["related_top"] = {
                                    k: (rq[k]["top"].head(15).to_dict("records") if rq.get(k) and rq[k]["top"] is not None else [])
                                    for k in kw
                                }
                            except Exception as e:
                                result[key]["related_error"] = str(e)[:200]
                    break
                except Exception as e:
                    result[key] = {"error": str(e)[:200]}
                    time.sleep(20 * (attempt + 1))
            time.sleep(10)
    (OUT / "search_trends.json").write_text(json.dumps(result, indent=2, default=str))
    print("trends:", list(result.keys()))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    autocomplete()
    trends()
    return 0


if __name__ == "__main__":
    sys.exit(main())
