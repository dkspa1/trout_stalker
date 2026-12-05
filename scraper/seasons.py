"""Stocking seasons.

Maine stocks in two waves, so totals are kept by season, not calendar year:
  Spring/Summer March 1 - August 31        (ice-out through June; July-August are nearly empty)
  Fall/Winter   September 1 - end of February (fall yearlings for ice season,
                                              plus mid-winter stockings)

The site's default view is a rolling window of the last two seasons: the
current one plus the one before. In December 2026 that is Spring/Summer 2026 +
Fall/Winter 2026-27; in May 2027 it becomes Fall/Winter 2026-27 + Spring/Summer 2027.
"""

from __future__ import annotations

from datetime import date

SPRING_MONTHS = range(3, 9)  # Mar..Aug


def season_of(d: date) -> tuple[str, int]:
    """('spring', 2026) or ('fallwinter', 2026) where 2026 is the year the season starts."""
    if d.month in SPRING_MONTHS:
        return ("spring", d.year)
    return ("fallwinter", d.year if d.month >= 9 else d.year - 1)


def label(season: tuple[str, int]) -> str:
    kind, y = season
    return f"Spring/Summer {y}" if kind == "spring" else f"Fall/Winter {y}–{str(y + 1)[-2:]}"


def previous(season: tuple[str, int]) -> tuple[str, int]:
    kind, y = season
    return ("fallwinter", y - 1) if kind == "spring" else ("spring", y)


def start(season: tuple[str, int]) -> date:
    """First day of a season: Mar 1 or Sep 1."""
    kind, y = season
    return date(y, 3, 1) if kind == "spring" else date(y, 9, 1)


def since(win: list[tuple[str, int]], short: bool = False) -> str:
    """When the rolling window starts: 'March 2026' (or 'Mar 2026'). Pages say
    'since March 2026', never a bare 'last two seasons', so a reader knows the
    period and isn't surprised when totals drop as the window moves on Mar 1 / Sep 1."""
    return start(win[0]).strftime("%b %Y" if short else "%B %Y")


def named(win: list[tuple[str, int]]) -> str:
    """'Spring/Summer 2026 and Fall/Winter 2026–27'."""
    return f"{label(win[0])} and {label(win[1])}"


def window(today: date | None = None) -> list[tuple[str, int]]:
    """The last two seasons, oldest first."""
    cur = season_of(today or date.today())
    return [previous(cur), cur]
