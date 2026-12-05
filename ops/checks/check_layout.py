"""Layout check: does any text spill out of its box?

Opens a sample of built pages in a headless browser at desktop and phone
widths and fails if:
  - any bordered or shaded box has content wider than the box (text running
    past a card's edge), unless the box is meant to scroll sideways, or
  - the page itself scrolls sideways on a phone.

The number checks (check_site.py) read the HTML as text, so they can't see
this. Run after `python site/build_site.py`:

    python ops/checks/check_layout.py            # sample of pages
    python ops/checks/check_layout.py --all      # every page (slow, ~10 min)

Needs: pip install playwright && python -m playwright install chromium
"""
import argparse
import functools
import http.server
import json
import random
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "site" / "build"
WIDTHS = {"desktop": 1280, "laptop": 1024, "phone": 390, "small": 320}  # small = iPhone SE / zoomed text

# Runs inside the page. Returns a list of problems.
FIND_SPILLS = r"""
() => {
  const out = [];
  const scrolls = v => v === 'auto' || v === 'scroll' || v === 'hidden' || v === 'clip';
  const label = e => {
    let s = e.tagName.toLowerCase();
    if (e.id) s += '#' + e.id;
    if (e.classList.length) s += '.' + [...e.classList].join('.');
    return s;
  };
  for (const box of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(box);
    if (cs.display === 'none' || cs.visibility === 'hidden' || box.clientWidth === 0) continue;
    const framed = parseFloat(cs.borderRightWidth) > 0 || cs.backgroundColor !== 'rgba(0, 0, 0, 0)';
    if (!framed || scrolls(cs.overflowX)) continue;
    if (box.tagName === 'svg' || box.closest('svg')) continue;
    const over = box.scrollWidth - box.clientWidth;
    if (over > 1) {
      // Name the piece that sticks out, if we can find it.
      const edge = box.getBoundingClientRect().right - parseFloat(cs.borderRightWidth);
      let culprit = '';
      for (const c of box.querySelectorAll('*')) {
        if (c.getBoundingClientRect().right > edge + 1 && c.textContent.trim()) {
          culprit = c.textContent.trim().replace(/\s+/g, ' ').slice(0, 60); break;
        }
      }
      out.push({kind: 'spill', box: label(box), px: over,
                text: culprit || box.textContent.trim().replace(/\s+/g, ' ').slice(0, 60)});
    }
  }
  // Number labels split across lines ("27 / waters", "Nov 24, / 2026"): nothing spills,
  // but it reads as broken. Looks at the smallest elements holding just text.
  const seen = new Set();
  for (const el of document.querySelectorAll('body span, body a, body td, body th, body button, body label, body div, body p, body li')) {
    if (el.closest('svg, .sr-only, [aria-hidden="true"]')) continue;
    if ([...el.children].some(c => getComputedStyle(c).display !== 'inline' || c.textContent.trim())) continue;
    const txt = el.textContent.trim().replace(/\s+/g, ' ');
    const words = txt.split(' ').length;
    // Only counts and dates ("27 waters", "Dec 2, 2026"); township codes like "T16 R5 WELS" are names. Names wrapping in a narrow column is
    // normal typesetting; whether it looks bad is a judgment call for the site-qa agent.
    if (!txt || words < 2 || words > 3 || txt.length > 24 || !/^[\d,.]+\s|^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d/.test(txt)) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = document.createRange(); r.selectNodeContents(el);
    const tops = new Set([...r.getClientRects()].filter(x => x.width > 0).map(x => Math.round(x.top)));
    if (tops.size > 1) {
      const key = label(el) + '|' + txt;
      if (seen.has(key)) continue; seen.add(key);
      out.push({kind: 'label-split-across-lines', box: label(el), px: 0, text: txt});
    }
  }
  // Text colliding inside a row ("Androscoggin27 waters"): side-by-side items in a
  // flex row whose text sits closer than 4px. Nothing spills out of the box, so the
  // spill rule can't see it.
  const textRects = el => { const r = document.createRange(); r.selectNodeContents(el);
    return [...r.getClientRects()].filter(x => x.width > 0 && x.height > 0); };
  for (const row of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(row);
    if (!cs.display.includes('flex') || cs.flexDirection.startsWith('column') || cs.visibility === 'hidden') continue;
    if (row.closest('svg, [aria-hidden="true"]')) continue;
    const kids = [...row.children].filter(k => k.textContent.trim() && getComputedStyle(k).display !== 'none' && !k.classList.contains('sr-only'));
    for (let i = 0; i + 1 < kids.length; i++) {
      const A = textRects(kids[i]), B = textRects(kids[i + 1]);
      let hit = false;
      for (const a of A) for (const b of B) {
        const sameLine = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 2;
        if (sameLine && b.left - a.right < 4 && a.left < b.right) hit = true;
      }
      if (hit) {
        const txt = (kids[i].textContent.trim() + ' | ' + kids[i + 1].textContent.trim()).replace(/\s+/g, ' ').slice(0, 60);
        const key = 'col|' + label(row) + '|' + txt;
        if (!seen.has(key)) { seen.add(key); out.push({kind: 'text-collides', box: label(row), px: 0, text: txt}); }
      }
    }
  }
  const doc = document.scrollingElement;
  if (doc.scrollWidth > window.innerWidth + 1)
    out.push({kind: 'page-scrolls-sideways', box: 'page', px: doc.scrollWidth - window.innerWidth, text: ''});
  return out;
}
"""


