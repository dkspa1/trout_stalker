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
| `acres` | Optional. `hide` on a `match` = use the lake's pin and depth but not DEP's acreage, when it covers only part of the water (one pond drawn as two DEP features) |

Rows get here through `/review-waters`: the data-steward agent proposes, Daniel approves, then Claude adds the approved rows. `ops/checks/check_waters.py` checks the file after every scrape.

## river_splits.csv

River pages group the report's rows by river name + county. When two different streams share a name in one county, that merges them into one page and one total. Each row here is one report town of a river:

| Column | What |
|---|---|
| `water`, `county`, `town` | Exactly as in `data/waters.csv` |
| `decision` | `split` = a different stream: its own page, named and addressed by town; `same` = checked, it's the same river (silences the check) |
| `reason`, `approved_on` | Why, and the date Daniel approved it |

`check_waters.py` (`river_spread`) warns when a river page's towns are more than 25 km apart and no row here decides it.

## rule_matches.csv

Daniel's rulings on waters the rules matcher couldn't place (`ops/review/rules_review.csv`). Read by `scraper/rules_match.py`.

| Column | What |
|---|---|
| `path` | The water page, e.g. `/maine/saco-river-york-county/` |
| `listing` | The IFW special-laws listing as `WATER|Towns`, exactly as in `data/reference/special_laws.csv`; or `none` = a different water (the page shows the "couldn't match" note and Maine's link) |

First 68 rows approved Dec 8, 2026. If IFW renames a listing, the row is ignored with a warning and the page is matched normally. Waters with no row and more than one possible listing stay "special rules may apply here".
