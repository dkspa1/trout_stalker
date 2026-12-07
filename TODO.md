# To do

## Later
- [ ] **Review uncertain lake matches.** Go through the 39 rows in `data/waters_review.csv`: low-confidence matches and unmatched ponds, mostly small club ponds and east/west pairs. Write the fixes into an overrides file so they stick across weekly refreshes. They hold under 2% of the fish; do this when the water pages go up.

## Pro: parked until it can launch as a complete product
Decision (Dec 1): launch a solid free tool first and don't mention Pro anywhere on the site. Pro launches later as a finished set of NEW features, announced to the email list. Never ship any of these free and then take them away. Free alerts stay unlimited permanently.

Ranked by what people will pay for (Dec 2). Positioning: own "stocked fish" — don't copy Fishbrain (social/catch logs) or TroutRoutes (stream maps, access points). Price ~$20/yr per state (TroutRoutes single-state $19.99, Pro $39.99; Fishbrain Pro $74.99). Later: all-states tier ~$40.

**Pro v1, fall 2027 — email/text only, no logins** (Buttondown paid subscriptions via Stripe):
- [ ] 1. Next-stocking forecast per water ("usually stocked the 3rd week of October"), from 2010–2025 history. Backtest on spring 2027 first.
- [ ] 2. Text alerts within the hour (Twilio, ~1.2–1.5¢/text, cap ~25 waters per member). Phone collected at Stripe checkout; Stripe is the source of truth. Start carrier (10DLC) registration ~1 month before launch.
- [ ] 3. Alerts filtered by species and size (e.g., only brook trout, only fish 12" and up)
- [ ] 4. "Alert me when anything within X miles is stocked" (radius alerts)
- [ ] 5. Weekly "best bets" email: top freshly stocked waters near you, Fridays in season

**Pro web, 2028 — needs logins** (hosted login service such as Outseta/Memberstack + a Cloudflare gatekeeper; the static site can't hide Pro data):
- [ ] 6. Near me: distance sorting and radius filter on the site
- [ ] 7. Advanced metrics: fish per acre, density rankings, size mix
- [ ] 8. This year vs last year for each water and county
- [ ] 9. Long-term trends per water: fish per year, species mix, timing
- [ ] 10. Rules flags per water (kids only, closed to ice fishing, special laws) as flag + link to official rules, never reworded
- [ ] 11. Zoomable street/satellite map with boat launches and access points (most work; TroutRoutes is strong here). The basic statewide pin map stays FREE. A plain text list of state public boat launches on each lake page is FREE (added Dec 3).

**Before charging:** update privacy policy and terms for payments and phone numbers; EIN, business bank account, MA business certificate (DBA); employer outside-activity check; sales tax question for an accountant.

## Next
- [x] Website built (Dec 1): `site/build_site.py`, templates, styles; report, 817 water pages, county/town/species pages, pin map, 404. Builds on every run; stays private until repo variable `SITE_LIVE=true`.
- [ ] Launch: Enforce HTTPS (repo Settings → Pages), test thestockingreport.com redirect, then set `SITE_LIVE=true` and run "Publish website" (Daniel's go-ahead). Then submit the sitemap in Google Search Console.
- [ ] Buttondown account (Daniel, later; must be done before spring ads), then signup and alert emails (Claude).
  - [x] Digest alerts (Dec 2): one email per person per run covering all their stocked waters (scraper/alerts.py groups subscribers by which stocked waters they follow). Sends are logged in data/alert_emails.csv.
  - [x] Signup cap built (Dec 2): `subscriber_cap` (1000) in site/config.json. "Publish website" reads Buttondown's count (confirmed + unconfirmed) each build; at the cap, lake-page forms switch to "Alerts are full right now" + a waitlist button. Until a Tally form exists (`waitlist_url`), the button opens an email to hello@stockingreports.com pre-filled "Waitlist: <lake>" (shows in the daily brief). Optional upgrade: Tally form with email + hidden `water` field. Waitlist is kept out of Buttondown so it doesn't add to the bill. To reopen: raise the cap. Later: script to invite waitlisters by water.
  - Add the tip line to the bottom of alert emails.
- [ ] Feedback form (Daniel): free Tally form (tally.so) with fields: what's this about (wrong info / missing water / feature idea / other), message, optional email, plus hidden fields `page` and `water` (filled from the link). Paste its link into `feedback_url` in site/config.json; footer "Feedback" link and a "Spot something wrong? Tell us" link on every lake page appear automatically, and the privacy policy adds Tally.
- [ ] "Manage my lakes" (decided Dec 2: not now; Dec 7: more worth doing before spring now that county emails exist). Today the email footer link only unsubscribes from everything, and a county follower can widen (e.g. rivers only → all waters) by signing up again but can't narrow or drop one county without help. Tags to manage: `water:<slug>` and `county:<name>[:lakes|:rivers]`. Tested Dec 7: unsubscribing then signing up again restores the old tags, so that's not a way to change choices; the FAQ tells people to email hello@ instead. Cheapest fix to test first: Buttondown's "Subscribers can edit" toggle per tag (check whether the portal lists every editable tag or only the subscriber's own). Options: (a) Buttondown portal: mark each `water:` tag "Subscribers can edit" + public_description via API in the alerts run (no server; portal likely lists every editable lake tag, so it gets long); (b) custom page via a Cloudflare Worker holding the API key + emailed sign-in link. Revisit before spring.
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
