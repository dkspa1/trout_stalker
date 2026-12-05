# Site QA — 2026-12-05 19:47 UTC — change review: wider county/town tiles, tile counts include county-line lakes, 44px phone nav, table numbers never wrap

**Headline:** 1 to fix before pushing (0 Blockers, 1 Major). The tile fixes work. The Major comes from this change: the new tile counts and note now disagree with the county filter on the same page.

(Saved by the calling session: the agent's harness blocked its own write.)

From the 19:23 run: #1 (name runs into count) fixed, 0 collisions on /maine/ + 7 county pages × 14 widths (320–1440). #2 (town names wrapping) mostly fixed: 134 → 35 wrapped tiles, no 3-line names, no mixed-height rows. #3 (tile ≠ county page) fixed and now script-checked. #5 (phone nav tap targets) fixed: 44px up to 640px.

## Scripts
check_site: 15 passed, 1 warning, 0 failed · check_layout: PASS · compare_builds: 6 passed, 0 warnings, 0 failed
- WARN source_tie: audit #16, unchanged.
- New `tiles_match_pages`: all 248 tiles match.
- compare_builds `--keep` now keeps the before build. Works.
- check_layout label-split rule FAILs the before build on "27 waters" and "Dec 2, 2026" as intended. `text-collides` did not fire on the old "Androscoggin27" because the old name was a bare text node, not an element; it works on the new markup.

## What changed (before vs after)
- Desktop shots identical except the tile grid and Moosehead's "75,473 acres" no longer wrapping (intended). Phone shots move down 13px (taller header).
- County tiles: Oxford 86→87, Piscataquis 96→97, Somerset 92→93, Washington 63→64. Town tiles "2" → "2 waters" (no town count changed). New note under the county grid.
- Header at 320–360px grows 124 → 153px ("Get alerts" already on a second line); looks fine.

## Findings
| # | Severity | Page · width | What's wrong | What a reader would assume | Fix (file) | Confidence | Screenshot |
|---|---|---|---|---|---|---|---|
| 1 | **Major** (new) | /maine/ · all | The table's county filter still files each water under one county: Somerset shows "Showing 25 of 92" and leaves out Moosehead (stocked at Rockwood, Somerset), while the tile says 93 and the note says county-line lakes count in each county. Same for Oxford 86/87 (Thompson), Piscataquis 96/97 (Pemadumcook), Washington 63/64 (East Grand). | One number is wrong; the note is untrue for the table above it | Give each water in `waters.json` every county it was stocked in; filter with "includes" in `site/assets/report.js`. Check `check_site` reads of `waters.json` before changing the row shape. | high (tested in a browser) | extra/report-desktop-focus3.png |
| 2 | Minor (new) | /maine/ county note · all | "add up to a little more than the statewide total": total of what? Only waters overcount (821 vs 817); fish add up exactly. | Fish are double-counted | `site/copy.yml` `state.counties_note`: "…so these add up to a little more than the 817 waters statewide." | medium | extra/report-desktop-focus3.png |
| 3 | Minor | County pages, town tiles · 820–1440 | 3–5 town names still wrap per page ("Bald Mountain Twp / T2"; truncated names from old #4). Rows stay even. | — | Optional `text-wrap: balance`, or leave it | high | after/county-desktop-focus1.png |
| 4 | Minor (older) | Header · 641–768 | Nav links still 23px tall at tablet widths (44px rule is phone-only) | Mis-taps on iPad portrait | Apply the min-height at tablet widths too | high (measured), low (severity) | — |
| 5 | Major (older) | County, town, species pages · 320px | Page scrolls sideways 10–26px; table "Alert me" column runs off screen. check_layout never tests 320. | Broken on small phones | Tighter table at ≤360px; add a 320 width to check_layout | high (measured) | — |

Older findings #4 and #6–13 from 19:23 unchanged; none made worse.

## Looked fine
- /maine/ county grid: 4×4 at 1100–1440, 3 columns at 820–1024, 2 at 600–768, 1 on phones; 0 collisions on 8 pages × 14 widths; count lighter than name.
- County pages: town tiles say "N waters", none 0, no count changed; phone tiles readable.
- Phone header on every page type: four 44px links.
- Tables: dates and counts on one line at every width.
- Home, map, species, town, lake (big, long name, best guess), river, 404 unchanged by pixel diff.
- County note present, muted 14px.

## Suggested checks
- **Filter = tile** (check_site): county filter rows in `waters.json` equal that county's tile. Would have caught #1. → Built Dec 5 (inside `tiles_match_pages`).
- **320px width in check_layout.** → Built Dec 5 ("small").
- **text-collides misses bare text nodes.** Low priority now that tiles wrap names in `.nm`.
- **Tap targets at tablet widths** if a tap-target check is built.

## Role file feedback
- `--focus` worked well. A `--widths` option for screenshots.py would help odd-width checks.
- The kept-before line is clear.

## Calling session's follow-up (Dec 5)
- #1 fixed: `waters.json` rows carry every county stocked in (index 8); the filter uses it; rows on a county line say "Piscataquis and Somerset counties". `check_site` now also checks filter = tile for all 16 counties.
- #2 fixed: note reads "…so these add up to a little more than the {N} waters statewide", with N from the live total.
- #5 fixed: tighter table spacing at ≤360px; the map sidebar can shrink below 320px (it also made /maine/map/ scroll sideways at 320). check_layout now tests 320px ("small") on every build: PASS at all four widths.
- #3, #4: left as Minors.
