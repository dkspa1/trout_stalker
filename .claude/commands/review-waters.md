---
description: Review uncertain lake matches, then apply the ones Daniel approves
---

**Step 1: propose.** Use the `data-steward` agent to review the waters in `data/waters_review.csv`.

**Step 2: show Daniel.** Show the proposals as a short table grouped by decision (match / none / unsure): water, town, proposed DEP lake, confidence and a few words of evidence. Put low-confidence rows and any WARN rows first. Ask which to approve (for example: "all", "all high and medium", or a list to skip). Applying them changes what the public site shows, so wait for his answer.

**Step 3: apply only what Daniel approved.**
1. Add each approved `match` or `none` row to `scraper/overrides/water_matches.csv`. Columns: `water,town,decision,midas,reason,approved_on`. Use the agent's evidence as the reason and today's date. Never add an `unsure` row.
2. Run `cd scraper && python match_waters.py`, then `python ops/checks/check_waters.py` (it must have no FAILs) and `python ops/checks/test_checks.py`.
3. Throw away the regenerated `data/` files (`git checkout data/`); the next scrape rebuilds them.
4. Commit the overrides file plus the agent's files in `ops/runs/data-steward/` as `data: approved lake matches <date>`, and push to `main`.
5. Tell Daniel how many lake pages gain acres, depth and a depth map, and how many rows are still open.

$ARGUMENTS
