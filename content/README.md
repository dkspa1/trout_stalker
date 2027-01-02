# Social content

Plan: the "Social content loop" doc in the claude.ai project. This folder holds what agents read and write.

## Tracking
- Every post link carries `?src=<channel>-<mmdd>`: `fb-1207` (Page post), `grp-<group>-1209` (a post written for one group), `fb-page` (the Page's Website button). Lowercase letters, digits and dashes, up to 40 characters.
- Label a link with the day it starts running. If it starts on another day, add the real start date to `src_dates.csv`. Don't reuse a label the next year.
- `site/assets/picks.js` remembers the newest `src` for 30 days and adds the tag `src:<value>` to any sign-up.
- `ops/tools/social_results.py` (Fridays, `social-results.yml`) writes `results.csv`: new confirmed and pending sign-ups per `src`, plus re-sign-ups from people already subscribed. Counts only. **The repo is public, so these numbers are too.**
- Not in `results.csv`: Reels (their links can't be clicked; judge them on follows from Daniel's weekly Page Insights export), group shares of a Page post (they count as the Page post), and anyone who types the address by hand.

## Reading the numbers (every agent, every time)
Small numbers mostly show noise. Until the gate below is met, the numbers describe what happened and nothing more.
1. **The gate:** no change to the playbook from sign-up data until there are 20 tracked posts or 100 sign-ups from social. `results.csv` says this in its `can_judge` column; obey it. Before the gate, Daniel's weekly picks are the score.
2. **Report numbers with their count.** Write "fb-1207: 3 sign-ups", never "fb-1207 did 3x better". Under ~10 sign-ups per post, even a 2x gap is noise.
3. **One post proves nothing.** An idea moves from "To test" to "Proven" only after it beats the alternatives in at least 3 posts.
4. **Compare like with like:** same channel and format, similar season. Stocking season (Apr–May, Oct) lifts every post; a group share lifts one.
5. **Say what you don't know.** If a result could be explained by timing, the season or one big share, say so instead of crediting the hook.
