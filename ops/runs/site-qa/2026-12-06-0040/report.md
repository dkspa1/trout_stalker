# Site QA — 2026-12-06 00:40 UTC — lite: /maine/ table-first redesign, alert box footnote, alert email wording

**Headline:** Ready to push (0 Blockers, 0 Majors, 3 Minors)
**Scripts:** check_site 16/1 WARN/0 (WARN is the known source_tie note) · check_layout PASS · compare_builds 6/0/0 (all addresses and totals unchanged)
**Looked at:** 4 crops, 2 full-width crops, /maine/ and a lake page (lake-big), plus a playwright run on /maine/ at 1280 wide

| # | Severity | Page · width | What's wrong | What a reader would assume | Fix (file) | Confidence | Image |
|---|---|---|---|---|---|---|---|
| 1 | Minor | /maine/ rail · desktop | "Fish stocked by month" and "What went in" don't say which period or what the % counts. Months are letters only (M A M J...) with no year. | % is share of fish (it is), but a reader may think share of stockings or of this week | Title "Share of fish stocked, since Mar 2026"; chart title "Fish stocked by month, Mar 2026 to Feb 2027" (state.html, copy.yml) | medium | changes/report-desktop.png |
| 2 | Minor | /maine/ table · all | Stockings column is gone, so the stocking count only shows after you open a row. The "Since Mar 2026" header now sits over Species and Total fish only. | Total fish is for the period tabbed above, which is correct | None needed; optional | low | changes/report-desktop.png |
| 3 | Minor | /maine/ table · phone | Cards show "Dec 2, 2026 · 50 / landlocked salmon, 15 in" split over lines, and the county wraps ("Washington / County") beside the Alert me button. Phone cards also no longer show total fish or species list. | Fine, just cramped | Put the stocking on its own line, or use "Washington Co." (site.css) | medium | changes/report-phone-focus2-1.png |

**What I checked**
- Playwright (1280x800, site/build): table renders 25 rows, no console or page errors, scrollWidth 1280 (no horizontal scroll). Searching "sebago" gives 5 rows (Little Sebago Lake first). Brook trout pill filters correctly. Opening a row shows its stockings table and "Open lake page". Map is a plain link, so no JS to test.
- Text: no bare "recently" or "last two seasons", sentence case, no Pro, no regulation wording. The summary line (817 waters, 1,812 stockings, 951,551 fish since March 2026) matches the old boxes and check_site.
- Alert box (lake-big, phone and desktop): the new footnote is smaller and quieter than the note, sits below "+ Add more waters", and doesn't crowd it. "In the same update" is accurate and clearer than "stocked on the same day". The footnote correctly sets the delay expectation.
- Alert emails (scraper/alerts.py) were not screenshotted; I didn't review the wording diff.
- New this week: rail on desktop, swipeable row on phone (second card clipped at the right edge on purpose). Dates are consistent with the table (Dec 2, Dec 1).

**Suggested checks:** A check that "What went in" percentages sum to 100% and that the rail's month totals equal the table's total fish.
**Role file feedback:** None
