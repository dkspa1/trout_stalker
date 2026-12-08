# Site QA — 2026-12-08 00:26 UTC — lite: next-stocking estimates (lake pages, /maine/ Coming up card, county pages)

**Headline:** Ready to push (0 Blockers, 0 Majors, 5 Minors)
**Scripts:** check_site 16 pass / 1 WARN (known source_tie) / 0 fail · check_layout PASS · compare_builds 6/0/0 (addresses, totals, search text unchanged)
**Looked at:** 1 lake-page crop (lake-big phone), April build /maine/ desktop + phone, April county page (desktop crop, phone top), a phone crop of the Coming up card; plus a playwright check of positions and the #faq-estimates hash (opens the details at top 0).

| # | Severity | Page · width | What's wrong | What a reader would assume | Fix (file) | Confidence | Image |
|---|---|---|---|---|---|---|---|
| 1 | Minor | /maine/ and county · all | Heading "Coming up" sounds like a schedule. The subline "Usually stocked in the next 2 weeks. Estimates from past state reports." rescues it, but the heading is what gets read. | "These are scheduled for the next two weeks" | Heading "Usually stocked soon" or "Likely next". Keep the subline. (copy.yml) | medium (judgement) | phone_coming.png |
| 2 | Minor | County page · desktop/phone | Coming up in X County is at y≈9,570 of 10,761 (desktop), below the 93-row table, alert box and rules link. Most readers will never reach it. Rows in the 4-col grid also have uneven gaps when a town line wraps (Kennebec River, West Outlet). | Section is an afterthought | Move above the table, or accept it as a footer. Align grid rows (align-items/row-gap in site.css). | high on position, medium on remedy | county_coming.png |
| 3 | Minor | /maine/ · phone | Card sits after the table's first 10 rows and the footnote (y≈2,690 in the April build), so it reads as a floating box between table and charts. Desktop is better: second card in the rail, under "Stocked this week". | Fine | Optional: nothing. The "Stocked this week" card (what did happen) correctly goes first. | medium | phone_coming.png |
| 4 | Minor | /maine/ card · all | "223 more waters statewide. See your county's page." has no link; only "How we estimate" is linked. "How we estimate" is a 16px-high inline link, below 44px on phone. | Tap target is small | Link to /maine/#counties or the county list; give the link padding. (state.html, site.css) | high | phone_coming.png |
| 5 | Minor | Lake pages · all | "7 of the last 7 springs" reads fine and is clear next to "estimate" and "not a schedule". Slight oddness: a bare "Spring Apr 26 – May 24" doesn't say it's a range of when stockings fell, not a window. Also "the last 7" doesn't say the years. | Fine | Optional: "stocked in 7 of the last 7 springs". | low | lake-big-phone-1.png |

**What I checked**
- Lake-big phone: block sits under "Last stocked" and above the alert box, with a divider and no collisions. Label, pill, season and range align with the rest; the note wraps cleanly.
- April /maine/ desktop: card matches "Stocked this week" in size and weight. Eight rows, ranges like "usually Apr 1 – 29". Rows with two towns wrap to a second line, which is fine.
- April county page: no collision. Text diff: no bare "recently" or "last two seasons", sentence case, no regulation wording.
- The April build uses December data, so the card can't be judged for "not yet stocked this season" against real spring data. The "Stocked this week" card still shows Dec numbers beside it. That's a test artifact, not a site bug.
- Dec (today): the card shows one water (Beech Hill Pond, "usually Nov 19 – Dec 9"), which is reasonable. Off-season county text says "Spring stocking usually starts around Apr 6", which is clear.
- Hash link /maine/#faq-estimates opens the details on load.
- Not reviewed: the Friday email (you asked only for the phone shot; I didn't open it).

**Suggested checks:** A check that every "How we estimate" link target (#faq-estimates) exists on /maine/, and that every range on a page has start before end.
**Role file feedback:** None
