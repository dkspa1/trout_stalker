# Known issues and quirks

Things that look like problems but aren't. Agents read this before reporting anything.
Agents may add entries under **Proposed**. Only Daniel moves them to **Confirmed**.

## Confirmed
- **January reset.** The state starts a new report every January, so the row count drops sharply. `row_count_change` shows a WARN instead of a FAIL in Jan–Feb. History in `stocking_events.csv` keeps all past rows.
- **Fish-count corrections.** The state sometimes revises a count for a stocking already in the report. The same water/town/species/date/size counts as the same stocking (`scraper/run.py: event_key`), so a correction is not a new stocking and doesn't trigger an alert. A size-only correction (e.g. 14 in -> 13 in) does add a row to the raw history, but `scraper/run.py` logs it in `data/event_corrections.csv` and `scraper/events.py` folds it into the original stocking: counted once, newest size, no alert (approved by Daniel Dec 7, 2026, after 4 Dec 7 corrections were double-counted).
- **Truncated town names.** The PDF cuts long town names, and the cut point shifts between versions (e.g. "RICHARDSONTOWN TW" vs "RICHARDSONTOWN TWP"). This is handled by `town_key`. It's not a new water.
- **Several hosts, different versions.** maine.gov hostnames sometimes serve different report versions. The scraper keeps the newest and never goes backwards, so a host serving an older version is not a problem.
- **Big counts of small fish.** Fry and fingerling stockings (about 3–6 inches) can be thousands of fish, e.g. 16,000 brown trout at 3 inches in the Little Androscoggin. That's real.
- **The report doesn't change every day.** The state updates it on its own schedule (often a few times a week in season, rarely in winter). "0 new stockings" on most runs is normal.
- **Unmatched lakes.** About 2% of stocked lakes/ponds have no DEP match (mostly small club ponds). They're listed in `data/waters_review.csv`, waiting for Daniel's review (see TODO.md).
- **Old report names in the history.** Most water names in the 2010–2025 annual reports with no page today are simply waters not stocked in the last two seasons. Renamed waters, or town names the old PDFs cut short, are mapped in `scraper/overrides/history_renames.csv` (8 approved by Daniel Dec 7, 2026). Kilgore vs Upper Kilgore, East Spectacle vs Spectacle (Deblois) and the pre-2022 single "Sam Association P" were left unmapped on purpose.
- **Demo Pond and Long Lake (T17 R4) show an `overrides_nearby` WARN.** Daniel approved them on Dec 4 as `likely`, knowing the check can't measure them: the report cuts off the township name (Rockwood Strip T1 R vs T2 R1), or the township isn't in the boundary data. Their pages carry the best-guess note.
- **Identical rows in the state's report.** The report sometimes lists the exact same stocking twice (same water, town, species, date, count and size): 8 pairs, 3,705 fish, in the Dec 2026 report; the 2010–2025 annual reports keep 1–24 a year. We can't tell a second load from a repeat entry, so we count both, as the state's totals do, and the site marks them with an asterisk and a note (Daniel, Dec 7, 2026). Check against the 2026 annual report when it's out (TODO).

- **Some work networks block stockingreports.com** (seen Dec 8 on a Windows work computer: every *.stockingreports.com address failed while other sites loaded; likely a filter on new domains). The map then shows pins and aerial photos with a note. Not a site bug.

- **IFW's special-laws text has a few garbled characters** (e.g. "WigginÃ­s" in Moosehead's listing, ~15 on the page). They're in IFW's own page; we quote it as is rather than guess. IFW's "Fall Fishing" column isn't explained on their page, so we don't show it.
- **Waters not on IFW's special-laws list** show "We couldn't match this water…" plus IFW's own note that unlisted waters follow the general laws. That's by design (Daniel, Dec 8): we never state on our own that general laws apply.

## Proposed
