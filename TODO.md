# To do

## Later
- [ ] **Review uncertain lake matches.** Go through the 39 rows in `data/waters_review.csv`: low-confidence matches and unmatched ponds, mostly small club ponds and east/west pairs. Write the fixes into an overrides file so they stick across weekly refreshes. They hold under 2% of the fish; do this when the water pages go up.

## Later features: all free, no paywall
Decision (Dec 7): there will be no Pro tier or paywall. Everything below is a free feature when built. This replaces the Dec 1–2 Pro plan (Pro v1 email/text, Pro web with logins, ~$20/yr). Money comes from sponsorships (Friday county email and county pages are the natural slots), tips (Ko-fi) and maybe ads. Buttondown bills by subscriber count, so `subscriber_cap` in site/config.json stays the cost tripwire.

Positioning still: own "stocked fish" — don't copy Fishbrain (social/catch logs) or TroutRoutes (stream maps, access points).
- [ ] Next-stocking forecast per water ("usually stocked the 3rd week of October"), from 2010–2025 history. Backtest on spring 2027 first.
- [ ] Alerts filtered by species and size (e.g., only brook trout, only fish 12" and up): a choice on the Manage my alerts page.
- [ ] "Alert me when anything within X miles is stocked" (radius alerts)
- [ ] Near me: distance sorting and radius filter on the site
- [ ] More metrics: fish per acre (already in data/waters.csv, not shown), density rankings, size mix
- [ ] This year vs last year for each water and county; long-term trends per water (fish per year, species mix, timing)
- [ ] Rules flags per water (kids only, closed to ice fishing, special laws) as flag + link to official rules, never reworded
- [ ] Zoomable street/satellite map with boat launches and access points (most work; TroutRoutes is strong here)
- Dropped with the paywall: text alerts (Twilio ~1.2–1.5¢/text with no revenue to cover it; use free web push instead), logins/Stripe/hosted login service.
- No longer needed for Pro: making the repo private before loading 2010–2025 history (revisit only if copying becomes a worry). Business setup (EIN, bank account, DBA) is still needed before taking sponsorship money.

## Next
- [x] Website built (Dec 1): `site/build_site.py`, templates, styles; report, 817 water pages, county/town/species pages, pin map, 404. Builds on every run; stays private until repo variable `SITE_LIVE=true`.
- [ ] Launch: Enforce HTTPS (repo Settings → Pages), test thestockingreport.com redirect, then set `SITE_LIVE=true` and run "Publish website" (Daniel's go-ahead). Then submit the sitemap in Google Search Console.
- [ ] Buttondown account (Daniel, later; must be done before spring ads), then signup and alert emails (Claude).
  - [x] Digest alerts (Dec 2): one email per person per run covering all their stocked waters (scraper/alerts.py groups subscribers by which stocked waters they follow). Sends are logged in data/alert_emails.csv.
  - [x] Signup cap built (Dec 2): `subscriber_cap` (1000) in site/config.json. "Publish website" reads Buttondown's count (confirmed + unconfirmed) each build; at the cap, lake-page forms switch to "Alerts are full right now" + a waitlist button. Until a Tally form exists (`waitlist_url`), the button opens an email to hello@stockingreports.com pre-filled "Waitlist: <lake>" (shows in the daily brief). Optional upgrade: Tally form with email + hidden `water` field. Waitlist is kept out of Buttondown so it doesn't add to the bill. To reopen: raise the cap. Later: script to invite waitlisters by water.
  - Add the tip line to the bottom of alert emails.
- [ ] Feedback form (Daniel): free Tally form (tally.so) with fields: what's this about (wrong info / missing water / feature idea / other), message, optional email, plus hidden fields `page` and `water` (filled from the link). Paste its link into `feedback_url` in site/config.json; footer "Feedback" link and a "Spot something wrong? Tell us" link on every lake page appear automatically, and the privacy policy adds Tally.
- [ ] "Manage my alerts" page (built Dec 7, off until set up): `/manage/#<subscriber id>` linked from every email; the Worker in `worker/` reads and saves only `water:` and `county:` tags. To switch on: Daniel does the one-time Cloudflare setup in `worker/README.md`, we test on the preview with a test subscriber, then set `manage_api` in site/config.json. Tested Dec 7: unsubscribing then signing up again restores the old tags, so the page is the only self-serve way to drop a choice. Later: tags have no state in them (`water:<slug>`, `county:penobscot`); before adding NH/VT (both have Washington and Franklin counties) move to state-prefixed tags with a one-off rename script.
- [ ] Buttondown confirmation email (Daniel): plain wording, "Confirm your Stocking Reports alerts".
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

## Stocking estimates (live on staging Dec 7; method in scraper/estimates.py)
- Rename list: old report names that are the same water as a page today go in scraper/overrides/history_renames.csv (history_water, history_town, water, town, note), only after Daniel's OK. Most unmatched old names are simply waters with no page now (not stocked in the last two seasons) and need nothing.
- Friday email also goes out for "Usually stocked soon" alone (decided Dec 7). Watch unsubscribes in the first spring weeks; the same waters can repeat for up to ~4 weeks.
- Re-run the backtest each fall once the year's annual report is out.
