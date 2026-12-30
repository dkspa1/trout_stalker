# Stocking Reports (trout_stalker)

Read this first. It's the briefing for any Claude session or agent working in this repo.

## What this is
stockingreports.com: Maine fish stocking reports, with a page for every stocked water and free email alerts when a water gets stocked. Owner: Daniel (not a developer). Explain things in plain English, keep it short, and give a clear recommendation over a menu of options.

## How the pipeline works
1. `.github/workflows/scrape.yml` runs twice daily (~6:17am and ~5:17pm ET). `scraper/run.py` downloads Maine IFW's `current_stocking_report.pdf`, parses it and records new stockings.
2. `scraper/match_waters.py` matches each water to a DEP lake (MIDAS id) and writes `data/waters.csv`.
3. `site/build_seo.py` plans the pages. `scraper/alerts.py` emails water followers through Buttondown; `scraper/county_digest.py` sends the Friday county email (tags `county:<name>[:lakes|:rivers]`), which also lists waters usually stocked soon. `scraper/estimates.py` makes those "usually stocked" ranges from the 2010–2025 annual reports (method in its docstring).
4. `.github/workflows/pages.yml` builds the site (`site/build_site.py`) and publishes it to GitHub Pages.
5. `.github/workflows/verify.yml` runs the free checks in `ops/checks/` after every scrape and publish. A failure emails Daniel but doesn't block publishing.

## Where things live
| Path | What | Who edits |
|---|---|---|
| `data/stockings_current.csv` | Every row in the state's current report | Scraper only |
| `data/stocking_events.csv` | Full history. **Rows are only ever added.** Read it through `scraper/events.py`: it folds in size corrections (`data/event_corrections.csv`) and shows each stocking as the state last listed it (`data/stockings_listed.csv`), so count edits and split rows match the state and never re-alert | Scraper only |
| `data/new_stockings.json` | Stockings first seen on the latest run (feeds alerts) | Scraper only |
| `data/raw/<run-date>.pdf`, `data/fetch_log.json`, `data/state.json`, `data/report_versions.csv` | The state's PDF per version (source of truth); what the latest run fetched | Scraper only |
| `data/history/` | State annual reports 2010–2025 (`raw/`) parsed into `stockings.csv` (`scraper/history_*.py`) | History workflow only |
| `data/reference/special_laws*.csv` | IFW's special fishing laws and code definitions, word for word (`scraper/special_laws.py`, weekly) | Workflow only |
| `data/waters.csv`, `data/waters_review.csv` | Lake matches; uncertain matches for review | Matcher only |
| `scraper/overrides/` | Daniel's approved decisions: lake matches, old report names, rules matches (`rule_matches.csv`) | Claude, after Daniel's OK |
| `data/alerts_sent.csv`, `data/county_digests.csv` | What the water alerts and Friday county emails handled | Alerts only |
| `states/` | One folder per state: settings, report reader (`states/README.md`). `scraper/states.py` picks the state; never hard-code Maine or build alert tags by hand | Claude |
| `site/copy.yml` | All site wording | Daniel / Claude |
| `worker/` | Manage my alerts API (Cloudflare Worker; setup in its README) | Claude |
| `content/` | Social posts; `results.csv` = sign-ups per post (read its rules in `content/README.md` first) | Agents / bot |
| `TODO.md` | Open items and later (free) features | Daniel / Claude |
| `ops/` | Agent checks, run logs, known issues | Agents |

## How to work with Daniel
- Act like a sharp, trusted colleague: give your own opinion, disagree when something's off, then help fix it. Label guesses and give confidence; change an answer only for a new fact or argument, not because of pushback.
- Before building an idea (his or yours): does it fix a real problem, is there a cheaper way, what does it cost over time? Trace knock-on effects beyond the obvious: page addresses, subscriber tags, emails, other pages or files that share the same data, names or copy keys.