def sample_pages(all_pages: bool) -> list[str]:
    """Every non-water page type, plus the water/town pages most likely to break."""
    built = {str(p.relative_to(BUILD)) for p in BUILD.rglob("index.html")}
    if all_pages:
        return sorted(built)
    plan = json.loads((ROOT / "site" / "seo" / "pages.json").read_text())["pages"]
    rel = lambda path: (path.strip("/") + "/index.html").lstrip("/")
    by_type: dict[str, list[str]] = {}
    for pg in plan:
        if rel(pg["path"]) in built:
            by_type.setdefault(pg["type"], []).append(rel(pg["path"]))
    rng = random.Random(0)
    out = []
    for t in ("home", "state", "map", "species"):
        out += by_type.get(t, [])
    out += rng.sample(by_type.get("county", []), min(4, len(by_type.get("county", []))))
    for t, n in (("water", 25), ("town", 10)):
        pages = by_type.get(t, [])
        longest = sorted(pages, key=len, reverse=True)[:10]  # long names are where things break
        out += longest + rng.sample([p for p in pages if p not in longest], min(n, len(pages) - len(longest)))
    out += [p for p in ("404.html",) if (BUILD / p).exists()]
    return out


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve():
    handler = functools.partial(QuietHandler, directory=str(BUILD))  # BUILD may be set by --build
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="check every page, not a sample")
    ap.add_argument("--json", help="also write results to this file")
    ap.add_argument("--engine", default="chromium", choices=["chromium", "webkit"],
                    help="browser engine; webkit is Safari's engine (iPhone), run in CI at phone widths")
    ap.add_argument("--build", help="check this built site folder instead of site/build")
    ap.add_argument("--widths", default="desktop,laptop,phone,small", help="comma list of: desktop, laptop, phone, small")
    args = ap.parse_args()
    global BUILD
    if args.build:
        BUILD = Path(args.build).resolve()
    if not BUILD.exists():
        print("No site/build. Run python site/build_site.py first.")
        return 2

    from playwright.sync_api import sync_playwright

    srv = serve()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    pages = sample_pages(args.all)
    widths = {w: WIDTHS[w] for w in args.widths.split(",")}
    problems = []
    with sync_playwright() as p:
        browser = getattr(p, args.engine).launch()
        for name, width in widths.items():
            ctx = browser.new_context(viewport={"width": width, "height": 900})
            page = ctx.new_page()
            for rel in pages:
                url = base + rel.removesuffix("index.html")
                page.goto(url, wait_until="load")
                page.wait_for_timeout(150)  # let page scripts lay things out
                for f in page.evaluate(FIND_SPILLS):
                    problems.append({"page": "/" + rel.removesuffix("index.html"), "width": name, **f})
            ctx.close()
        browser.close()
    srv.shutdown()

    # One line per distinct problem, with how many pages it hit.
    grouped: dict[tuple, list] = {}
    for pr in problems:
        grouped.setdefault((pr["kind"], pr["box"], pr["width"]), []).append(pr)
    print(f"Layout check ({args.engine}): {len(pages)} pages x {len(widths)} widths ({', '.join(widths)})")
    if not grouped:
        print("PASS  nothing spills out of its box; no page scrolls sideways")
    for (kind, box, width), items in sorted(grouped.items(), key=lambda kv: -len(kv[1])):
        ex = items[0]
        print(f"FAIL  {kind} in {box} at {width} width on {len(items)} page(s), "
              f"up to {max(i['px'] for i in items)}px. e.g. {ex['page']} \"{ex['text']}\"")
    if args.json:
        Path(args.json).write_text(json.dumps(problems, indent=1))
    return 1 if grouped else 0


if __name__ == "__main__":
    sys.exit(main())
