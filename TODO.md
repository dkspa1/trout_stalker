# To do

Goal: 100 subscribers by April 1, 2027. Growth comes before new features.

## Daniel, now
- [ ] Feedback form: free Tally form with fields what's this about (wrong info / missing water / feature idea / other), message, optional email, and hidden `page` and `water` fields. Paste its link into `feedback_url` in `site/config.json` (Claude can do the paste). The footer link and a "Spot something wrong? Tell us" link on every lake page then appear, and the privacy policy adds Tally.
- [ ] Check that thestockingreport.com redirects to stockingreports.com (Cloudflare redirect rule).
- Waiting: IFW (Liz Latti, emailed Dec 7) on digital depth contours and permission to redraw them. If yes, plan depth maps on lake pages; until then lake pages keep the Lakes of Maine depth map link. Optional: link IFW's lake survey map first.

## Claude, now
- [ ] Fishing rules: 87 water pages have a near-miss IFW listing (same name, different town, or a river in sections) in `ops/review/rules_review.csv`. Propose each; Daniel approves; approved ones go in `scraper/overrides/rule_matches.csv` (path, listing = "WATER|Towns" or "none"). Until then those pages show the "couldn't match" note.
- [ ] Review the 39 uncertain lake matches in `data/waters_review.csv` with `/review-waters` (Daniel approves). They hold under 2% of the fish.

## Spring 2027 growth
- [ ] Early March: an unsent Buttondown draft of the first "Usually stocked soon" Friday email for Daniel to check. The first real ones go out around mid-March (Cumberland, York).
- [ ] Facebook/Instagram ads, late March to May (searches peak in April), small October push:
  - Target Maine, ages ~35–65+, interests fishing, fly fishing, ice fishing, hunting, outdoors.
  - Ad: "Get an email when your pond is stocked. Free." Link to a lake page or the Maine report, not the home page.
  - Test $100–200 over 2 weeks; judge on cost per sign-up before scaling.
- [ ] Free channels alongside: Maine fishing Facebook groups (check rules), r/Maine, flyers at bait shops. Social posts follow the content loop (`content/README.md`).
- [ ] Watch unsubscribes in the first spring weeks: a water can repeat in "Usually stocked soon" for up to ~4 weeks.

## Later features: all free, no paywall
- Parked (Dec 8): custom Buttondown confirmation email (now a paid Buttondown feature; revisit past ~1,000 subscribers). Radius alerts ("anything within X miles"): tabled because it would crowd the sign-up box; if revisited, offer it only on the Manage my alerts page, as town + distance (not exact location).
Decided Dec 7: no Pro tier or paywall. Money later comes from sponsorships (Friday county email and county pages are the natural slots), tips (Ko-fi), maybe ads and affiliate links. Buttondown bills by subscriber count, so `subscriber_cap` in `site/config.json` is the cost tripwire. Business setup (EIN, bank account, DBA) comes before any sponsor money. Positioning: own "stocked fish"; don't copy Fishbrain (social, catch logs) or TroutRoutes (stream maps, access points).
- [ ] Alerts filtered by species and size (e.g. only brook trout, only 12"+), as a choice on the Manage my alerts page.
- [ ] Near me: distance sorting and a radius filter on the site.
- [ ] More metrics: fish per acre (already in `data/waters.csv`, not shown), density rankings, size mix.
- [ ] This year vs last year per water and county; long-term trends per water (history is in `data/history/`).
- [ ] Tips by species, season and lake/river in "Before you go" (~25 hand-written tips, Daniel reviews); they must respect each water's rules codes (no bait tips on ALO/FFO waters, no ice tips where CI).
- [ ] Tips per water (lures, depth by species), probably AI-drafted and checked; a natural place for affiliate links later.
- [ ] Web push notifications (free): "Allow notifications" on lake pages; Android, and iPhone after "Add to Home Screen". Not Messenger/WhatsApp (per-message charges).
- [ ] Optimize for AI assistants: FAQ blocks on water pages, a fuller llms.txt, a public data page.
- Dropped with the paywall: text alerts (cost per text, no revenue), logins and Stripe.

## Housekeeping
- Zoomable map (built Dec 8; `site/assets/map2.js`): the Maine map file lives in Cloudflare R2 at maps.stockingreports.com (no Worker, "option A"). It refreshes itself on the 1st of Mar/Jun/Sep/Dec (`map-tiles.yml` uploads with the R2 token "github-map-upload", stored as GitHub secrets); a failed run emails Daniel and the old file stays. The Monday email shows its speed; over ~800 ms means move to a Worker in front (Workers paid, ~$5/month). Map screenshots for review: `map-shots.yml` → branch `qa-shots`.
- When the 2026 annual report is out (early 2027): check whether the 8 identical pairs (5 of them rainbows on Apr 23) are still listed twice. If the state dropped them, they were repeat entries: drop exact repeats the annual report removes.
- Stocking estimates (`scraper/estimates.py`): re-run the backtest each fall once the year's annual report is out. New rename candidates go in `scraper/overrides/history_renames.csv` only after Daniel's OK.
- Before adding NH/VT: subscriber tags have no state in them (`water:<slug>`, `county:penobscot`) and both states have Washington and Franklin counties, so move to state-prefixed tags first with a one-off rename script.
- Repo stays public (reviewed Dec 7, ~65% confident). Revisit if a copycat appears or the repo starts holding things that are truly ours (e.g. per-water tips).
