# Stocking Reports (trout_stalker)

Read this first. It's the briefing for any Claude session or agent working in this repo.

## What this is
stockingreports.com: Maine fish stocking reports, with a page for every stocked water and free email alerts when a water gets stocked. Owner: Daniel (not a developer). Explain things in plain English, keep it short, and give a clear recommendation over a menu of options.

## How the pipeline works
1. `.github/workflows/scrape.yml` runs twice daily (~6:17am and ~5:17pm ET). `scraper/run.py` downloads Maine IFW's `current_stocking_report.pdf`, parses it and records new stockings.
2. `scraper/match_waters.py` matches each water to a DEP lake (MIDAS id) and writes `data/waters.csv`.
3. `site/build_seo.py` plans the pages. `scraper/alerts.py` emails subscribers through Buttondown.
4. `.github/workflows/pages.yml` builds the site (`site/build_site.py`) and publishes it to GitHub Pages.
5. `.github/workflows/verify.yml` runs the free checks in `ops/checks/` after every scrape and publish. A failure emails Daniel but doesn't block publishing.

## Where things live
| Path | What | Who edits |
|---|---|---|
| `data/stockings_current.csv` | Every row in the state's current report | Scraper only |
| `data/stocking_events.csv` | Full history. **Rows are only ever added.** | Scraper only |
| `data/new_stockings.json` | Stockings first seen on the latest run (feeds alerts) | Scraper only |
| `data/fetch_log.json`, `data/state.json` | What the latest run fetched | Scraper only |
| `data/report_versions.csv` | One row per distinct report version | Scraper only |
| `data/raw/<run-date>.pdf` | The state's PDF for each version (the source of truth) | Scraper only |
| `data/waters.csv`, `data/waters_review.csv` | Lake matches; uncertain matches for review | Matcher only |
| `scraper/overrides/water_matches.csv` | Lake-match decisions Daniel approved | Claude, after Daniel's OK |
| `data/alerts_sent.csv` | Every stocking the alert step handled | Alerts only |
| `site/copy.yml` | All site wording | Daniel / Claude |
| `TODO.md` | Open items and the parked Pro list | Daniel / Claude |
| `ops/` | Agent checks, run logs, known issues | Agents |

## How to work with Daniel
- Act like a sharp, trusted colleague: give your own opinion, disagree when something's off, then help fix it.
- Before building an idea (his or yours): does it fix a real problem, is there a cheaper way, what does it cost over time?
- Trace knock-on effects beyond the obvious: page addresses, subscriber tags, other pages or files that share the same data, names or copy keys.
- Label guesses and give confidence. Change an answer only for a new fact or argument, not because of pushback.

## Hard rules
- Never hand-edit anything under `data/`. It's generated. Fix the code or add an overrides file.
- Never send emails, post publicly or change what's published without Daniel's explicit OK in chat.
- Regulations: link to the official rules only. Never reword them (liability).
- Don't mention or tease Pro anywhere on the site.
- Recency is shown by shade only; colors are reserved for species. Sentence case; 5–8px corners.
- The repo is public. No secrets, API keys or subscriber emails in files or logs.
- Daniel prefers changes pushed straight to `main` (no pull requests) once they're tested. For any `site/` change, "tested" means `ops/checks/check_site.py`, `check_layout.py` and `compare_builds.py` pass, every difference compare_builds lists is explained, and `/qa-site` (a fresh agent, not the session that made the change) finds no Blocker or Major. Keep the `data-check` tags on numbers.

## Agents
How the agent setup works: `ops/README.md`.
- `report-checker` (`.claude/agents/report-checker.md`) verifies the latest scrape run and writes `ops/runs/report-checker/<date>.md`. Start it with `/check-report`.
- `data-steward` (`.claude/agents/data-steward.md`) proposes fixes for uncertain lake matches; Daniel approves; approved ones go in `scraper/overrides/water_matches.csv`. Start it with `/review-waters`.
- `site-qa` (`.claude/agents/site-qa.md`) reviews the built site from screenshots and page text before a site change goes live. Start it with `/qa-site`.

## Known quirks
See `ops/known_issues.md` before reporting anything as a problem.

## Keeping this file useful
Every session and agent reads this file, so every extra line costs tokens and attention. Keep it under ~60 lines. Point to other files instead of copying details in. When you edit it, rewrite what's here so it stays short; don't just add to the end. The same goes for agent role files.
