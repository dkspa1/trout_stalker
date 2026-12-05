# site-qa: rubric, audit findings and design

The bar: review every page like a second-year banking associate checking a client deck the night before it goes out. Every number foots. Every label says what, where and when. Nothing is misaligned, cut off or ambiguous. Then read it again as a first-time angler and ask: **what would I wrongly assume?**

Severity:
- **Blocker:** a wrong or misleading fact on a public page, or a broken core flow (sign-up, search). Fix before anything else.
- **Major:** likely to mislead or confuse, or fails accessibility for some readers.
- **Minor:** polish (alignment, wording, consistency).

How each check runs:
- **Script:** free and deterministic, runs on every build.
- **Eyes:** judgment, done by the agent from screenshots and page text.

---

## The rubric: what's often wrong

### 1. Numbers foot (tie-outs)
| Check | How | Severity |
|---|---|---|
| The same fact shows the same number everywhere on a page (summary sentence, stat tile, chart, "What went in", history) | Script | Blocker |
| **Every cut adds back to the total:** counties = state, species = state, seasons = state, waters = state; legend counts = pins; chart bars = total | Script | Blocker |
| **No overcount or undercount across places:** a town page only counts stockings in that town; a water in several towns splits by town, and the splits add to the water's total; town pages added together equal the state total, not more | Script | Blocker |
| **Ties to the source:** our stockings and fish equal the state report's, or the difference is explained on the page (e.g. stockings outside the season window) | Script | Major |
| Home page, report and footer agree on totals and "updated" dates | Script | Major |
| Percentages add to 100 (if we ever show them) | Script | Major |

### 1b. Gut checks: does the number make sense? (the second-year associate pass)
Before trusting a total, ask whether it's plausible, and whether a reader would ask "really?". Anything surprising that's real should be explained on the page; anything that isn't real is a bug.
| Check | How | Severity |
|---|---|---|
| **Order of magnitude:** state and season totals land in the range of past seasons (once 2010–2025 history is loaded); a season that's 3x or 1/3 of normal needs a reason | Script | Major |
| **Build-over-build swings:** totals, page counts and water counts move the expected way between builds (history only grows within a season); flag any total that moves more than 5% in one run, or any drop outside the January reset | Script | Major |
| **Per-stocking sanity:** fish per stocking and length by species sit in normal ranges; outliers (20,000 fry at 1 in, 32 in lake trout broodstock) are real but should read as real on the page (e.g. "fry", "broodstock") | Script flags, eyes judge | Minor |
| **Lake sanity:** acres, depth and elevation plausible together (no 0.5 ac pond 90 ft deep); fish per acre outliers are tiny ponds, not data errors | Script | Major |
| **Top-10 smell test:** the waters, towns and counties with the most fish make sense to an angler; a surprise at the top is checked against the source PDF | Eyes | Major |
| **Coverage:** every water in the report has a page and every page has a water; no county or species silently missing | Script | Blocker |
| **Duplicates and gaps:** the same stocking never counts twice (merged pages, multi-town rivers), and none drop out | Script | Blocker |
| **Dates:** nothing after the report date; "New this week" matches the dates it shows; the season window on the page matches the data used | Script | Major |
| **Units:** inches vs feet vs acres never mixed up; rounding consistent between tile and table | Script | Major |

### 2. Every number says what it is
| Check | How | Severity |
|---|---|---|
| Unit on every number (fish, in, ac, ft) | Script | Major |
| Period on every total ("last 2 seasons", or the season picked); a total never sits next to a single date unlabeled | Script + eyes | Major |
| Scope is clear: whose total is it (this water? this town? the whole river?) | Eyes | Major |
| Dates carry a year wherever the year isn't obvious | Script | Minor |
| "Updated" says *what* was updated: our check, or the state's report | Eyes | Major |
| Counts that differ between views explain why (map shows 655 lakes, list shows 817 waters) | Eyes | Minor |

