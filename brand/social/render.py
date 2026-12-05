from playwright.sync_api import sync_playwright
from pathlib import Path
jobs=[("avatar-fish",1080,1080),("avatar-monogram",1080,1080),("fb-cover",1640,924),("kofi-cover",2400,800),("og",1200,630)]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--allow-file-access-from-files"])
    for n,w,h in jobs:
        pg=b.new_page(viewport={"width":w,"height":h})
        pg.goto(Path(f"brand/social/{n}.html").as_uri()); pg.wait_for_timeout(600)
        pg.screenshot(path=f"brand/social/{n}.png", clip={"x":0,"y":0,"width":w,"height":h})
        print(n, w, h)
    b.close()
