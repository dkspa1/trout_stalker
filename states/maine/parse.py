"""Turn the stocking-report PDF into rows.

Layout (as of Nov 2026):
    2026 Year to Date STOCKING REPORT
    Androscoggin County
    DATE WATER City/Town SPECIES QTY SIZE (inch)
    4/21/2026 ANDROSCOGGIN R LISBON BROOK TROUT 300 10
    ...
    End of : Androscoggin County

WATER and City/Town are both free text with nothing between them in plain
text, so we split them by each word's horizontal position relative to the
"City/Town" column header. Lines we can't read go to `unparsed` so nothing
is silently dropped.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, asdict
from datetime import datetime

import pdfplumber

KNOWN_SPECIES = [
    "RAINBOW TROUT",
    "BROOK TROUT",
    "BROWN TROUT",
    "LAKE TROUT",
    "TIGER TROUT",
    "L.L. SALMON",
    "ATLANTIC SALMON",
    "SPLAKE",
]
_SPECIES_TOKENS = sorted((s.split() for s in KNOWN_SPECIES), key=len, reverse=True)

DATE_RE = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")
NUM_RE = re.compile(r"^\d[\d,]*(?:\.\d+)?$")
COUNTY_RE = re.compile(r"^([A-Za-z .]+?) County$")
END_COUNTY_RE = re.compile(r"^End of\s*:")


@dataclass
class Row:
    county: str
    water: str
    town: str
    species: str
    date: str  # ISO yyyy-mm-dd
    qty: int
    size_in: float


def _lines(page) -> list[list[dict]]:
    """Group a page's words into lines by vertical position."""
    words = page.extract_words(keep_blank_chars=False, use_text_flow=False, x_tolerance=1.5)
    words.sort(key=lambda w: (round(w["top"]), w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(lines[-1][0]["top"] - w["top"]) <= 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    for ln in lines:
        ln.sort(key=lambda w: w["x0"])
    return lines


def _split_species(tokens: list[str]) -> tuple[list[str], str] | None:
    for sp in _SPECIES_TOKENS:
        n = len(sp)
        if len(tokens) > n and tokens[-n:] == sp:
            return tokens[:-n], " ".join(sp)
    return None


def _town_column_x(lines: list[list[dict]]) -> float | None:
    """Where the City/Town column starts on this page.

    Headers are centered over their columns, so the header's own position is
    off by ~20pt. Town names are left-aligned, so the most common word start
    between the WATER header and the City/Town header is the column edge.
    (Water-name words also land in that range, but scattered; the town edge
    dominates the count.)
    """
    hdr = next((ln for ln in lines if ln and ln[0]["text"] == "DATE"), None)
    if not hdr:
        return None
    try:
        water_x1 = next(w["x1"] for w in hdr if w["text"] == "WATER")
        town_hdr_x0 = next(w["x0"] for w in hdr if w["text"] == "City/Town")
    except StopIteration:
        return None
    counts: dict[float, int] = {}
    for ln in lines:
        if not ln or not DATE_RE.match(ln[0]["text"]):
            continue
        for w in ln[1:]:
            if water_x1 < w["x0"] <= town_hdr_x0 + 1:
                x = round(w["x0"], 1)
                counts[x] = counts.get(x, 0) + 1
    return max(counts, key=counts.get) if counts else None


def parse_pdf(content: bytes) -> tuple[list[Row], list[str]]:
    rows: list[Row] = []
    unparsed: list[str] = []
    county = ""
    town_x = None  # x position where the City/Town column starts

    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            lines = _lines(page)
            town_x = _town_column_x(lines) or town_x
            for ln in lines:
                texts = [w["text"] for w in ln]
                line = " ".join(texts)

                if texts and texts[0] == "DATE" and "City/Town" in texts:
                    continue
                if END_COUNTY_RE.match(line):
                    continue
                m = COUNTY_RE.match(line)
                if m:
                    county = m.group(1).strip()
                    continue
                if not DATE_RE.match(texts[0]):
                    # Titles, footers, disclaimers.
                    continue

                # date ... water ... town ... species qty size
                if len(ln) < 6 or not (NUM_RE.match(texts[-1]) and NUM_RE.match(texts[-2])):
                    unparsed.append(f"[{county}] {line}")
                    continue
                middle = ln[1:-2]
                split = _split_species([w["text"] for w in middle])
                if split is None or town_x is None:
                    unparsed.append(f"[{county}] {line}")
                    continue
                place_words = middle[: len(split[0])]
                water = [w["text"] for w in place_words if w["x0"] < town_x - 1]
                town = [w["text"] for w in place_words if w["x0"] >= town_x - 1]
                if not water or not town:
                    unparsed.append(f"[{county}] {line}")
                    continue

                rows.append(
                    Row(
                        county=county,
                        water=" ".join(water),
                        town=" ".join(town),
                        species=split[1],
                        date=datetime.strptime(texts[0], "%m/%d/%Y").date().isoformat(),
                        qty=int(texts[-2].replace(",", "")),
                        size_in=float(texts[-1]),
                    )
                )
    return rows, unparsed


def row_to_dict(r: Row) -> dict:
    return asdict(r)
