# site-qa: examples to build from

Real problems Daniel found on the live site. When we build the site-qa agent, each one becomes a check script plus a planted-problem test, so it can't come back.

## 1. Totals that read like a single stocking (Dec 4, 2026)
- **What happened:** the "Every stocked water" table had a **Fish** column beside **Last stocked**. Reading across a row ("Last stocked Nov 11 … Fish 580"), it looked like all 580 fish went in on Nov 11. Really, 580 was the total for every stocking in the seasons shown. **Species stocked** had the same problem.
- **Fix:** headers renamed to "All species stocked" and "Total fish" ("Total brook trout" when filtered), plus a note under the table summary (`table_note` in `site/copy.yml`). Same on county, town and species pages.
- **Rule for site-qa:** any number that adds up more than one stocking must say so in its label ("Total …"), and a page that shows totals next to a single date must explain the difference.
- **How to check:** after a build, read every table header on the report and listing pages, and every stat label. Flag a number column whose label has no "Total", "last 2 seasons" or other period word.
