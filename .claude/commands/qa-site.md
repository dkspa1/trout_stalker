---
description: Review a site change from before|after crops (lite), or a full audit when Daniel asks
---

Lite review runs once before each `staging` → `main` merge request that changes the built site (see CLAUDE.md, Branches). Full audit only when Daniel asks (usage cost).

Use the `site-qa` agent. Pass it what changed. Lite review is the default and runs on its own model (sonnet). For a **full audit**, say "full audit" and start it with the stronger model (`model: opus`).

When it's done:
1. Show Daniel its headline and any Blockers and Majors, briefly.
2. Fix Blockers and Majors, then confirm with the scripts and `ops/tools/qa_diff.py` on the fixed areas. Run the agent again only if a fix is a new visual design the scripts can't judge. Minors: list them and ask Daniel which to fix.
3. Commit only `ops/runs/site-qa/<run>/report.md` (and `ops/known_issues.md` if it proposed something). Screenshots and crops stay local; they're gitignored.

$ARGUMENTS
