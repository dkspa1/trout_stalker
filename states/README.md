# States

One folder per state; everything else (pages, map, alerts, estimates, checks) is shared. `scraper/states.py`
is the only place that decides which state a run is about and where its files are.
Checked by `python ops/checks/test_states.py`, which adds a pretend second state in a temp copy.

## What's in a state's folder
- `state.json`: name, agency, links, map file, Census county codes, where its data lives, and `live`.
  Nothing about a state shows on the site until `live` is `true`.
- `fetch.py` and `parse.py`: download its report and turn it into rows (county, water, town, species, date, qty, size_in).

Maine's data stays in `data/` and its approved fixes in `scraper/overrides/`, because the bot saves there twice a day.
New states use `data/<slug>/` and `states/<slug>/overrides/`.

## Alert tags
Maine's have no state in them (`water:<slug>`) and never change, so no subscriber ever has to be moved.
Other states' name the state: `water:vermont:<slug>`, `county:vermont:<county>[:lakes|:rivers]`.
The rule lives in `scraper/states.py`, `site/assets/picks.js` (`SRPicks.id`) and `worker/src/index.js`; change all three together.

## Adding a state
1. Write the folder, with `"live": false`. Run anything for it with `SR_STATE=<slug>`, e.g. `SR_STATE=vermont python scraper/run.py`.
2. Give it its own scrape workflow, so one state's outage never blocks another's alerts.
3. When its pages pass the checks and Daniel says yes: set `live` to `true`, publish, and only then add it to `STATES`
   in `worker/wrangler.toml` (the Worker reads each listed state's `waters.json` from the live site).

## Still Maine-only (do these with the second state, against its real data)
- `scraper/run.py` expects a PDF; Vermont's report is a web table.
- Lakes, towns, counties, boat launches and past years: `lakes_ref.py`, `counties_ref.py`, `boat_launches.py`, `history_*.py`.
- Fishing rules (`special_laws.py`, `rules_match.py`) and tips (`site/tips.*`) follow Maine law. They must be off for
  other states until someone does that state's laws properly.
- `size_in` is required everywhere. New Hampshire's report gives an age group, not a length.
- Wording that names Maine: home page, `copy.yml`, `legal.py`, `llms.txt`, the zoomable map's bounds and buttons (`map2.js`).
- County names shown without a state in the sign-up box, and the Friday email: one per state, not one combined.
- `ops/checks/` other than `test_states.py` look at Maine's pages only.
