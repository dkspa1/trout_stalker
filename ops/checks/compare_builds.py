"""Before-and-after check for any change to the site: what else did it move?

A change can be right where it's made and break something somewhere else. This
builds the site twice from the SAME data, once with the code on main (before)
and once with your working copy (after), so any difference comes from the code
change alone. Then it compares the two builds.

Checks:
  addresses_kept     no page address disappears (a removed address breaks links,
                     search listings and, for a water page, its subscribers' alerts)
  addresses_added    new addresses, listed so they're intentional
  totals_unchanged   fish, stockings and waters on every page stay the same,
                     or the change is listed for you to explain
  search_text        page titles and search descriptions that changed
  subscribers_kept   every water:<slug> alert tag still has a page (only with
                     BUTTONDOWN_API_KEY set; otherwise judged from page addresses)
  no_new_problems    check_site.py finds nothing on "after" it didn't on "before"

Usage:
  python ops/checks/compare_builds.py                  # main vs your working copy
  python ops/checks/compare_builds.py --base HEAD~1    # a different "before"
  python ops/checks/compare_builds.py --before DIR --after DIR   # two built sites (tests)
  python ops/checks/compare_builds.py --json

Exit code: 0 = no FAILs, 1 = at least one FAIL.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
CHECKS = Path(__file__).resolve().parent
SHOW = 8
STEPS = ["scraper/match_waters.py", "site/build_seo.py", "site/build_site.py"]
SKIP = {".git", "site/build", "data/raw", "__pycache__", ".venv"}

results: list[dict] = []


def check(cid, level, msg, **details):
    results.append({"id": cid, "level": level, "message": msg, **({"details": details} if details else {})})


def sh(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(f"Failed in {cwd}: {' '.join(map(str, cmd))}\n{p.stdout[-800:]}{p.stderr[-800:]}")
    return p.stdout


def copy_tree(src: Path, dst: Path):
    def ignore(d, names):
        rel = Path(d).relative_to(src)
        return {n for n in names if n in SKIP or str(rel / n) in SKIP}
    shutil.copytree(src, dst, ignore=ignore, dirs_exist_ok=True)


def build(tree: Path):
    """Use today's data in this copy of the code, then build it."""
    shutil.rmtree(tree / "data", ignore_errors=True)
    copy_tree(ROOT / "data", tree / "data")
    for f in ("site/subscriber_count.json",):
        if (ROOT / f).exists():
            shutil.copy2(ROOT / f, tree / f)
    for step in STEPS:
        sh([sys.executable, step], tree)
    return tree / "site" / "build"


def num(text):
    m = re.search(r"\d[\d,]*", text or "")
    return int(m.group().replace(",", "")) if m else None


def fmt(n) -> str:
    return f"{n:,}" if isinstance(n, int) else str(n)


def changed(old: str, new: str) -> str:
    """Show just the words that changed: '... 27 waters and [81,405 -> 80,655] fish in ...'."""
    o, n = old.split(), new.split()
    i = 0
    while i < min(len(o), len(n)) and o[i] == n[i]:
        i += 1
    j = 0
    while j < min(len(o), len(n)) - i and o[-1 - j] == n[-1 - j]:
        j += 1
    pre, post = " ".join(o[max(0, i - 4):i]), " ".join(o[len(o) - j:][:3])
    return f"...{pre} [{' '.join(o[i:len(o) - j])} -> {' '.join(n[i:len(n) - j])}] {post}..."


