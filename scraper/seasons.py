"""Stocking seasons (calendar halves since Dec 8, 2026; were Mar-Aug / Sep-Feb).

Maine stocks in two waves (2016-2025: Apr-Jun 60% of fish, Sep-Nov 39%, Jan-Feb and
Jul-Aug under 1%), so totals are kept by season:
  Spring  January 1 - June 30
  Fall    July 1 - December 31
Both waves sit well inside their half, and two seasons in a row from Spring make the
calendar year the state's report covers, so in July-December our totals tie to it.

The site's default view is a rolling window of the last two seasons: the current one
plus the one before. In December 2026 that is Spring 2026 + Fall 2026; on Jan 1, 2027
it becomes Fall 2026 + Spring 2027 (Spring 2026 stays on each water's page, out of totals).

scraper/estimates.py keeps its own Mar-Aug / Sep-Feb split for "usually stocked" ranges
(backtested that way; a rare February stocking mustn't count as a water's first spring one).
"""

from __future__ import annotations

from datetime import date


def season_of(d: date) -> tuple[str, int]:
    """('spring', 2026) for Jan-Jun 2026, ('fall', 2026) for Jul-Dec 2026."""
    return ("spring" if d.month <= 6 else "fall", d.year)


def label(season: tuple[str, int]) -> str:
    """'Spring 2026' or 'Fall 2026'."""
    kind, y = season
    return f"{'Spring' if kind == 'spring' else 'Fall'} {y}"


def previous(season: tuple[str, int]) -> tuple[str, int]:
    kind, y = season
    return ("fall", y - 1) if kind == "spring" else ("spring", y)


def start(season: tuple[str, int]) -> date:
    """First day of a season: Jan 1 or Jul 1."""
    kind, y = season
    return date(y, 1, 1) if kind == "spring" else date(y, 7, 1)


def since(win: list[tuple[str, int]], short: bool = False) -> str:
    """When the rolling window starts: 'January 2026' (or 'Jan 2026'). Pages say
    'since January 2026', never a bare 'last two seasons', so a reader knows the
    period and isn't surprised when totals drop as the window moves on Jan 1 / Jul 1."""
    return start(win[0]).strftime("%b %Y" if short else "%B %Y")


def named(win: list[tuple[str, int]]) -> str:
    """'Spring 2026 and Fall 2026'."""
    return f"{label(win[0])} and {label(win[1])}"


def window(today: date | None = None) -> list[tuple[str, int]]:
    """The last two seasons, oldest first."""
    cur = season_of(today or date.today())
    return [previous(cur), cur]
