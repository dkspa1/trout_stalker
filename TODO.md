# To do

## Later
- [ ] **Review uncertain lake matches.** Go through the 39 rows in `data/waters_review.csv`: low-confidence matches and unmatched ponds, mostly small club ponds and east/west pairs. Write the fixes into an overrides file so they stick across weekly refreshes. They hold under 2% of the fish; do this when the water pages go up.

## Pro: parked until it can launch as a complete product
Decision (Dec 1): launch a solid free tool first and don't mention Pro anywhere on the site. Pro launches later as a finished set of NEW features, announced to the email list. Never ship any of these free and then take them away. Free alerts stay unlimited permanently.

- [ ] Map view of all stocked waters (Pro)
- [ ] Distance: "near me" sorting, radius filter, and "alert me when anything within X miles is stocked" (Pro)
- [ ] Advanced metrics: fish per acre, density rankings, size mix (Pro)
- [ ] Alerts filtered by species and size (e.g., only brook trout, or only fish 12" and up)
- [ ] This year vs last year for each water and county (needs 2010–2025 history loaded)
- [ ] Long-term trends per water: fish per year, species mix, timing
- [ ] Forecast of when a water is likely to be stocked next, from past stocking dates
- [ ] Text alert within the hour

## Next
- [ ] Website on GitHub Pages: homepage plus a page for each water.
  - Homepage: "New this week" strip, plus a table of every water stocked this year (one row per water, running totals, filters by species, county and water type, plus search).
  - Keep all hand-written wording (headlines, blurbs, FAQ, footer) in one file, `site/copy.yml`, so Daniel can edit it on github.com. Lake names and numbers come from the data.
- [ ] Buttondown account (Daniel), then signup and alert emails (Claude).
- [ ] Buy the domain (Daniel). Recommended: stockingreports.com, plus thestockingreport.com as a redirect. whatsstocked.com was the earlier pick. Update `site/config.json` if the choice changes.
- [ ] Optimize for AI assistants (later): FAQ blocks on water pages, an expanded llms.txt, a public data/API page, citations-friendly summaries.
