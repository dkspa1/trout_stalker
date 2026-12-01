# trout_stalker

Email alerts when Maine stocks the waters you fish.

## How it works

A GitHub Action (`.github/workflows/scrape.yml`) runs twice a day:

1. Downloads Maine IFW's stocking report from every maine.gov hostname. They serve different versions, so it keeps the copy with the newest date in the footer and never goes backwards.
2. Parses every row: county, water, town, species, date, count and size.
3. Compares the rows with history and writes any new stockings to `data/new_stockings.json`, which will feed the alert emails.

The results are committed back into `data/`. If a run fails (Maine's site is unreachable, or the PDF layout changed), GitHub emails the repo owner.

## Data files

| File | What it is |
|---|---|
| `data/stockings_current.csv` | Every row in the current report |
| `data/stocking_events.csv` | Running history; rows are only ever added |
| `data/new_stockings.json` | Stockings first seen on the latest run |
| `data/fetch_log.json` | What each maine.gov address returned on the last run |
| `data/raw/` | Archive of each report version |