### 3. Words
| Check | How | Severity |
|---|---|---|
| One term for one thing: "Last 2 seasons" vs "last two seasons", "+" vs "and", "Fall/Winter" vs "fall/winter" | Script (term list) | Minor |
| Plain grammar: "stocked once", not "stocked 1 time"; "1 stocking" vs "2 stockings" | Script | Minor |
| US English for a Maine audience: "Check a water", not "Tick a water" | Script | Minor |
| Copy fits where it's used (no "the table above" on a page with no table) | Eyes | Major |
| Claims are literally true ("updated daily" when we check twice a day and the state updates irregularly) | Eyes | Major |
| Sentence case, no all-caps labels, no jargon (MIDAS, CI, S-9) without explanation | Script + eyes | Minor |

### 4. Charts and maps
| Check | How | Severity |
|---|---|---|
| Title names the metric and the period | Script | Major |
| Bars start at zero; direct labels sit on their own bar; month order is intentional and labeled | Eyes | Major |
| Legend matches the colors actually drawn; legend counts foot | Script | Major |
| Color is never the only signal (species always have a text label too) | Eyes | Major |
| Labels don't collide or sit under pins (Cumberland / Sagadahoc overlap) | Eyes | Minor |
| Charts compared side by side share a scale | Eyes | Major |
| Screen-reader text for each chart matches what it shows (aria-label totals foot) | Script | Major |

### 5. Typography and layout
| Check | How | Severity |
|---|---|---|
| A number never breaks from its unit ("17 / in", "664 / acres"): use a non-breaking space | Script | Minor |
| Numbers right-aligned, text left; headers aligned with their columns | Script + eyes | Minor |
| Header rows are even (one line each, or grouped) | Eyes | Minor |
| No ragged grids or orphans (8 cards in a 5-column grid leaves a gap) | Eyes | Minor |
| Balanced white space (the small map in a large empty card) | Eyes | Minor |
| Same component looks the same on every page; nothing cut off or overlapping | Eyes | Minor |
| **Nothing runs past its box** (cards, alert box, tables) and no page scrolls sideways, at desktop, laptop and phone widths; long names ("Clark Brook (Magurrewock Stream)") and the longest species ("landlocked salmon") are the stress cases | Script (`check_layout.py`) | Major |
| Redundant text removed (every row on the Androscoggin County page saying "Androscoggin County") | Eyes | Minor |
| Date formats consistent (Nov 19 vs Nov 19, 2026) within a page | Script | Minor |

### 6. Accessibility
| Check | How | Severity |
|---|---|---|
| Automated scan (axe-core) on every page type: zero serious issues | Script | Major |
| Button and link names match their visible text, so voice control works ("Alert me") | Script | Major |
| No empty table headers | Script | Minor |
| Contrast at least 4.5:1 for text, including disabled buttons and faint notes | Script | Major |
| Visible keyboard focus; everything reachable by Tab | Script + eyes | Major |
| Tap targets at least 44 px on phones | Script | Major |
| Species colors still tell apart under red-green color blindness (brook green vs rainbow red) | Script (simulate) | Major |
| Page still works at 200% zoom | Script | Minor |

### 7. Phone
| Check | How | Severity |
|---|---|---|
| Nothing wider than the screen | Script | Major |
| Hidden columns don't hide meaning (if Total fish is hidden, is the period still clear?) | Eyes | Minor |
| Sign-up form usable one-handed | Eyes | Minor |

### 8. Trust and liability
| Check | How | Severity |
|---|---|---|
| Regulations are only linked, never reworded | Script | Blocker |
| No mention or tease of Pro | Script | Blocker |
| Sources credited on every page with data | Script | Major |
| Best-guess note on every "likely" lake match | Script | Major |
| Not-affiliated-with-the-state disclaimer present | Script | Major |

### 9. Plumbing
| Check | How | Severity |
|---|---|---|
| No broken internal links; external links answer | Script | Major |
| No script errors in the browser console | Script | Major |
| Unique page title and description on every page, right length | Script | Minor |
| Sign-up form submits (to a test address, never a real one) | Script | Blocker |

