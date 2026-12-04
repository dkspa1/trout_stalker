# How the agents work

The scraper, matcher, site build and alerts are plain code on a schedule. That's on purpose: anything with one right answer should be code, because code does the same thing every time and costs nothing to run.

Agents sit **on top** of that code and handle the parts that need judgment: is this run actually right, is this odd number a real problem or a known quirk, and what does Daniel need to hear about?

## The four layers

| Layer | File(s) | What it's for |
|---|---|---|
| **Context** | `CLAUDE.md` | The briefing every session and agent reads first: what the project is, where things live, hard rules. |
| **Roles** | `.claude/agents/*.md` | One file per agent: a narrow job, the tools it may use, what it must never touch, and the exact format of what it hands back. |
| **Verification** | `ops/checks/*.py` | Scripts that give a hard pass or fail. Agents must run them and can't override them. An agent can explain a failure but can't declare success. |
| **Memory and audit** | `ops/runs/`, `ops/known_issues.md` | Every run leaves a log. Known quirks are written down so the next run doesn't raise the same false alarm. |

Entry points (`.claude/commands/*.md`) are the buttons: `/check-report` starts the report checker, then commits its log.

## Agents

### report-checker
- **Job:** verify the latest scrape run.
- **Runs:** `ops/checks/check_run.py` (14 checks: freshness, parser completeness, row validity, history never loses rows, alert sends, and more) and `ops/checks/spot_check.py` (re-reads the state's PDF a different way and confirms our rows match it).
- **May write:** `ops/runs/`, plus proposals in `ops/known_issues.md`.
- **Output:** `ops/runs/<date>-<time>.md`, plus a 3–5 line summary.

## Rules every agent follows
1. **Narrow job, narrow permissions.** Each agent's file lists what it may write. Everything else is read-only.
2. **Scripts decide, agents explain.** Pass and fail come from `ops/checks/`. If a check seems wrong, the agent proposes a fix and doesn't work around it.
3. **Verify against the source.** The state's PDF in `data/raw/` is the truth. Our CSVs are derived from it.
4. **Humans approve memory.** Agents propose new known issues, and Daniel confirms them. This stops an agent from teaching itself to ignore real problems.
5. **Anything public needs Daniel's OK** (emails, posts, published site changes).

## Testing the checks
A check that has never failed hasn't been tested. When you add or change a check, break a copy of the data on purpose and confirm the check catches it:
```
python ops/checks/check_run.py --data /tmp/broken-copy --now 2026-12-06T12:00:00Z
```

## Adding an agent
1. Write the check script first (what does "correct" mean?).
2. Write `.claude/agents/<name>.md`: job, procedure, what it may write, output template.
3. Add a command in `.claude/commands/` if you'll start it by hand.
4. Run it once by hand and read the log before scheduling it.
5. Add it to the list above and to `CLAUDE.md`.
