"""Show the site-qa agent only what changed. Free; no AI.

Compares two screenshot folders from ops/tools/screenshots.py (before = main,
after = the working copy) and writes, into <run>/changes/:
  - <shot>.png for each screenshot that changed: before | after side by side,
    cropped to the changed area plus a margin, shrunk to at most 1400px wide
  - changes.md: which shots changed (and by how much), which page text lines
    changed, and which shots were identical (so the reviewer can skip them)

    python ops/tools/qa_diff.py --before $RUN/shots/before --after $RUN/shots/after --out $RUN/changes

Small changes cost a few images instead of 40+. Identical pages need no eyes.
"""
import argparse
import difflib
import sys
from pathlib import Path

from PIL import Image

MARGIN = 60        # px of context around the changed area
MAX_W = 1400       # side-by-side image width cap
MAX_H = 1400       # crop height cap; tall changes are cut and noted
MIN_ROWS = 6       # changes thinner than this are rendering noise


def row_keys(im: Image.Image) -> list[bytes]:
    """One key per pixel row, lightly quantised so anti-aliasing noise doesn't count as change."""
    q = im.convert("RGB").point(lambda v: v >> 5)
    w = q.width
    data = q.tobytes()
    return [data[y * w * 3:(y + 1) * w * 3] for y in range(q.height)]


def regions(a: Image.Image, b: Image.Image) -> list[tuple[int, int, int, int]]:
    """Changed row ranges as (before_y0, before_y1, after_y0, after_y1). Content that only
    moved up or down (e.g. a taller header pushing the page down) matches and isn't reported."""
    sm = difflib.SequenceMatcher(None, row_keys(a), row_keys(b), autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if max(i2 - i1, j2 - j1) < MIN_ROWS:  # slivers: text re-rendered after a shift, not a real change
            continue
        if out and j1 - out[-1][3] < MARGIN * 2:  # merge nearby changes into one crop
            out[-1] = (out[-1][0], i2, out[-1][2], j2)
        else:
            out.append((i1, i2, j1, j2))
    return out


def side_by_side(a: Image.Image, b: Image.Image, r) -> tuple[Image.Image, bool]:
    i1, i2, j1, j2 = r
    span = max(i2 - i1, j2 - j1) + 2 * MARGIN
    cut = span > MAX_H
    span = min(span, MAX_H)
    ca = a.convert("RGB").crop((0, max(i1 - MARGIN, 0), a.width, min(max(i1 - MARGIN, 0) + span, a.height)))
    cb = b.convert("RGB").crop((0, max(j1 - MARGIN, 0), b.width, min(max(j1 - MARGIN, 0) + span, b.height)))
    gap = 16
    out = Image.new("RGB", (ca.width + cb.width + gap, max(ca.height, cb.height, 1)), (200, 40, 40))  # red bar: before | after
    out.paste(ca, (0, 0)), out.paste(cb, (ca.width + gap, 0))
    if out.width > MAX_W:
        out = out.resize((MAX_W, round(out.height * MAX_W / out.width)))
    return out, cut


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    before, after, out = Path(a.before), Path(a.after), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    changed, same, only = [], [], []
    for f in sorted(after.glob("*.png")):
        g = before / f.name
        if not g.exists():
            only.append(f"{f.name} (new; look at it in full)")
            continue
        ia, ib = Image.open(g), Image.open(f)
        if ia.width != ib.width:
            only.append(f"{f.name} (width changed; look at it in full)")
            continue
        regs = regions(ia, ib)
        if not regs:
            same.append(f.name + (" (moved only)" if ia.height != ib.height else ""))
            continue
        cuts = []
        for k, r in enumerate(regs[:3], 1):  # at most 3 crops per shot; more means look at the full shot
            img, cut = side_by_side(ia, ib, r)
            name = f.stem + (f"-{k}" if len(regs) > 1 else "") + ".png"
            img.save(out / name, optimize=True)
            cuts.append(f"{name}: after rows {r[2]}–{r[3]}" + (" (cropped)" if cut else ""))
        more = f" · {len(regs) - 3} more areas, look at the full shot" if len(regs) > 3 else ""
        changed.append(f"| {f.name} | {len(regs)} area(s) | {'; '.join(cuts)}{more} |")
    for g in sorted(before.glob("*.png")):
        if not (after / g.name).exists():
            only.append(f"{g.name} (gone in after)")

    text = []
    for f in sorted(after.glob("*.txt")):
        g = before / f.name
        old = g.read_text().splitlines() if g.exists() else []
        d = [ln for ln in difflib.unified_diff(old, f.read_text().splitlines(), lineterm="", n=0)
             if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
        if d:
            text.append(f"### {f.stem}\n```\n" + "\n".join(d[:40]) + (f"\n… {len(d) - 40} more lines" if len(d) > 40 else "") + "\n```")

    lines = ["# What changed (before | after)", "",
             f"{len(changed)} screenshots changed, {len(same)} identical, {len(only)} only on one side.", "",
             "Images in this folder show **before on the left, after on the right**, split by a red bar, cropped to the change.", ""]
    if changed:
        lines += ["| Screenshot | Changed areas | Crops |", "|---|---|---|", *changed, ""]
    if only:
        lines += ["Only on one side: " + "; ".join(only), ""]
    lines += ["## Page text changes", "", *(text or ["None."]), "",
              "## Identical (no need to look)", "", ", ".join(same) or "None."]
    (out / "changes.md").write_text("\n".join(lines) + "\n")
    print(f"{len(changed)} changed, {len(same)} identical, {len(only)} one-sided, {len(text)} pages with text changes -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
