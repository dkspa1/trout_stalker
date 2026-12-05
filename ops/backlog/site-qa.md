# site-qa: examples to build from

Real problems Daniel found on the live site. When we build the site-qa agent, each one becomes a check script plus a planted-problem test, so it can't come back.

## 1. Totals that read like a single stocking (Dec 4, 2026)
- **What happened:** the "Every stocked water" table had a **Fish** column beside **Last stocked**. Reading across a row ("Last stocked Nov 11 … Fish 580"), it looked like all 580 fish went in on Nov 11. Really, 580 was the total for every stocking in the seasons shown. **Species stocked** had the same problem.
- **Fix:** headers renamed to "All species stocked" and "Total fish" ("Total brook trout" when filtered), plus a note under the table summary (`table_note` in `site/copy.yml`). Same on county, town and species pages.
- **Rule for site-qa:** any number that adds up more than one stocking must say so in its label ("Total …"), and a page that shows totals next to a single date must explain the difference.
- **Follow-up (Dec 5):** "Total fish" alone still read like the latest stocking. Fix: Species, Total fish and Stockings each show the period under the heading ("Last 2 seasons", or the season picked), updated live when the season view changes. Lesson: a label has to name the period, and a note under a table is easy to skip. Second try: one period line under each of the three headers made the row uneven and repeated itself, so it became one group label ("Last 2 seasons") over the three columns, with a line under it. Lesson: say it once, where it groups the columns, and check the header row in a screenshot, not just the text.
- **How to check:** after a build, read every table header on the report and listing pages, and every stat label. Flag a number column whose label has no "Total", "last 2 seasons" or other period word.
