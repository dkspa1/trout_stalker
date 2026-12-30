# How the agents work

**Code does anything with one right answer** (scraping, matching, alerts, the status email, forecasts). It's cheap and does the same thing every time. **Agents handle judgment**: why did a check fail, is this a real problem, what does Daniel need to hear? Agents only run when Daniel starts them or a failed check calls for one.

## The four layers
| Layer | Where | Purpose |
|---|---|---|
| Context | `CLAUDE.md` | Briefing every session reads first. Keep it short. |
| Roles | `.claude/agents/<name>.md` (+ a command in `.claude/commands/`) | One narrow job, allowed tools, what it may write, output template. |
| Verification | `ops/checks/` | Scripts that decide pass/fail. Agents run them and can't override them. |
| Tools | `ops/tools/` | Helper scripts that gather evidence for an agent in one call (cheaper and more reliable than searching by hand). |
| Memory and audit | `ops/runs/<agent>/`, `ops/known_issues.md` | One log per run. Known quirks, which only Daniel confirms. |

## How Daniel hears about things
1. After every scrape, `.github/workflows/verify.yml` runs the data checks, and after every publish it runs the site tie-outs (`check_site.py`) and the layout check (`check_layout.py`). Both are free, no AI. If one fails, that run fails and GitHub emails Daniel. The website keeps publishing either way.
2. When that happens, Daniel asks Claude in the project: "check why the report failed". That starts `report-checker`.
3. The Monday status email (`scraper/status_email.py`) runs the checks again and rolls up each agent's latest headline and any "Needs Daniel" items. There's no boss agent: Daniel is the CEO, and files and schedules do the coordinating.

## Team chart
| Area | Agent | Job | Builds when |
|---|---|---|---|
| Data | **report-checker** | Verify runs; explain why a check failed | Built |
| Data | **data-steward** | Propose fixes for uncertain lake matches (Daniel approves); later, flag stale reference data | Built |
| Site | **site-qa** | Lite (default, sonnet): reviews only what changed, from before\|after crops (`ops/tools/qa_diff.py`) and text diffs; full audit (opus) on request against the rubric (`ops/backlog/site-qa.md`); scripts decide pass/fail first (`check_site.py`, `check_layout.py`, `compare_builds.py`). Start with `/qa-site`. | Built, **paused**: offered with a change summary before each merge; lite runs only on Daniel's yes; full audit when he asks |
| Growth | content-drafter | Weekly post drafts from new stockings, using the playbook | Winter (social loop) |
| Growth | outreach | Target lists (bait shops, camps, guides, papers, clubs, FB groups), drafts, tracking; later sponsor pitches. Daniel sends. | Winter |
| Growth | growth-analyst | Sign-ups by source across all channels, search, email health, ad cost per sign-up; owns the playbook | With content-drafter |
| Subscribers | inbox-triager | Sort hello@ email, feedback and waitlist; draft replies, never send | Spring 2027 |
| Expansion | state-researcher | One per state, run in parallel: source brief for each new state | Fall 2027 |

Not agents: the scraper, alerts, status email and stocking forecasts (all code); costs and revenue (a spreadsheet); business setup (Daniel).

## Rules every agent follows
1. **Split a job only when it differs** in what it produces, when it runs, what it may touch, or whether it makes the work or judges it.
2. **Write the check script before the agent.** The script decides pass/fail; the agent explains.
3. **Each agent writes only to its own folder** (`ops/runs/<agent>/`, plus its workspace, e.g. `content/`). Everything else is read-only.
4. **Hand off through files, not chat.** One agent writes a file, the next one reads it.
5. **Verify against the source.** The state's PDF in `data/raw/` is the truth.
6. **Agents propose memory; Daniel confirms it** (`ops/known_issues.md`).
7. **Anything public or sent needs Daniel's OK.**
8. **Monthly, Daniel spends 15 minutes on the logs:** are agents finding real things, or noise?

## How agents get better
1. Every run's log ends with **Role file feedback**: what was unclear, missing or costly in its instructions.
2. **Daniel's decisions are the score.** His Approve or Skip goes next to each proposal (`daniel_decision`), and the agent reads them before its next run. Approval rate is the number to watch.
3. **Monthly:** read the month's logs, feedback, approval rates and token costs, and propose edits to role files and tools. The tests must still pass, and Daniel approves. Agents never rewrite their own instructions.
4. **Watch item (Dec 5 decision): no lessons file for now.** Lessons become tool fixes, check fixes, role-file edits or tests instead. In the monthly review, look for an agent rediscovering the same thing in two separate runs. If that happens, add a "Lessons" section of 5 lines at most to that agent's role file, with Daniel's OK.

## Site checks
- `check_site.py`: every number on the built site foots to the raw data (state, report table, each water, county, town and species page, rows, search descriptions, the state's report). Templates tag the numbers with `data-check="..."`; a redesign must keep those tags, or the check fails.
- `check_layout.py`: opens a sample of built pages (every page type, plus the longest water and town names) in a headless browser at desktop, laptop and phone widths, and fails if text runs past a box's edge or a page scrolls sideways. `--all` checks every page (~25 min). The text-based checks can't see this.
- `compare_builds.py`: before any site change goes live, builds main and the working copy from the same data and lists what moved: page addresses (and the alerts tied to them), totals, titles and search text, and any new check failures.

## Testing the checks
`python ops/checks/test_checks.py` plants one problem at a time (in a copy of `data/`, a small fixed sample, or a copy of the built site) and confirms the right check catches it. Run it whenever a check changes. A check that has never failed hasn't been tested. `python ops/checks/test_states.py` does the same for multi-state support: run it after touching tags, `states/`, `scraper/states.py` or the build scripts.

## Adding an agent
Check script → planted-problem tests → role file → command → one manual run, then read the log → add it to the team chart and `CLAUDE.md` → only then schedule it.
