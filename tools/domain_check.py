"""Check whether candidate domain names are registered, using RDAP (the
registries' official lookup service). HTTP 404 = no registration found
(likely available; premium/reserved names can still cost more).

Output: data/research/domains.csv
"""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import requests

NAMES = [
    # Stocked-centric, state-neutral
    "stocked", "getstocked", "juststocked", "freshlystocked", "whatsstocked", "stockedtoday",
    "stockedwaters", "stockedponds", "stockedlakes", "stockeddaily", "stockedalert", "stockedalerts",
    "troutstocked", "stockedtrout", "stockedfish", "pondstocked", "lakestocked", "newlystocked",
    "stockednow", "stockedreport", "stockingreport", "stockingalerts", "stockingalert", "stockwatchfish",
    "stockedmap", "wherestocked", "gostocked", "stockedup", "thestocked", "stockedfishing",
    # Maine-flavored
    "stockedmaine", "stockedme", "mainestocked", "mainestockings", "mainetroutstocking",
    # Stalk puns
    "troutstalker", "stockstalker", "stockingstalker", "stalkthestock",
]
TLDS = ["com", "fish", "app", "co"]
UA = {"User-Agent": "trout_stalker domain research"}


def check(domain: str) -> str:
    tld = domain.rsplit(".", 1)[1]
    url = f"https://rdap.verisign.com/com/v1/domain/{domain}" if tld == "com" else f"https://rdap.org/domain/{domain}"
    for attempt in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=30, allow_redirects=True)
            if r.status_code == 404:
                return "available"
            if r.status_code == 200:
                return "taken"
            if r.status_code == 429:
                time.sleep(10)
                continue
            return f"unknown ({r.status_code})"
        except Exception as e:
            last = str(e)[:60]
            time.sleep(3)
    return f"error ({last})"


def main() -> int:
    out = Path(__file__).resolve().parent.parent / "data" / "research" / "domains.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for n in NAMES:
        for t in TLDS:
            if t != "com" and n not in {
                "stocked", "getstocked", "juststocked", "freshlystocked", "whatsstocked", "troutstocked",
                "stockedtrout", "stockedmaine", "troutstalker", "stockstalker", "stockedwaters", "stockedalerts",
            }:
                continue  # check other TLDs only for the strongest names
            d = f"{n}.{t}"
            status = check(d)
            rows.append({"domain": d, "status": status})
            print(d, status)
            time.sleep(0.6)
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["domain", "status"])
        w.writeheader()
        w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
