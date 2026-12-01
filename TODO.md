# To do

## Later
- [ ] **Review uncertain lake matches.** Go through the 39 rows in `data/waters_review.csv`: low-confidence matches and unmatched ponds, mostly small club ponds and east/west pairs. Write the fixes into an overrides file so they stick across weekly refreshes. They hold under 2% of the fish; do this when the water pages go up.

## Pro: parked until it can launch as a complete product
Decision (Dec 1): launch a solid free tool first and don't mention Pro anywhere on the site. Pro launches later as a finished set of NEW features, announced to the email list. Never ship any of these free and then take them away. Free alerts stay unlimited permanently.

- [ ] Zoomable street/satellite map with boat launches and access points (Pro). A basic statewide pin map is FREE (decided Dec 1).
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
- [ ] Free pin map (decided Dec 1): a drawn Maine outline with a pin for every lake/pond stocked in the last two seasons, a species filter and click-for-details. Recency is shown by shade only (ink = last 30 days, gray = earlier this fall/winter, pale = spring only), never by hue, because hues are reserved for species. The selected pin gets a white ring with a dark outline. County borders sit under the pins and county names on top (white halo); clicking a county name highlights its pins. For the real build, get official county polygons (the state FeatureServer query in lakes_ref.py returned nothing on Dec 1; the mockup merged town boundaries by county instead).
- [x] Buy the domains (Daniel, Dec 1, Cloudflare): stockingreports.com (primary) + thestockingreport.com (redirect).
- [ ] Connect stockingreports.com to GitHub Pages: verify the domain in GitHub account Settings → Pages; set repo Settings → Pages → Source = GitHub Actions; re-run "Publish website"; enter the custom domain; add Cloudflare DNS (4 A records → 185.199.108-111.153, CNAME www → dkspa1.github.io, DNS only); enforce HTTPS. A coming-soon page (noindex, no launch date) is staged in site/placeholder.
- [ ] Redirect thestockingreport.com → stockingreports.com (Cloudflare redirect rule).
- [ ] Optimize for AI assistants (later): FAQ blocks on water pages, an expanded llms.txt, a public data/API page, citations-friendly summaries.