## Hard rules
- Never hand-edit anything under `data/`. It's generated. Fix the code or add an overrides file.
- Never send emails, post publicly or change what's published without Daniel's explicit OK in chat.
- Regulations: quote IFW word for word (dated, with the official link and the "official rules count" note), never reword, summarise or re-split them so a rule loses its date or condition; `check_site.py` enforces it (Dec 8). Only show a water's rules when the match is confident (`scraper/rules_match.py`).
- No paywall or Pro tier (decided Dec 7): every feature is free.
- Recency is shown by shade only; colors are reserved for species. Sentence case; 5–8px corners.
- The repo is public. No secrets, API keys or subscriber emails in files or logs.

## Branches: work on `staging`, merge to `main` only on Daniel's yes
`main` is live: pushes there publish the site, and scrapes there send real alerts. Only the bot's data commits land on `main` without review. No pull requests (Daniel's preference).
1. Work on `staging`. Every push to `staging` rebuilds the private preview at https://stockingreports-preview.pages.dev (Cloudflare Pages; only Daniel's email can sign in). Give Daniel that link when asking to merge. Start each change with `git fetch origin && git checkout staging && git merge origin/main` so you test against current data. On a conflict in anything the bot commits (`data/`, `site/seo/`, `site/public/`), take main's copy.
2. Before asking to merge: `check_site.py`, `check_layout.py` and `compare_builds.py` pass, and you've explained every difference compare_builds lists. Then look at what you changed yourself: screenshot each changed part at desktop and phone width in every state a reader can reach (after ticking or adding things, several items, longest and shortest names) and fix anything misaligned, unevenly spaced or inconsistent before pushing; the scripts catch broken layouts, not ones that look off. Keep the `data-check` tags on numbers. `/qa-site` is paused (usage cost): when asking to merge, give Daniel a short summary of what changed on the site (which pages, what a reader would notice) and ask whether to run `/qa-site` (lite) first. Run it only on his yes, then fix its Blockers and Majors. Batch edits so there's at most one QA run per merge.
3. `scraper/` changes: also do a dry-run scrape on `staging` (Actions → "Check Maine stocking report" → Run workflow → `staging`; ask Daniel to start it if you can't). It sends nothing and pushes nothing, and the results come back as a download.
4. Ask Daniel in chat, naming what will go live. Never push to `main` without an explicit yes for that merge. Then merge `origin/main` into `staging` again, re-run the free checks if main moved, and `git push origin staging:main` (fast-forward; never force-push `main`). That ships everything on `staging`. For a one-off commit (an agent log, approved overrides), build it on `origin/main` and push only that, after Daniel's yes. `tag-live.yml` tags each non-bot push to `main` as `live-YYYY-MM-DD`; to roll back, revert the commits since the last good tag, never reset `main` to it (that wipes the bot's data).
5. Workflow guards: alerts, IndexNow, publishing, status emails and every step that pushes to `main` run only on `main`. Keep those guards in any workflow you add or edit. Don't change the default branch, because schedules only run on it.

## Agents
How the agent setup works: `ops/README.md`. Before reporting anything as a problem, check `ops/known_issues.md`.
- `report-checker` (`.claude/agents/report-checker.md`) verifies the latest scrape run and writes `ops/runs/report-checker/<date>.md`. Start it with `/check-report`.
- `data-steward` (`.claude/agents/data-steward.md`) proposes fixes for uncertain lake matches; Daniel approves; approved ones go in `scraper/overrides/water_matches.csv`. Start it with `/review-waters`.
- `site-qa` (`.claude/agents/site-qa.md`) reviews the built site from screenshots and page text. **Paused:** lite runs only on Daniel's yes (Branches, step 2); full audit only when he asks.

## Keeping this file useful
Every session and agent reads this file, so every extra line costs tokens and attention. Keep it under ~60 lines. Point to other files instead of copying details in. When you edit it, rewrite what's here so it stays short; don't just add to the end. The same goes for agent role files.
