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
- [x] Website built (Dec 1): `site/build_site.py`, templates, styles; report, 817 water pages, county/town/species pages, pin map, 404. Builds on every run; stays private until repo variable `SITE_LIVE=true`.
- [ ] Launch: Enforce HTTPS (repo Settings → Pages), test thestockingreport.com redirect, then set `SITE_LIVE=true` and run "Publish website" (Daniel's go-ahead). Then submit the sitemap in Google Search Console.
- [ ] Buttondown account (Daniel, later; must be done before spring ads), then signup and alert emails (Claude).
  - Signup cap: `subscriber_cap` in site/config.json (start ~1,000). Each build reads the subscriber count from the Buttondown API (key stored by Daniel as a GitHub secret); at the cap, forms switch to "Alerts are full right now. Leave your email for the waitlist" (waitlist tag, no alerts sent). Daniel raises the number to reopen.
  - Add the tip line to the bottom of alert emails.
- [ ] Web push notifications (free, no per-message cost): "Allow notifications" on lake pages; works on Android; iPhone only after "Add to Home Screen". A free extra next to email. Not Messenger/WhatsApp (Meta now charges per message for re-engagement and needs ad-permission approval).
- [ ] Facebook/Instagram ads, spring 2027 (only after email alerts work):
  - Run late March to May (searches peak in April), small October push.
  - Target: Maine, ages ~35–65+, interests fishing, fly fishing, ice fishing, hunting, outdoors.
  - Ad: "Get an email when your pond is stocked. Free." Link to a lake page or the Maine report, not the home page.
  - Test $100–200 over 2 weeks; judge on cost per email sign-up before scaling.
  - Free channels alongside: Maine fishing Facebook groups (check rules), r/Maine, flyers at bait shops.
  - Needs a privacy policy page before running ads (add to site).
- [ ] Free pin map (decided Dec 1): a drawn Maine outline with a pin for every lake/pond stocked in the last two seasons, a species filter and click-for-details. Recency is shown by shade only (ink = last 30 days, gray = earlier this fall/winter, pale = spring only), never by hue, because hues are reserved for species. The selected pin gets a white ring with a dark outline. County borders sit under the pins and county names on top (white halo); clicking a county name highlights its pins. Built Dec 1; county lines come from town boundaries and are footnoted as approximate. Swap in official county polygons if a source turns up.
- [x] Buy the domains (Daniel, Dec 1, Cloudflare): stockingreports.com (primary) + thestockingreport.com (redirect).
- [ ] Connect stockingreports.com to GitHub Pages: verify the domain in GitHub account Settings → Pages; set repo Settings → Pages → Source = GitHub Actions; re-run "Publish website"; enter the custom domain; add Cloudflare DNS (4 A records → 185.199.108-111.153, CNAME www → dkspa1.github.io, DNS only); enforce HTTPS. A coming-soon page (noindex, no launch date) is staged in site/placeholder.
- [ ] Redirect thestockingreport.com → stockingreports.com (Cloudflare redirect rule).
- [ ] Optimize for AI assistants (later): FAQ blocks on water pages, an expanded llms.txt, a public data/API page, citations-friendly summaries.
