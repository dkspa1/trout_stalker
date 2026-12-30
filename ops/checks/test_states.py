"""Test that the site can hold more than one state without touching Maine.

Works in a temp copy: adds a pretend second state (Maine's own data under states/vermont), builds
both, and checks that
  - Maine's pages and files are exactly what they are with Maine alone (bar the shared files that
    are meant to cover every state: the sitemap and the Manage my alerts page)
  - every alert tag on the second state's pages names that state, and none of Maine's do
  - alerts and the Friday email look for the right state's tags
  - tags read back to the right state

  python ops/checks/test_states.py [--keep DIR]     (exit 0 = all pass, ~30 seconds)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scraper"))
import states  # noqa: E402

failed = 0


def ok(name: str, good: bool, detail="") -> None:
    global failed
    failed += not good
    print(f"[{'ok  ' if good else 'FAIL'}] {name}" + (f": {detail}" if detail and not good else ""))


def run(tree: Path, code_or_file: str, state: str = "") -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("SR_STATE", "BUTTONDOWN_API_KEY", "ALERTS_LIVE")}
    if state:
        env["SR_STATE"] = state
    args = [code_or_file] if code_or_file.endswith(".py") else ["-c", code_or_file]
    p = subprocess.run([sys.executable, *args], cwd=tree, env=env, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(f"{code_or_file[:80]} failed:\n{p.stdout[-1500:]}\n{p.stderr[-3000:]}")
    return p.stdout


def files(d: Path) -> dict:
    return {str(f.relative_to(d)): f.read_bytes() for f in d.rglob("*") if f.is_file()}


def test_tags() -> None:
    p = states.parse_tag
    ok("Maine's tags stay as they are", states.State("maine").water_tag("bog-lake-x") == "water:bog-lake-x"
       and states.State("maine").county_tag("Oxford", "lakes") == "county:oxford:lakes")
    cases = {"water:bog-lake-x": ("water", "maine", "bog-lake-x", ""), "county:oxford": ("county", "maine", "oxford", ""),
             "county:oxford:rivers": ("county", "maine", "oxford", "rivers"),
             "water:vermont:bog-lake-x": ("water", "vermont", "bog-lake-x", ""),
             "county:vermont:washington": ("county", "vermont", "washington", ""),
             "county:new-hampshire:coos:lakes": ("county", "new-hampshire", "coos", "lakes"),
             "src:fb-1207": None, "admin": None, "water:": None if p("water:") is None else p("water:")}
    bad = {t: p(t) for t, want in cases.items() if p(t) != want}
    ok("tags read back to the right state, water, county and kind", not bad, bad)


FAKE = r'''
import sys; sys.path.insert(0, "scraper")
import alerts as A
asked = []
A.tag_ids = lambda: asked.append(1) or {}
import county_digest as D
w = next(iter(A.load_waters().values()))
print(A.S.water_tag(w["slug"]), D.tag("Washington", "rivers"), A.DATA.name, w["path"])
'''


def main() -> int:
    test_tags()
    keep = sys.argv[sys.argv.index("--keep") + 1] if "--keep" in sys.argv else ""
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(keep or tmp) / "site2"
        shutil.copytree(ROOT, tree, ignore=shutil.ignore_patterns(".git", "build", "node_modules", "raw", "__pycache__", "runs"))
        for step in ("site/build_seo.py", "site/build_site.py"):
            run(tree, step)
        alone = files(tree / "site" / "build")

        cfg = json.loads((tree / "states" / "maine" / "state.json").read_text())
        cfg["state"].update(slug="vermont", name="Vermont", abbr="VT", agency="Vermont Fish and Wildlife", agency_short="VT F&W")
        cfg.update(data_dir="data/vermont")
        shutil.copytree(tree / "states" / "maine", tree / "states" / "vermont")
        (tree / "states" / "vermont" / "state.json").write_text(json.dumps(cfg))
        shutil.copytree(tree / "data", tree / "data_tmp"); shutil.move(tree / "data_tmp", tree / "data" / "vermont")

        cfg["live"] = False
        (tree / "states" / "vermont" / "state.json").write_text(json.dumps(cfg))
        for step in ("site/build_seo.py", "site/build_site.py"):
            run(tree, step)
        ok("a state that isn't live changes nothing", files(tree / "site" / "build") == alone)

        cfg["live"] = True
        (tree / "states" / "vermont" / "state.json").write_text(json.dumps(cfg))
        for step in ("site/build_seo.py", "site/build_site.py"):
            run(tree, step)
        both = files(tree / "site" / "build")
        shared = {"sitemap.xml", "manage/index.html"}
        moved = sorted(f for f in alone if f not in shared and both.get(f) != alone[f])
        ok("Maine's pages and files are identical with a second state added", not moved, moved[:5])
        n = lambda s: sum(1 for f in both if f.startswith(s + "/") and f.endswith("index.html"))  # noqa: E731
        ok("the second state gets all its pages", n("vermont") == n("maine") > 1000, (n("vermont"), n("maine")))

        def tags(state):  # ids and tags written into that state's pages
            html = "\n".join(b.decode() for f, b in both.items() if f.startswith(state + "/") and f.endswith(".html"))
            return re.findall(r'data-s="([^"]+)"', html), re.findall(r'(?:data-c|name="tag" value|option value)="((?:county|water):[^"]+)"', html)
        ids, tg = tags("vermont")
        bad = [i for i in ids if not i.startswith("vermont:")] + [t for t in tg if (states.parse_tag(t) or "xx")[1] != "vermont"]
        ok(f"all {len(ids) + len(tg):,} alert buttons and tags on its pages name it", ids and tg and not bad, bad[:5])
        ids, tg = tags("maine")
        bad = [i for i in ids if ":" in i] + [t for t in tg if (states.parse_tag(t) or "xx")[1] != "maine"]
        ok(f"none of Maine's {len(ids) + len(tg):,} changed form", ids and tg and not bad, bad[:5])
        sm = both["sitemap.xml"].decode()
        ok("one sitemap lists both", sm.count("/vermont/") > 1000 and sm.count("/maine/") > 1000 and sm.count("<loc>") == len(set(re.findall("<loc>(.*?)</loc>", sm))))
        mg = both["manage/index.html"].decode()
        ok("Manage my alerts covers both", "/maine/waters.json" in mg and "/vermont/waters.json" in mg and 'value="vermont:washington"' in mg and 'value="washington"' in mg)

        vt, me = run(tree, FAKE, "vermont").split(), run(tree, FAKE).split()
        ok("the second state's emails use its tags, data and pages", vt[0].startswith("water:vermont:") and vt[1:3] == ["county:vermont:washington:rivers", "vermont"] and vt[3].startswith("/vermont/"), vt)
        ok("Maine's emails use the original tags", me[0].count(":") == 1 and me[1:3] == ["county:washington:rivers", "data"] and me[3].startswith("/maine/"), me)
    print(f"\n{'all passed' if not failed else str(failed) + ' FAILED'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
