"""Screenshots of the zoomable map with the real map file, for checking how it looks.

Runs on GitHub (.github/workflows/map-shots.yml), which can reach maps.stockingreports.com.
The map file only allows our own site to read it, so the browser's requests for it are
passed through here (a test-only workaround; the live site reads it directly).

    python site/build_site.py && python ops/tools/map_shots.py OUT_DIR
"""
import functools
import http.server
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT / "site" / "build"))
H.log_message = lambda *a: None
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8799), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:8799/maine/map/"


def tiles(route):
    r = route.fetch(headers={**route.request.headers, "origin": "https://stockingreports.com"})
    route.fulfill(response=r, headers={**r.headers, "access-control-allow-origin": "*"})


def wait(pg, ms=2500):
    try:
        pg.wait_for_function("window.__map && window.__map.loaded() && window.__map.areTilesLoaded()", timeout=30000)
    except Exception as ex:
        log.append(f"  wait timed out: {str(ex)[:120]}")
    pg.wait_for_timeout(ms)


log = []
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for w, h, n in ((1280, 1000, "desk"), (390, 844, "phone")):
        ctx = br.new_context(viewport={"width": w, "height": h}, geolocation={"latitude": 44.31, "longitude": -69.78},
                             permissions=["geolocation"], has_touch=(n == "phone"), is_mobile=(n == "phone"))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
        pg.route("https://maps.stockingreports.com/**", tiles)
        pg.goto(B)
        wait(pg)
        box = pg.locator("#gl-box")
        box.screenshot(path=str(out / f"{n}-1-maine.png"))
        pg.evaluate("window.__map.jumpTo({center: [-69.95, 44.12], zoom: 9.5})"); wait(pg)
        box.screenshot(path=str(out / f"{n}-2-zoom9.png"))
        pg.evaluate("window.__map.jumpTo({center: [-70.55, 43.86], zoom: 12})"); wait(pg)
        box.screenshot(path=str(out / f"{n}-3-zoom12.png"))
        pg.click("#gl-aerial"); wait(pg, 4000)
        box.screenshot(path=str(out / f"{n}-4-aerial.png"))
        pg.click("#gl-aerial")
        pg.click("#gl-near"); pg.wait_for_selector("#near:not([hidden]) .list-rows a", timeout=15000); wait(pg)
        pg.screenshot(path=str(out / f"{n}-5-near.png"), full_page=True)
        pg.click("#gl-reset"); wait(pg)
        pg.evaluate("window.__pick('Kennebec')"); wait(pg)
        box.screenshot(path=str(out / f"{n}-7-county.png"))
        pg.evaluate("window.__tap(0)"); pg.wait_for_timeout(800)
        log.append(f"{n}: popup shown {pg.locator('.pin-pop').count() > 0}, cooperative {pg.evaluate('window.__map.cooperativeGestures.isEnabled()')}")
        box.screenshot(path=str(out / f"{n}-8-popup.png"))
        pg.screenshot(path=str(out / f"{n}-6-page.png"), full_page=True)
        for slug in ("cathance-lake-no-14-twp-cathance", "moosehead-lake-greenville", "pennesseewassee-lake-norway"):
            pg.goto(f"http://127.0.0.1:8799/maine/{slug}/")
            pg.locator("#lake-map").scroll_into_view_if_needed()
            try:
                pg.wait_for_selector("#lake-map canvas", timeout=15000)
            except Exception as ex:
                log.append(f"  {slug}: no lake map ({str(ex)[:80]})")
            pg.wait_for_timeout(5000)
            pg.locator(".lake-map-wrap").screenshot(path=str(out / f"{n}-lake-{slug.split('-')[0]}.png"))
        log.append(f"{n}: errors {errs[:5]}")
        ctx.close()
(out / "log.txt").write_text("\n".join(log) + "\n")
print("\n".join(log))
