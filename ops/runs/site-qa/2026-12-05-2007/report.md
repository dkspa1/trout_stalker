# Site QA — 2026-12-05 20:07 UTC — change review: county filter includes county-line lakes, county note wording, tighter tables at ≤360px (plus the earlier tile, nav and table-number changes)

**Headline:** Ready to push (0 Blockers, 0 Majors). All three fixes from 19:47 work in a real browser. No regressions. 4 Minors; only #1 comes from this round, as a side effect of the filter fix.

(Saved by the calling session: the agent's harness blocked its own write.)

## Fixes from 19:47, checked in the browser
- **#1 county filter = tile: fixed.** Chromium at 1280: for all 16 counties "Showing N of N" equals the tile (Somerset 93, Oxford 87, Piscataquis 97, Washington 64, and the other 12). County-line lakes show under both counties (Moosehead, Thompson, Pemadumcook, East Grand), sub-line "Piscataquis and Somerset counties · 75,473 acres", wraps cleanly on phone and 320. Combined filters work (Somerset + "moose" = 6; + landlocked salmon = 2; Fall/Winter = 0 with "No waters match"; Spring/Summer = 2); water-type filter; "Filters (1)" on phone. Sorting on all 5 columns updates aria-sort; expand shows the log; Alert me ticks and adds to the sign-up box, and stays ticked when the lake appears under its other county. Phone cards unchanged. No console errors.
- **#2 note wording: fixed.** "…so these add up to a little more than the 817 waters statewide." Tiles add to 821, so it's true.
- **#5 sideways scroll at 320px: fixed.** At 320 and 360 no page scrolls sideways, including with a row expanded (report, map, 3 county pages, town, 2 species pages, home, Moosehead, Clark Brook, Kennebec). Tables readable; map sidebar fine at 320.

## Scripts
check_site: 15 passed, 1 warning, 0 failed · check_layout: PASS (69 pages × 4 widths incl. 320) · compare_builds: 6 passed, 0 warnings, 0 failed
- WARN source_tie: audit #16, unchanged.
- tiles_match_pages (now incl. the county filter): all 264 match. compare_builds lists it "fixed" only because main has no tile tags.

## What changed (before vs after)
- Desktop: identical except the county tile grid (4×4, no collision) and Moosehead's "75,473 acres" on one line. Intended.
- Phone: every page down ~13px (44px nav). Intended.
- Text: 4 county tiles +1; town tiles "2" → "2 waters"; new county note. Nothing else.

## Findings
| # | Severity | Page · width | What's wrong | What a reader would assume | Fix (file) | Confidence | Screenshot |
|---|---|---|---|---|---|---|---|
| 1 | Minor (new side effect) | /maine/ table with a county picked · all | County-line lakes show whole-lake numbers under each county. Somerset filter: 93 waters, 169 stockings, 117,161 fish; Somerset page: 93, 167, 113,661. The gap is Moosehead (table 5,000 fish, 3 stockings, Greenville; page 1,500, 1, Rockwood Strip). Related older case: Penobscot + Spring/Summer 2026 shows Pemadumcook with 4,000 lake trout, all stocked at the Piscataquis end. | Somerset got 3,500 more fish than it did | Store each stocking's county in `waters.json`; when a county is picked, count only its stockings and show its town (`site/build_site.py`, `site/assets/report.js`). Extend the filter check to stockings and fish. | high (measured); low that readers compare | extra/report-somerset-moosehead-expanded-desktop.png |
| 2 | Minor (older) | /maine/ table summary · all | "1 waters, 1 stockings" when one row matches | Sloppy | Singular when 1, `render()` in `site/assets/report.js` | high | extra/report-piscataquis-moosehead-320.png |
| 3 | Minor (older, now better) | County, species, report tables · 320 (few at 360/390) | Long names split mid-word ("Wesserunse / tt Lake", Carrabassett, Pemadumcook, Pennesseewassee). 320: 41 splits on 7 pages (was 60); 360: 4 (was 56); 390: 9 (unchanged). | Name is "Wesserunse" | `hyphens: auto` on `.water-link` (needs `lang="en"`), or more room for the Water column at ≤360 | high | extra/county-table-320.png |
| 4 | Minor (older, 19:23 #10) | County pages, Moosehead page · all | /maine/ table says "Piscataquis and Somerset counties" but the Somerset page row says "Piscataquis County"; Thompson on Oxford page says "Androscoggin County" | Lake isn't in this county | Same two-county sub-line on county pages, or drop the county there (audit #13) | high | — |

Older findings (19:23 #4, #6–#13; long phone county list; 19:47 #3–#4) unchanged, none worse. At 320 the phone card is narrow ("2,000 / landlocked / salmon, 6 in") but readable.

## Looked fine
- /maine/: tiles 4×4 desktop, 1 column phone; note present; all table controls listed above; phone cards at 320/360.
- County (Somerset, Piscataquis, Washington), town (Winthrop), species (brook trout, landlocked salmon) tables at 320, 360, 390, desktop.
- Map desktop/phone and sidebar at 320. Home, Moosehead, Clark Brook, Kennebec, best-guess lake, 404 unchanged apart from the phone header.
- No console errors on /maine/ during the filter run.

## Suggested checks
- **Filtered totals = county page** (check_site): stockings and fish, not just waters. Would catch #1.
- **Mid-word splits** (check_layout, phone/320): a word in a water name breaking across lines. Would catch #3.
- **Plurals** (check_site): "1 waters", "1 stockings" in page text.
- Tag the 817 in the county note with `data-check` so state totals cover it.

## Role file feedback
- `--widths` for screenshots.py would have saved two scripts. → Added Dec 5.
- No step for testing interactive features. → Added Dec 5 ("if the change touches JS, drive it in a browser and list what you tried").
