# Overrides

`water_matches.csv` holds lake-matching decisions Daniel approved. They win over the automatic matching in `scraper/match_waters.py`, so they stick through every weekly refresh.

| Column | What |
|---|---|
| `water`, `town` | Exactly as in the state's report (and `data/waters.csv`) |
| `decision` | `match` = this water is DEP lake `midas`; `none` = no DEP record (club, school, park ponds) |
| `midas` | DEP lake id (blank for `none`) |
| `certainty` | `confirmed`, or `likely` = best guess: the lake page shows a note saying the match isn't confirmed, with a link to report it (blank for `none`) |
| `reason` | Why: the evidence behind the decision |
| `approved_on` | Date Daniel approved it |

Rows get here through `/review-waters`: the data-steward agent proposes, Daniel approves, then Claude adds the approved rows. `ops/checks/check_waters.py` checks the file after every scrape.