### 10. Knock-on effects of a change (second and third order)
A change can be right where it's made and break something somewhere else. Before any site change goes live, compare the new build with the last one.
| Check | How | Severity |
|---|---|---|
| **Page addresses stay the same:** list every address that disappears or appears; a removed address needs a reason (e.g. two pages for one lake merging) | Script (diff vs last build) | Blocker |
| **Subscriptions still map:** every water a subscriber follows (`water:<slug>` tag) still has a page | Script | Blocker |
| **A fix didn't create a new problem:** check results before vs after; any new failure anywhere on the site, not just on the page changed | Script | Major |
| **A copy change lands everywhere it's used:** list every page that uses the edited `copy.yml` key, and read it in each context (the "table above" on the map page) | Script lists, eyes read | Major |
| **Totals and counts move only where expected:** a change to matching or layout shouldn't move fish totals; if it does, explain why | Script | Major |
| **Things outside the site:** sitemap, search listings, email alert wording, the Monday status email, the agents' checks | Eyes | Major |

Examples from Dec 4–5: approving lake matches would have changed 26 page addresses (and the subscriptions tied to them); editing the overrides file didn't re-run the matcher, which would have caused a false-alarm email; the grouped-header fix left empty table headers (an accessibility error).

---

## Audit findings, Dec 5, 2026 (13 page types, desktop and phone)