def snapshot(build: Path) -> dict:
    """Every address the build serves, plus each page's headline numbers and search text."""
    pages = {}
    for f in sorted(build.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(build).as_posix()
        addr = "/" + rel[: -len("index.html")] if rel.endswith("index.html") else "/" + rel
        info = {}
        if f.suffix == ".html":
            soup = BeautifulSoup(f.read_text(), "lxml")
            for k in ("fish", "stockings", "waters"):
                t = soup.find(attrs={"data-check": k})
                if t:
                    info[k] = num(t.get_text())
            info["title"] = soup.title.get_text(strip=True) if soup.title else ""
            m = soup.find("meta", attrs={"name": "description"})
            info["description"] = m.get("content", "") if m else ""
        pages[addr] = info
    return pages


def site_checks(build: Path, plan: Path) -> dict:
    p = subprocess.run([sys.executable, str(CHECKS / "check_site.py"), "--build", str(build), "--plan", str(plan),
                        "--data", str(ROOT / "data"), "--json"], capture_output=True, text=True)
    rank = {"PASS": 0, "WARN": 1, "FAIL": 2}
    out: dict[str, tuple[str, str]] = {}  # check id -> (worst level, its message)
    try:
        for c in json.loads(p.stdout)["checks"]:
            if c["id"] not in out or rank[c["level"]] > rank[out[c["id"]][0]]:
                out[c["id"]] = (c["level"], c["message"])
    except (ValueError, KeyError):
        out["check_site"] = ("FAIL", "check_site.py couldn't run on this build")
    return out


def compare(before: Path, after: Path, plan_before: Path | None, plan_after: Path | None):
    b, a = snapshot(before), snapshot(after)
    water = re.compile(r"^/[a-z-]+/(?!towns/|species/)[^/]+/$")
    gone = sorted(set(b) - set(a))
    new = sorted(set(a) - set(b))
    if gone:
        lines = [f"{p}" + ("  (water page: anyone following water:" + p.strip("/").split("/")[-1] + " stops getting alerts)"
                           if water.match(p) and "fish" in b[p] else "") for p in gone]
        check("addresses_kept", "FAIL", f"{len(gone)} of {len(b):,} addresses disappear. Each needs a reason, "
              "and usually a redirect or keeping the old address", examples=lines[:SHOW])
    else:
        check("addresses_kept", "PASS", f"all {len(b):,} addresses still exist")
    check("addresses_added", "WARN" if new else "PASS",
          f"{len(new)} new addresses; confirm they're intended" if new else "no new addresses",
          **({"examples": new[:SHOW]} if new else {}))

    moved, blind, compared = [], set(), 0
    for p in sorted(set(a) & set(b)):
        for k in ("fish", "stockings", "waters"):
            if k in a[p] and k not in b[p]:
                blind.add(p)
            elif k in a[p] and k in b[p]:
                compared += 1
                if a[p][k] != b[p][k]:
                    moved.append(f"{p} {k}: {fmt(b[p][k])} -> {fmt(a[p][k])}")
    if moved:
        check("totals_unchanged", "WARN", f"{len(moved)} numbers changed with the same data; each needs an explanation",
              examples=moved[:SHOW])
    elif blind:
        check("totals_unchanged", "WARN", f"couldn't compare numbers on {len(blind):,} pages: the before build has no "
              "data-check tags (expected only for the first change that adds them)")
    else:
        check("totals_unchanged", "PASS", f"all {compared:,} page totals are the same as before")

    text = [f"{p} {k}: {changed(b[p].get(k, ''), a[p].get(k, ''))}"
            for p in sorted(set(a) & set(b)) for k in ("title", "description") if a[p].get(k) != b[p].get(k)]
    check("search_text", "WARN" if text else "PASS",
          f"{len(text)} titles or search descriptions changed (Google re-reads them over days)" if text
          else "titles and search descriptions unchanged", **({"examples": text[:SHOW]} if text else {}))

    # Subscribers: real tags when the API key is available, otherwise water addresses as the proxy.
    if os.environ.get("BUTTONDOWN_API_KEY"):
        sys.path.insert(0, str(ROOT / "scraper"))
        import alerts  # noqa: E402
        from states import parse_tag  # noqa: E402
        page_of = {t: "/{1}/{2}/".format(*parse_tag(t)) for t in alerts.tag_ids() if t.startswith("water:") and parse_tag(t)}
        tags = sorted(page_of)
        lost = [t for t in tags if page_of[t] in b and page_of[t] not in a]
        already = [t for t in tags if page_of[t] not in b]
        check("subscribers_kept", "FAIL" if lost else ("WARN" if already else "PASS"),
              f"{len(lost)} alert tags lose their water page" if lost else
              (f"{len(already)} alert tags already had no page before this change" if already
               else f"all {len(tags)} alert tags still have a water page"),
              **({"examples": (lost or already)[:SHOW]} if lost or already else {}))
    else:
        lost = [p for p in gone if water.match(p)]
        check("subscribers_kept", "FAIL" if lost else "PASS",
              f"{len(lost)} water pages disappear; their followers' alerts would break" if lost
              else "no water page disappears (no API key, so judged from page addresses)")

    if plan_before and plan_after:
        before_res, after_res = site_checks(before, plan_before), site_checks(after, plan_after)
        rank = {"PASS": 0, "WARN": 1, "FAIL": 2}
        worse = [f"{lvl}: {cid}: {msg}" for cid, (lvl, msg) in after_res.items()
                 if rank[lvl] > rank[before_res.get(cid, ("PASS", ""))[0]]]
        fixed = [f"{cid}: {before_res[cid][1]}" for cid in before_res
                 if before_res[cid][0] == "FAIL" and after_res.get(cid, ("PASS",))[0] != "FAIL"]
        level = "FAIL" if any(w.startswith("FAIL") for w in worse) else ("WARN" if worse else "PASS")
        check("no_new_problems", level,
              (f"{len(worse)} new problems on the site after this change" if worse else "no new problems on the site")
              + (f"; {len(fixed)} fixed" if fixed else ""),
              **({"examples": (worse + [f"fixed: {f}" for f in fixed])[:SHOW]} if worse or fixed else {}))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--before")
    ap.add_argument("--after")
    ap.add_argument("--keep", action="store_true", help="keep the two builds (for screenshots)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.before and a.after:
        compare(Path(a.before), Path(a.after), None, None)
    else:
        tmp = Path(tempfile.mkdtemp(prefix="compare-"))
        try:
            sh(["git", "worktree", "add", "--detach", "-q", str(tmp / "before"), a.base], ROOT)
            copy_tree(ROOT, tmp / "after")
            bb, ab = build(tmp / "before"), build(tmp / "after")
            compare(bb, ab, tmp / "before/site/seo/pages.json", tmp / "after/site/seo/pages.json")
            if a.keep:
                # The "before" worktree is removed below, so copy its build out first.
                shutil.copytree(bb, tmp / "kept-before")
                print(f"Builds kept in {tmp}/kept-before and {tmp}/after/site/build", file=sys.stderr)
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(tmp / "before")], cwd=ROOT, capture_output=True)
            if not a.keep:
                shutil.rmtree(tmp, ignore_errors=True)

    counts = Counter(r["level"] for r in results)
    if a.json:
        print(json.dumps({"pass": counts["PASS"], "warn": counts["WARN"], "fail": counts["FAIL"], "checks": results}, indent=2))
    else:
        icon = {"PASS": "ok  ", "WARN": "WARN", "FAIL": "FAIL"}
        for r in results:
            print(f"[{icon[r['level']]}] {r['id']}: {r['message']}")
            for v in r.get("details", {}).values():
                for item in (v if isinstance(v, list) else [v]):
                    print(f"         {item}")
        print(f"\n{counts['PASS']} passed, {counts['WARN']} warnings, {counts['FAIL']} failed")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
