# trout_stalker

Email alerts when Maine stocks the waters you fish.

## How it works

A GitHub Action (`.github/workflows/scrape.yml`) runs twice a day:

1. Downloads Maine IFW's stocking report from every maine.gov hostname. They serve different versions, so it keeps the copy with the newest date in the footer and never goes backwards.
2. Parses every row: county, water, town, species, date, count and size.
3. Compares the rows with history and writes any new stockings to `data/new_stockings.json`, which will feed the alert emails.

The results are committed back into `data/`. If a run fails (Maine's site is unreachable, or the PDF layout changed), GitHub emails the repo owner.

## Lake data

`scraper/lakes_ref.py` runs weekly. It downloads Maine DEP's lake data (keyed by MIDAS, the state's lake ID number), Census town locations, and the state's town and township boundaries into `data/reference/`. `scraper/match_waters.py` then matches each stocked water to its lake by name and by which town's boundary the lake falls in. Matching also runs after every daily scrape, so newly stocked waters get matched.

`data/waters.csv` has one row per stocked water and town:

| Column | What it is |
|---|---|
| `water_kind` | lake/pond, river/stream, or several waters listed together |
| `midas` | Maine's lake ID, used to link any other lake data |
| `dep_name` | The official lake name |
| `acres` | Surface area |
| `max_depth_ft` | Deepest DEP depth sounding (blank if the lake has none; can understate) |
| `elevation_ft`, `lat`, `lon` | Location |
| `match`, `confidence` | How the match was made: high, medium or low |
| `fish_ytd`, `fish_10in_plus_ytd`, `fish_per_acre_ytd` | Stocking totals this year |
| `species`, `first_stocked`, `last_stocked` | Stocking summary |

`data/waters_review.csv` lists low-confidence matches and unmatched ponds for a person to check.

## Data files

| File | What it is |
|---|---|
| `data/stockings_current.csv` | Every row in the current report |
| `data/stocking_events.csv` | Running history; rows are only ever added |
| `data/new_stockings.json` | Stockings first seen on the latest run |
| `data/fetch_log.json` | What each maine.gov address returned on the last run |
| `data/raw/` | Archive of each report version |
| `data/waters.csv` | Lake attributes and stocking totals for each stocked water |
| `data/waters_review.csv` | Matches that need a person to check them |
| `data/reference/` | Lake and town reference data (refreshed weekly) |