Layout items (#10 look, #11, #12, #13, #14, #15) are left for the planned redesign. Clean: no overflow on phones, no console errors, no broken internal links. All 817 lake and river pages foot across five places. Counties foot to the state total exactly. The two seasons foot to the state total exactly. No implausible lake geometry.

| # | Finding | Where | Severity |
|---|---|---|---|
| 1 | **FIXED Dec 5.** **Town pages count a river's whole total.** Solon's page lists the Kennebec River with 10,750 fish; only 1,575 went in at Solon. The row's town says "Anson". Town pages added up show 1,077,368 fish, 13% more than the state stocked. | 229 town pages | **Blocker** |
| 2 | FIXED Dec 5. "Alert me" buttons announce a different name than their visible text, which breaks voice control | Every page with the button (687 on the brook trout page) | Major |
| 3 | FIXED Dec 5. Map page sign-up says "Tap Alert me on any water in the table above"; there's no table on the map page | Map | Major |
| 4 | ~~"Updated Dec 4" reads as the state's report date~~ **Withdrawn: Claude's error.** The state did publish a report dated Dec 4; the audit relied on an earlier date instead of re-checking `data/state.json`. Lesson for site-qa: verify every "this date is wrong" finding against the source file before reporting it. | — | — |
| 5 | FIXED Dec 5 ("checked twice a day"). Home headline says "updated daily", the steps say "twice a day", and the state updates on its own schedule | Home, report | Major |
| 6 | FIXED Dec 5 ("once", "twice"). "was stocked 1 time" | 435 lake pages | Minor |
| 7 | FIXED Dec 5 (non-breaking spaces). Numbers break from their units ("17 / in", "664 / acres") | Report and listing tables | Minor |
| 8 | "Last 2 seasons" vs "last two seasons"; "+" vs "and" in the same page | Report, lake pages | Minor |
| 9 | FIXED Dec 5. Empty table headers in the new group row (introduced Dec 5) | Report and listing tables | Minor |
| 10 | Wording FIXED Dec 5 ("Pick a water above first"); look and pre-ticking left for the redesign. Disabled sign-up button: "Tick a water above first", brown on brown, looks clickable; on a lake page the lake should already be ticked | Lake pages, map | Minor (UX) |
| 11 | Small map inside a wide card leaves a large empty area | Lake pages | Minor |
| 12 | "New this week": 8 cards in a 5-column grid leaves a ragged second row | Home, report | Minor |
| 13 | County name repeated on every row of a county page | County pages | Minor |
| 14 | Map labels collide (Cumberland/Sagadahoc) and sit under pins (Penobscot) | Map | Minor |
| 15 | Brook trout page is 64,000 px tall: every row and button rendered at once | Species pages | Minor |
| 16 | **Doesn't tie to the source, unexplained:** the state report has 1,814 stockings, the site shows 1,812. The 2 missing (440 fish, Jan 29, 2026) belong to Fall/Winter 2025–26, outside the window. Correct, but a reader comparing with the state PDF can't tell why. | Report, home | Major |
| 18 | **FIXED Dec 5. Lakes on a county line fell off a town page.** Thompson Lake (Poland, Androscoggin / Otisfield, Oxford) was filed under one county, so its 750 fish at Otisfield were missing from Otisfield's page. Found by footing town pages against the raw data after fix #1. Towns now foot exactly: town pages 694,049 + towns without a page 257,502 = 951,551. | Town pages | Blocker |
| 19 | **FIXED Dec 5, found by `check_site.py`. County pages filed county-line lakes in one county.** Counties added to the state total, but 11,150 fish sat in the wrong county: Moosehead (1,500 at Rockwood, Somerset) wasn't on the Somerset page at all; also East Grand (Washington), Pemadumcook Chain (Piscataquis), Thompson (Oxford). The hand audit's "counties foot" missed it because the errors cancel out. Lesson: foot every cut against the raw data, not only the sum. Fixed the same way as towns. | County pages and their search descriptions | Blocker |
| 20 | FIXED Dec 5, found by `check_site.py`. Kennebec row on Solon's page showed "Solon" but sorted as "anson" | Town pages | Minor |
| 21 | **FIXED Dec 5, found by Daniel, then `check_layout.py`. Text ran past its box after redesign step 1.** "One species per line" (7668186) made species lines never wrap, which is right in tables but pushed "50 landlocked salmon, 15 in" past the home and report cards. The new layout check then found the same cause on species-page tables on phones (17px too wide) and long names in the alert box (one page scrolled sideways at laptop width). The Dec 5 audit's "no overflow on phones" was true before the redesign; nothing re-checked it after. Lesson: the number checks read text and can't see layout, so a style change needs a rendered check. | Home, report, species pages, lake pages | Major |
| 17 | Real outliers read as errors: 20,000 brook trout at 1 in (fry, Cold Stream, Enfield); 32 in lake trout (broodstock, Messalonskee, Maranacook); 1,333 fish per acre (0.3 ac ice pond). Worth a word on the page ("fry", "broodstock") | Lake pages, tables | Minor |

## Earlier examples (from Daniel)
- **Totals that read like a single stocking (Dec 4).** "Fish" beside "Last stocked" looked like all the fish went in on that date. Fixed with "Total fish" and a period label. Follow-up (Dec 5): three per-column period lines made the header uneven and repetitive, so it became one group label over the three columns. Lessons: a label must name its period, a note under a table is easy to skip, say it once where it groups the columns, and check headers in a screenshot.

---

## Design (proposed)
**Built Dec 5:** `check_site.py` (the tie-outs in section 1 that compare pages with the data, plus search descriptions and the source tie) and `compare_builds.py` (section 10: addresses, subscriber tags, totals, search text, new failures), with planted-problem tests. Not built yet: gut checks (1b), label/term lint, units, accessibility scan, links, liability.
1. **Scripts first** (`ops/checks/check_site.py`): tie-outs (every cut adds back; town splits; source tie), gut checks (ranges, outliers, swings vs the last build), label and term lint, unit breaks, accessibility scan, links, liability. They run free on every build in `verify.yml`. A Blocker fails the run and emails Daniel.
2. **A fixed sample of edge-case pages** (`ops/checks/site_sample.json`): every page type, plus the hard cases: a multi-town river, a "likely" match, a kids-only pond, a water with no lake data, a pond with no boat launch, the biggest and smallest totals, a town with one water.
3. **The agent** (`site-qa`): renders that sample on desktop and phone, reads it with the rubric and the first-time-angler test, and writes findings with screenshots and severity to `ops/runs/site-qa/`. It proposes fixes and never edits the site. It runs after any `site/**` change, and does a full sweep monthly.
4. **Every confirmed finding becomes a test**, like the Fish column example, so it can't come back.
5. **How it reports:** like a sharp colleague, not a cheerleader. Lead with what's wrong, rank by severity, label guesses with a confidence level, and say plainly when something isn't worth fixing.
