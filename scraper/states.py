"""Which state is this run about, and where are its files?

Every script asks this module instead of assuming Maine. Each state has a folder, states/<slug>/:
  state.json   its settings (name, agency, links, map file, where its data lives, live or not)
  fetch.py     downloads its report      } same function names in every state, so
  parse.py     turns it into rows        } scraper/run.py doesn't care which it is
See states/README.md for adding one.

One run handles one state. SR_STATE picks it (default: maine), e.g.
  SR_STATE=vermont python scraper/run.py

Alert tags in Buttondown. Maine came first and its subscribers' tags have no state in them. They stay
that way for good, so nobody ever has to be moved. Every other state's tags name the state:
  water:<slug>            county:<county>[:lakes|:rivers]             Maine
  water:vermont:<slug>    county:vermont:<county>[:lakes|:rivers]     Vermont
The part after "water:" is a water's id. picks.js (SRPicks.id) and worker/src/index.js follow the same rule.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATES = ROOT / "states"
PRIMARY = "maine"  # its tags have no prefix, and its build writes the site-wide pages
KINDS = ("lakes", "rivers")


def county_slug(name: str) -> str:
    return name.strip().lower().replace(" ", "-")


class State:
    def __init__(self, slug: str):
        self.slug = slug
        self.dir = STATES / slug
        f = self.dir / "state.json"
        if not f.exists():
            raise SystemExit(f"No such state: {slug} (expected {f.relative_to(ROOT)})")
        self.cfg = json.loads(f.read_text())
        if self.cfg["state"]["slug"] != slug:
            raise SystemExit(f"{f.relative_to(ROOT)} says its slug is {self.cfg['state']['slug']!r}, not {slug!r}")
        self.name = self.cfg["state"]["name"]
        self.live = bool(self.cfg.get("live"))
        self.primary = slug == PRIMARY
        self.data = ROOT / self.cfg["data_dir"]
        self.ref = self.data / "reference"
        self.overrides = ROOT / self.cfg["overrides_dir"]
        self.town_names = ROOT / self.cfg["town_names"]
        self.seo = ROOT / "site" / "seo" if self.primary else ROOT / "site" / "seo" / slug
        self.plan = self.seo / "pages.json"
        self.prefix = "" if self.primary else slug + ":"

    # ---- alert tags
    def water_tag(self, slug: str) -> str:
        return f"water:{self.prefix}{slug}"

    def county_tag(self, county: str, kind: str | None = None) -> str:
        return f"county:{self.prefix}{county_slug(county)}" + (f":{kind}" if kind else "")


def parse_tag(tag: str) -> tuple[str, str, str, str] | None:
    """'county:vermont:orange:lakes' -> ('county', 'vermont', 'orange', 'lakes'). None if it isn't an alert tag."""
    what, *rest = str(tag).split(":")
    if what not in ("water", "county") or not rest:
        return None
    kind = rest.pop() if what == "county" and len(rest) > 1 and rest[-1] in KINDS else ""
    if len(rest) == 1:
        return what, PRIMARY, rest[0], kind
    if len(rest) == 2 and rest[0] != PRIMARY:
        return what, rest[0], rest[1], kind
    return None


def all_states() -> list[State]:
    """Every state with a folder, the primary one first."""
    found = [State(f.parent.name) for f in sorted(STATES.glob("*/state.json"))]
    return sorted(found, key=lambda s: (not s.primary, s.slug))


def live_states() -> list[State]:
    return [s for s in all_states() if s.live]


S = State(os.environ.get("SR_STATE") or PRIMARY)
if str(S.dir) not in sys.path:
    sys.path.insert(0, str(S.dir))  # so "from fetch import ..." finds this state's reader


def config() -> dict:
    """Site-wide settings (site/config.json) plus this state's."""
    return {**json.loads((ROOT / "site" / "config.json").read_text()), "state": S.cfg["state"],
            "map_tiles": S.cfg.get("map_tiles", "")}


def run_all(main, script: str, primary_last: bool = False) -> int:
    """Run a build step for every live state. The primary one runs here and does the site-wide files;
    each other state runs on its own. With SR_STATE set, only that state runs."""
    others = [] if os.environ.get("SR_STATE") else [s for s in live_states() if not s.primary]

    def rest() -> int:
        return max([subprocess.run([sys.executable, script], env={**os.environ, "SR_STATE": s.slug}).returncode
                    for s in others], default=0)
    if primary_last:
        return rest() or main()
    return main() or rest()
