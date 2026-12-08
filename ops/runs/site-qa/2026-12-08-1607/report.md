# Site QA — 2026-12-08 16:07 UTC — lite: zoomable Map page + privacy page

**Headline:** Ready to push after 2 Majors are looked at (0 Blockers, 2 Majors)
**Scripts:** check_site 16/1 WARN/0 (WARN is the known source_tie note) · check_layout PASS · compare_builds 5 passed, 1 WARN (19 new addresses: map2.js, vendor basemaps lib, fonts; intended)
**Looked at:** 1 crop, 3 real-map shots from /home/claude/scratch/shots (desk-1, desk-6, phone-8), privacy page text. Changed pages: /maine/map/, /privacy/. The other 38 screenshots are identical.

| # | Severity | Page · width | What's wrong | What a reader would assume | Fix (file) | Confidence | Image |
|---|---|---|---|---|---|---|---|
| 1 | Major | Map · desktop, zoomed out | County names are not all shown or readable. Waldo and Sagadahoc are missing. Androscoggin, Lincoln and Kennebec sit on top of pins and Lincoln is clipped. The old map labelled all 16 in clear space. | Counties with no label don't exist or aren't covered. Pins hide the names, so county tap targets are unreliable. | map2.js: draw county labels above the pins with a halo, or add collision rules or per-county label anchors. Check the small SW counties. | High (it's in the real shot) | desk-1-maine.png |
| 2 | Major | Privacy | The policy covers the map being stored at Cloudflare. It doesn't say that loading the Map page sends the visitor's IP to Cloudflare (maps.stockingreports.com) and, via the vendor libraries, to nobody else. "Standard web server logs ... kept by our website host" reads as GitHub only. | Visiting the map page only touches GitHub. | legal.py: add one clause, e.g. "Cloudflare also sees your IP address and browser type when the map loads." Also fix "It also ... It also" (see 6). | Medium (wording, not legal advice) | privacy text |
| 3 | Minor | Map · phone popup | The close X is about 20px, well under the 44px target. The popup's "Last stocked Apr 9: 250 brook trout, 10 in" leaves "in" alone on a second line. The year is missing from the date here. The side card says "Apr 9, 2026". | The X is hard to hit. "10 in" reads as a stray word. | map2.js popup: enlarge the close hit area (padding) and use a non-breaking space in "10 in". Add the year if the stocking is older than the current year. | High | phone-8-popup.png |
| 4 | Minor | Map · desktop, picked state | The map column is about 700px tall, but the right column (near me, details, sign-up, latest) runs about 1,500px. That leaves a large empty area under the map. | Just looks unfinished. It is not wrong. | Optional: make the map sticky on desktop. | Medium | desk-6-page.png |
| 5 | Minor | Map · all, no street map (sandbox) | With no tiles, the map frame is much shorter than the old drawn map and the page looks sparse. This is expected here. In the real shot the height is fine. | n/a | Check that the fallback "couldn't load" state has a decent min-height. | Low (guessing) | changes/map-desktop.png |
| 6 | Minor | Privacy | "It also runs... It also stores the map..." repeats "It also" in the Cloudflare item. | Reads clumsily. | legal.py: split into two sentences. | High | text |

**What I judged**
- Zoomed out: cleaner than expected. Paper land, faded neighbours and one county line each read well, and the shades are distinguishable. It's a bit busier than the old map: pins are slightly larger in the south, and county names collide (finding 1). That's the one clear regression.
- Key: clear. The sentence says what the shades mean and each shade has a count. "Stocked earlier this fall/winter" and "spring/summer 2026" match the old card. The counts (117/372/167) equal the removed Pin colors card. The key is two columns on desktop and one on phone, with no wrapping.
- Buttons match each other in size and weight. Same style as peers. Tap height is about 40px, close to 44 (fine).
- Phone popup: name, then town · county, then last stocking, then two buttons. The hierarchy is good. The popup doesn't hide the selected pin. See 3.
- Text diff: sentence case, no bare "recently", no regulation wording. Hint "Use Ctrl + scroll to zoom the map" shows only on computers (not seen in static shots; guess, did not test).
- Privacy: Near me is stated correctly (location stays on the device). "Location" is dropped from "we do not ask for" only when map_tiles is on, which is consistent. USGS "only when you turn aerial photos on" matches the key note.
- Not exercised: JS interactions (Ctrl+scroll, Near me, popup). I did not run playwright; the caller said real-map shots came from GitHub. Say so if you want a script run.

**Suggested checks:** A check that every county on the Maine map has a visible label at the default zoom (or that county labels aren't covered by pins). A check that privacy text mentions every third-party host the Map page loads from.
**Role file feedback:** None
