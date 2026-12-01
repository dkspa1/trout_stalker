"""Readable names and URL slugs for waters, towns and species."""

from __future__ import annotations

import re
import unicodedata

ABB = {"P": "Pond", "L": "Lake", "R": "River", "B": "Brook", "S": "Stream", "STR": "Stream", "MTN": "Mountain",
       "MT": "Mount", "LKS": "Lakes", "PDS": "Ponds", "LO": "Lower", "MD": "Middle", "BR": "Branch"}
QUAL = {"LOWER", "UPPER", "MIDDLE", "LITTLE", "BIG", "GREAT", "EAST", "WEST", "NORTH", "SOUTH", "SMALL"}
TOWN_CODE = re.compile(r"^(T\d+[A-Z]?|R\d+|WELS|NBKP|BKP|WKR|MD|SD|ED|TS|NWP|BPP|TC|WBKP|EBKP|ND|NBPP)$", re.I)

SPECIES = {
    "BROOK TROUT": ("Brook trout", "brook-trout"),
    "BROWN TROUT": ("Brown trout", "brown-trout"),
    "RAINBOW TROUT": ("Rainbow trout", "rainbow-trout"),
    "LAKE TROUT": ("Lake trout", "lake-trout"),
    "L.L. SALMON": ("Landlocked salmon", "landlocked-salmon"),
    "SPLAKE": ("Splake", "splake"),
    "TIGER TROUT": ("Tiger trout", "tiger-trout"),
}


def water_name(report_name: str) -> str:
    """'RANGE P (LOWER)' -> 'Lower Range Pond'; 'ECHO L (CROTCHED P)' -> 'Echo Lake (Crotched Pond)'."""
    parens = re.findall(r"\(([^)]*)\)", report_name)
    main = re.sub(r"\([^)]*\)", "", report_name).strip()
    main = " ".join(ABB.get(t, t).capitalize() if t.isupper() else t for t in (ABB.get(t, t) for t in main.split()))
    pre, alt = [], []
    for p in parens:
        pt = p.split()
        if pt and all(x in QUAL for x in pt):
            pre += [x.capitalize() for x in pt]
        else:
            alt.append(" ".join(ABB.get(x, x).capitalize() for x in pt))
    out = (" ".join(pre) + " " + main).strip()
    if alt:
        out += f" ({', '.join(alt)})"
    return out.replace("'S ", "'s ").strip()


def town_name(t: str) -> str:
    """'DOVER-FOXCROFT' -> 'Dover-Foxcroft'; 'T9 R3 WELS' stays as is."""
    return " ".join(x.upper() if TOWN_CODE.match(x) else "-".join(p.capitalize() for p in x.split("-")) for x in t.split())


def slug(*parts: str) -> str:
    s = " ".join(p for p in parts if p)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace("&", " and ").replace("#", " ").replace("'", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return re.sub(r"-{2,}", "-", s)
