# Site QA — 2026-12-05 19:23 UTC — change review: county/town tiles keep "N waters" on one line with a lighter count; table dates/counts never wrap

**Headline:** 2 to fix before pushing (0 Blockers, 2 Majors). Also 3 older Majors this change didn't cause; they shouldn't hold up the push.

First site-qa run. The change fixes the "27 / waters" wrap, but it causes a new problem in the same spot. Tiles are too narrow for name plus "N waters", so on desktop "Androscoggin" now runs straight into "27 waters". On county pages, more than four times as many town names wrap, some onto three lines. One CSS value fixes both (see #1).

(Saved by the calling session: the agent's harness blocked its own write.)

## Scripts
check_site: 14 passed, 1 warning, 0 failed · check_layout: PASS · compare_builds: 6 passed, 0 warnings, 0 failed
- WARN source_tie: the state report has 1,814 stockings and the site shows 1,812. The 2 missing are older than the window, which is correct, but no page tells the reader why. This is already logged as audit #16 and is still open.
- The new label-split rule works. Run against the origin/main build, it FAILs on "27 waters" (/maine/, desktop) and "Dec 2, 2026" (phone, 5 pages), the two problems Daniel reported. The after build passes.
- compare_builds `--keep` doesn't keep the "before" build: the `finally` block removes that git worktree. Rebuilt "before" from `git archive origin/main` with today's data (/tmp/qa-before).

## What changed (before vs after)
- Pixel diff of the 22 standard shots: 21 identical. lake-big-desktop changed: "75,473 acres" in the lake facts table no longer wraps (from moving `td .num { white-space: nowrap }` to every width). Not described, but an improvement.
- Text diff shows only the county page change (town tiles go from "2" to "2 waters").
- The changed tiles sit below the two captured screens, so extra element shots of `.county-links` were taken at 1280/1024/390, before and after, and name-to-count gaps and line counts measured on /maine/ plus 5 county pages at 11 widths (360–1440).

## Findings
| # | Severity | Page · width | What's wrong | What a reader would assume | Fix (file) | Confidence | Screenshot |
|---|---|---|---|---|---|---|---|
| 1 | **Major** (new) | /maine/ "Browse by county" · desktop 1200–1440, and ~900 | "Androscoggin" touches "27 waters" (gap −1px at 1200–1440; 11px overlap at 900; Cumberland 2px, Washington 6px). Tile content (~178px) is narrower than name + 12px gap + count, and `.nm { min-width: 0 }` lets the name spill into the gap. | "Androscoggin27" | `site/assets/site.css`: `.county-links { grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); }`. Injected and tested: 0 collisions on 6 pages × 8 widths. At 1280 the 16 counties become a clean 4×4 grid. | high (measured) | extra/report-counties-desktop-after.png |
| 2 | **Major** (new) | County pages, town tiles · desktop, laptop, 768–900 | Adding "waters" squeezed names: on Somerset at 1280, 13 of 29 town names wrap (3 before); "Bald Mountain / Twp T2" runs to 3 lines; tile heights mixed (52/76px). 134 wrapped tiles across 5 county pages × 8 widths. | Messy; "Twp" or "Plt" alone reads as a separate place | Same CSS as #1: wraps 134 → 21, no 3-line names, uneven rows 21 → 11 of 40 page-widths. 260px gets 13 wraps but loses a laptop column. | high (measured) | extra/county-somerset-towns-desktop-after.png vs -before.png |
| 3 | Major (older) | /maine/ county tiles vs county pages · all | Tile "Somerset 92 waters" vs page "93 waters stocked"; also Oxford 86/87, Piscataquis 96/97, Washington 63/64. Tiles count a water only in its main county (`site/build_site.py:353`); county pages include county-line lakes (fix #19). | One of the two numbers is wrong | Count tiles from the same membership the county page uses; note under the grid that county-line lakes count in both (tiles then add to 821, not 817). | high | somerset-county tile "93" |
| 4 | Major (older) | Town tiles, town page titles, table Town column · all | Names truncated by the state PDF shown as-is: "Township 6 North Of", "Grand Lake Stream P", "Taunton & Raynham A", "Sandwich Academy G", "Rockwood Strip T1 R"; also in page addresses and titles. | Site is broken or sloppy | Display-name overrides file (truncated → full name) applied at build. If addresses change, keep or redirect the old ones. | high | county-*-towns-* |
| 5 | Major (older, per rubric) | Every page header · phone | Nav links 22px tall; "Get alerts" 38px; rubric minimum 44px. Spacing probably still meets WCAG AA. | Mis-taps | Header nav on phone: `min-height: 44px; display: inline-flex; align-items: center` | high (measurement), medium (severity) | home-phone.png |
| 6 | Minor | Report, species, county, town tables · desktop, worse on phone | Water sub-line: "·" starts a line ("Cumberland County / · 106 acres"), county splits ("Androscoggin / County · 28 acres") | Sloppy | No-wrap spans for "X County" and "N acres", "·" attached to the first. On county pages drop the county (audit #13). | high | species-desktop.png |
| 7 | Minor | Last stocked column, "Also stocked" sidebar · desktop | Species and sizes orphaned: "50 landlocked / salmon, 15 in", "50 brook trout, / 18 in" | Hard to scan | Non-breaking spaces inside species names; keep count + species + size together, or a minimum column width | high | report-desktop.png, species-desktop.png |
| 8 | Minor | Map pin card · phone | "828 / acres" splits number from unit (label-split rule misses it: element holds more text) | Sloppy | Non-breaking space in the map card template | high | map-phone.png |
| 9 | Minor | Water pages, launches, titles · all | Title-casing breaks abbreviations: "Wayne F&g Club Pond" (5 places incl. title), "T3 R15 Wels", "Tc R2 Wels"; town tiles show "WELS" | Typos | Keep short all-caps tokens (WELS, BKP, WKR, F&G) when title-casing | high | town-desktop.png, lake-big-desktop.png |
| 10 | Minor | Moosehead Lake · all | Subtitle puts "Rockwood Strip T1 R" in Piscataquis County; it's in Somerset | All three towns are in Piscataquis | Name both counties for county-line waters | high (fact), medium (severity) | lake-big-desktop.png |
| 11 | Minor | River pages · all | Kennebec subtitle lists 3 of 6 stocked towns | Not stocked at Solon | List every town, or "… and 3 more towns" | high | river-desktop.png |
| 12 | Minor | Town pages · all | Intro says "in and around Winthrop" but lists only Winthrop | Nearby towns included | `site/copy.yml`: "Stocked waters in Winthrop" | medium | town-desktop.png |
| 13 | Minor | Map legend · all | "Stocked earlier this fall/winter" (no year, lower case) vs "Fall/Winter 2026–27" elsewhere | Inconsistent | `site/copy.yml`: "Stocked earlier in Fall/Winter 2026–27" | high | map-desktop.png |

Other Minors: /maine/ phone "By species:" splits "Rainbow / trout"; long-name breadcrumb on phone ends a line with "›"; map county labels collide (audit #14, open); phone county list is ~1,000px of full-width tiles; map desktop card ends ~350px above the sidebar.

## Looked fine
- Home (desktop, phone): totals, "checked twice a day", New this week cards, footer.
- Maine report top: stat tiles, "Since Mar 2026" header, filters. County tiles fine at 1024, 1100 and all phone widths.
- Map: legend counts foot (144 + 344 + 167 = 655 pins).
- Species (brook trout), county (Somerset) table, town (Winthrop) table and rules card.
- Lake (Moosehead): season blocks, facts table on one line, regulations linked only.
- River (Kennebec): seasons foot (7,350 + 3,400 = 10,750).
- Long name (Clark Brook): title, alert box, table fit at both widths.
- Best-guess lake (Big Eddy Pond): note present. 404 page.
- No Pro mentions; regulations only linked; sentence case in body text.
- Tile count contrast ~6.5:1; count 400/15px vs name 500/16px reads secondary as intended.

## Suggested checks
- **Siblings touching** (check_layout): name and count closer than ~8px in a flex row. → Built Dec 5 as `text-collides` (<4px).
- **Ragged grid rows** (check_layout): tile heights in one row differ by >10px, or a name runs to 3+ lines.
- **Separator at a line start** (check_layout): "·" or "›" starting or ending a rendered line.
- **Number + unit split inside longer text** (check_layout): scan ranges for `\d[\d,]* (acres|in|ft|fish|waters)` broken across lines.
- **Tile = page** (check_site): each tile's "N waters" equals the page it links to. → Built Dec 5 as `tiles_match_pages`.
- **Truncated names** (check_site): town names ending in a single capital, "Of", or a cut-off token.
- **Abbreviation casing** (check_site): flag `F&g`, `Wels`, `Bkp`, `Wkr`, `Nbkp` in page text.

## Role file feedback
- `compare_builds.py --keep` didn't keep the before build. → Fixed Dec 5 (copies it to `kept-before`).
- `screenshots.py` only captures two screens. → Fixed Dec 5 (per-page close-ups + `--focus`).
- Reply length: caller's request should win. → Role file updated.
- Agents may be blocked from writing the log; caller saves it. → Role file updated.
