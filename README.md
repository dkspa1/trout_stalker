# trout_stalker

The code behind [stockingreports.com](https://stockingreports.com): Maine fish stocking reports, a page for every stocked water, and free email alerts when the waters you fish are stocked.

## How it works

A GitHub Action (`.github/workflows/scrape.yml`) runs twice a day:

1. Downloads Maine IFW's stocking report from every maine.gov hostname. They serve different versions, so it keeps the copy with the newest date in the footer and never goes backwards.
2. Parses every row: county, water, town, species, date, count and size.
3. Compares the rows with history and writes any new stockings to `data/new_stockings.json`.
4. Emails the people who follow those waters (`scraper/alerts.py`, through Buttondown). On Fridays, `scraper/county_digest.py` sends the county emails, which also list waters usually stocked in the next 2 weeks.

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
| `window` | The seasons the totals cover (see below) |
| `stockings`, `fish`, `fish_10in_plus`, `fish_per_acre` | Totals over the last two seasons |
| `fish_last_season`, `fish_this_season` | The same total split by season |
| `species`, `last_stocked` | Species stocked in the window; last stocking ever |

### Seasons

Totals run over a rolling window of the **last two stocking seasons** (`scraper/seasons.py`):

- **Spring:** January 1 to June 30
- **Fall:** July 1 to December 31

In December 2026 the window is Spring 2026 + Fall 2026 (the calendar year, so totals tie to the state's report). On Jan 1, 2027 it becomes Fall 2026 + Spring 2027. Older seasons stay on each water's page but leave the totals. The window works across the state's January reset because `data/stocking_events.csv` keeps every stocking.

`data/waters_review.csv` lists low-confidence matches and unmatched ponds for a person to check.

## Stocking estimates

`data/history/` holds the state's annual stocking reports for 2010–2025 (`raw/`, downloaded by `scraper/history_fetch.py`) and every row parsed from them (`stockings.csv`, by `scraper/history_parse.py`). `scraper/estimates.py` uses them to show when each water is usually first stocked in spring and fall; its docstring explains the method and how it was tested. Old report names that are the same water as a page today are mapped in `scraper/overrides/history_renames.csv`.

## Search groundwork (`site/`)

`site/build_seo.py` runs after every scrape and builds the plan for every page on the site from the live data:

- **Pages:** the Maine report, about 820 waters, 16 counties, about 230 towns (towns with 2+ stocked waters) and 6 species. Each gets a permanent web address, a search title, a description and a heading, all in `site/seo/pages.json`.
- **Structured data (JSON-LD):** each water is marked up as a lake, pond or river with coordinates, acres and depth. The state page is marked up as a Dataset, and every page has breadcrumbs.
- **`site/public/sitemap.xml`:** every page, with last-updated dates.
- **`site/public/robots.txt`:** search engines and AI assistants (GPTBot, ClaudeBot, PerplexityBot and others) are all allowed in.
- **`site/public/llms.txt`:** a plain-language summary of the site for AI tools, with the latest stockings.
- **`site/public/data/maine-stocking.csv`:** the full stocking history as a download.

The domain and brand live in `site/config.json`. Change them there and everything rebuilds.

Web addresses look like `/maine/little-sebago-lake-windham/` and are built from official lake names, so they don't change once Google indexes them.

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

## The website

`site/build_site.py` turns the data into the full website (about 1,080 pages) in
`site/build/`. It runs in GitHub Actions ("Publish website") after every report
check, so the site updates itself twice a day. The build is not saved in the repo.

- **Wording:** every sentence written by hand lives in `site/copy.yml`. Edit it on
  github.com (pencil icon) and commit; the site rebuilds in a few minutes.
- **Look:** `site/assets/site.css` (colors, fonts, spacing). Pages: `site/templates/`.
- **Settings:** `site/config.json` (domain, Buttondown account, sign-up cap, links); each state's own are in `states/<state>/state.json`.
  The repo variable `SITE_LIVE` must stay `true`, or the domain shows the coming-soon page.
- **Manage my alerts:** a small Cloudflare Worker in `worker/` (see its README).
- **Zoomable map:** `site/assets/map2.js` (MapLibre) reads a Maine map file (OpenStreetMap, cut by `.github/workflows/map-tiles.yml`) from Cloudflare R2 at maps.stockingreports.com; county lines from the Census (`scraper/counties_ref.py`); aerial photos from USGS. Libraries are served from `site/assets/vendor/`.
- **Checks:** `ops/checks/` runs after every scrape and publish (see `ops/README.md`).
