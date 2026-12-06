"""Screenshots and page text for the site-qa agent.

Captures the same review set every time (one of each page type, plus the pages
most likely to look wrong) at desktop and phone widths, so a reviewer can look
at the site the way a reader does. Also saves each page's visible text, which
is cheaper to read than an image for wording checks.

    python ops/tools/screenshots.py --out ops/runs/site-qa/<run>/after
    python ops/tools/screenshots.py --build /tmp/x/site/build --out .../before   # e.g. main, to compare

Writes <out>/<page>-<width>.png (first two screens, not the whole page),
<out>/<page>-<width>-focusN.png (close-ups of components further down; see FOCUS) and
<out>/<page>.txt, plus <out>/index.md listing what was captured.
"""
import argparse
import functools
import http.server
import re
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WIDTHS = {"desktop": (1280, 800, 1), "phone": (390, 844, 1.5)}  # kept small: every image the QA agent opens costs usage
SCREENS = 2  # how many screen-heights to capture per page

# Close-ups of components that sit below the first two screens, by page key.
FOCUS = {
    "home": [".new-cards", ".county-links"],
    "report": [".county-links", ".table-box"],
    "county": [".county-links", ".table-box"],
    "town": [".table-box"],
    "species": [".table-box"],
    "lake-longname": ["#alert"],
    "lake-bestguess": ["#alert"],
}

# Fixed pages, so before/after runs line up. Missing ones are skipped and reported.
FIXED = [
    ("home", "/", "Home"),
    ("report", "/maine/", "Maine report (main table)"),
    ("map", "/maine/map/", "Statewide map"),
    ("species", "/maine/brook-trout/", "Species page (largest table)"),
    ("county", "/maine/somerset-county/", "County page (many towns)"),
    ("town", "/maine/towns/winthrop/", "Town page"),
    ("lake-big", "/maine/moosehead-lake-greenville/", "Big lake, many stockings"),
    ("river", "/maine/kennebec-river-somerset-county/", "River across towns"),
    ("lake-longname", "/maine/clark-brook-magurrewock-stream-washington-county/", "Longest name"),
    ("notfound", "/404.html", "404 page"),
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def best_guess_page(build: Path) -> str | None:
    """A water page showing the 'best match' note, if any."""
    for p in sorted((build / "maine").glob("*/index.html")):
        if "Our best match" in p.read_text(errors="ignore"):
            return "/" + str(p.parent.relative_to(build)) + "/"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default=str(ROOT / "site" / "build"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", help="comma list of page keys, e.g. home,county")
    ap.add_argument("--widths", help="extra widths in px, comma list (e.g. 320,360); shot at phone scale")
    ap.add_argument("--focus", help="extra CSS selectors to close up on every page, comma list (e.g. .site-nav)")
    args = ap.parse_args()
    build, out = Path(args.build).resolve(), Path(args.out)
    if not build.exists():
        print(f"No built site at {build}. Run python site/build_site.py first.")
        return 2
    out.mkdir(parents=True, exist_ok=True)
    if args.widths:
        for px in args.widths.split(","):
            WIDTHS[f"w{px}"] = (int(px), 800, 2)

    pages = list(FIXED)
    bg = best_guess_page(build)
    if bg:
        pages.append(("lake-bestguess", bg, "Water with a best-guess lake match"))
    if args.only:
        keep = set(args.only.split(","))
        pages = [p for p in pages if p[0] in keep]

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(build)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    from playwright.sync_api import sync_playwright

    lines = ["# Screenshots", "", f"Built site: `{build}`", "", "| Page | Address | What it's for | Files |", "|---|---|---|---|"]
    missing = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for key, path, why in pages:
            target = build / (path.strip("/") + ("" if path.endswith(".html") else "/index.html")).lstrip("/")
            if not target.exists():
                missing.append(path)
                continue
            files = []
            for wname, (w, h, scale) in WIDTHS.items():
                pg = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
                pg.goto(base + path, wait_until="load")
                pg.wait_for_timeout(300)
                full_h = pg.evaluate("document.documentElement.scrollHeight")
                shot = out / f"{key}-{wname}.png"
                pg.screenshot(path=str(shot), full_page=True, clip={"x": 0, "y": 0, "width": w, "height": min(full_h, h * SCREENS)})
                files.append(shot.name)
                sels = FOCUS.get(key, []) + (args.focus.split(",") if args.focus else [])
                for i, sel in enumerate(sels, 1):
                    el = pg.locator(sel).first
                    if el.count():
                        f = out / f"{key}-{wname}-focus{i}.png"
                        el.scroll_into_view_if_needed()
                        box = pg.evaluate("s => { const r = document.querySelector(s).getBoundingClientRect();"
                                          " return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height}; }", sel)
                        # Cap tall components (big tables) at 1,600px: the top rows are enough to judge the look.
                        pg.screenshot(path=str(f), full_page=True, clip={"x": max(box["x"] - 8, 0), "y": max(box["y"] - 8, 0),
                                      "width": min(box["w"] + 16, w), "height": min(box["h"] + 16, 1600)})
                        files.append(f"{f.name} ({sel})")
                if wname == "desktop":
                    text = pg.evaluate("document.body.innerText")
                    (out / f"{key}.txt").write_text(re.sub(r"\n{3,}", "\n\n", text))
                    files.append(f"{key}.txt")
                pg.close()
            lines.append(f"| {key} | `{path}` | {why} | {', '.join(files)} |")
        browser.close()
    srv.shutdown()
    if missing:
        lines += ["", "Missing (page addresses changed?): " + ", ".join(missing)]
    (out / "index.md").write_text("\n".join(lines) + "\n")
    print(f"{len(pages) - len(missing)} pages x {len(WIDTHS)} widths -> {out}" + (f"; missing: {missing}" if missing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
