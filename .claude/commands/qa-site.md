---
description: Review the built site from screenshots before a site change goes live (or a full audit)
---

Use the `site-qa` agent to review the site. Pass it what changed, if you know (or "full audit").

When it's done:
1. Show Daniel its headline and any Blockers and Majors, briefly.
2. Fix every Blocker and Major before pushing the change, then run `/qa-site` again for those pages. Minors: list them and ask Daniel which to fix.
3. Commit only `ops/runs/site-qa/<run>/report.md` (and `ops/known_issues.md` if it proposed something). Screenshots stay local; they're gitignored.

$ARGUMENTS
