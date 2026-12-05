---
description: Verify the latest stocking report run and log the result
---

Use the `report-checker` agent to verify the latest scrape run.

When it's done:
1. Show Daniel its headline and any "Needs Daniel" items. Keep it short.
2. Commit only the new file(s) in `ops/runs/report-checker/` (and `ops/known_issues.md` if the agent proposed something) with the message `ops: report check <date>`. Don't commit anything else. Build the commit on top of `origin/main` (not `staging`, which may hold unreviewed work), ask Daniel "Push this log to main?", and push only after his yes.
3. If there's a "Real problem", offer to fix it, but don't change any code until Daniel says yes.

$ARGUMENTS
