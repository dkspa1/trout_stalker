---
description: Review uncertain lake matches, then apply the ones Daniel approves
---

**Step 1: propose.** Use the `data-steward` agent to review the waters in `data/waters_review.csv`.

**Step 2: show Daniel.** Show the proposals as a short table grouped by decision (match / none / unsure): water, town, proposed DEP lake, confidence and a few words of evidence. Put low-confidence rows and any WARN rows first. Ask which to approve (for example: "all", "all high and medium", or a list to skip). Applying them changes what the public site shows, so wait for his answer.

**Step 3: apply only what Daniel approved.**
1. Record Daniel's answer for every row in a `daniel_decision` column of the agent's proposals file (Approve or Skip). This is how the agent learns from him next time.
2. Add each approved `match` or `none` row to `scraper/overrides/water_matches.csv`. Columns: `water,town,decision,midas,certainty,reason,approved_on,acres` (`acres`: blank, or `hide` when DEP's acreage covers only part of the water; see `scraper/overrides/README.md`). `certainty` is `confirmed` for a high-confidence match and `likely` for anything else Daniel approves (the lake page then says it's our best guess); leave it blank for `none`. Use the agent's evidence as the reason and today's date. Add an `unsure` row only if Daniel approves a specific lake for it, as `likely`.
3. Run `cd scraper && python match_waters.py`, then `python ops/checks/check_waters.py` (it must have no FAILs) and `python ops/checks/test_checks.py`.
4. Throw away the regenerated `data/` files (`git checkout data/`); the next scrape rebuilds them.
5. Commit the overrides file plus the agent's files in `ops/runs/data-steward/` as `data: approved lake matches <date>`, on top of `origin/main` (not `staging`, which may hold unreviewed work). Ask Daniel "Push these approved matches to main?" and push only after his yes. Pushing starts a scrape, which updates the live lake pages.
6. Tell Daniel how many lake pages gain acres, depth and a depth map, and how many rows are still open.

$ARGUMENTS
