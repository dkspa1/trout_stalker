"""Turn the stocking-report PDF into rows.

Each data line in the PDF reads roughly:
    ANDROSCOGGIN R (LITTLE) BROOK TROUT10/16/2026 MINOT 200 13
i.e. WATER, SPECIES, DATE (often glued to the species), TOWN, QTY, SIZE.
Rows sit under county headings like "CountyAndroscoggin".
Lines we can't read go to `unparsed` so nothing is silently dropped.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, asdict
from datetime import datetime

import pdfplumber

# Longest names first so "BROOK TROUT" doesn't shadow anything longer.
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
SPECIES_ALT = "|".join(re.escape(s) for s in sorted(KNOWN_SPECIES, key=len, reverse=True))

ROW_RE = re.compile(
    rf"^(?P<water>.+?)\s+(?P<species>{SPECIES_ALT})\s*"
    r"(?P<date>\d{1,2}/\d{1,2}/\d{4})\s+"
    r"(?P<town>.+?)\s+(?P<qty>\d[\d,]*)\s+(?P<size>\d+(?:\.\d+)?)\s*$"
)
# Same row when the extractor puts the date/town/qty/size first.
ROW_ALT_RE = re.compile(
    r"^(?P<date>\d{1,2}/\d{1,2}/\d{4})\s+(?P<town>.+?)\s+(?P<qty>\d[\d,]*)\s+"
    rf"(?P<size>\d+(?:\.\d+)?)\s+(?P<water>.+?)\s+(?P<species>{SPECIES_ALT})\s*$"
)
COUNTY_RE = re.compile(r"^County\s*([A-Za-z]+?)(?:End of\s*:?)?\s*$")

SKIP_RES = [
    re.compile(r"^WATER\s+SPECIES"),
    re.compile(r"^\d{4}$"),
    re.compile(r"Year to Date\s+STOCKING REPORT"),
    re.compile(r"^Page\s+\d+\s+of\s+\d+"),
    re.compile(r"Preliminary Stocking|Stocking Receipt Data|best of our|verification and quality|may find and correct|knowledge at this time", re.I),
]


@dataclass
class Row:
    county: str
    water: str
    town: str
    species: str
    date: str  # ISO yyyy-mm-dd
    qty: int
    size_in: float

    def key(self) -> tuple:
        return (self.county, self.water, self.town, self.species, self.date, self.qty, self.size_in)

    def event_key(self) -> tuple:
        """What counts as 'the same stocking' even if the state edits qty/size."""
        return (self.water, self.town, self.species, self.date)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def parse_pdf(content: bytes) -> tuple[list[Row], list[str]]:
    rows: list[Row] = []
    unparsed: list[str] = []
    county = ""
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            for raw in text.splitlines():
                line = _norm(raw)
                if not line:
                    continue
                m = COUNTY_RE.match(line)
                if m:
                    if "End of" not in line:
                        county = m.group(1)
                    continue
                if any(r.search(line) for r in SKIP_RES):
                    continue
                m = ROW_RE.match(line) or ROW_ALT_RE.match(line)
                if not m:
                    unparsed.append(f"[{county}] {line}")
                    continue
                d = datetime.strptime(m.group("date"), "%m/%d/%Y").date().isoformat()
                rows.append(
                    Row(
                        county=county,
                        water=_norm(m.group("water")),
                        town=_norm(m.group("town")),
                        species=m.group("species"),
                        date=d,
                        qty=int(m.group("qty").replace(",", "")),
                        size_in=float(m.group("size")),
                    )
                )
    return rows, unparsed


def row_to_dict(r: Row) -> dict:
    return asdict(r)
