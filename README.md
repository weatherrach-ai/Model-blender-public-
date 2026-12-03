# Hartford Weather Model Tools

Four single-page forecasting tools for Hartford and Connecticut, served with GitHub Pages:

- `index.html`: home page linking the tools
- `snowfall-forecast.html`: snow odds, sticking, timing, and 16:9 / 4:5 / 9:16 graphics (Connecticut map, blend map, boom or bust, CT close-up)
- `model-blender.html`: weighted blend of deterministic models
- `ensemble-blender.html`: ensemble odds and spreads
- `model-verification.html`: recent model scores at 11 Connecticut-area airports (scores built in; "Update scores" refreshes them)

The pages fetch live data from Open-Meteo's free API (no key needed, non-commercial use) and api.weather.gov.
They must be opened from a web address (GitHub Pages) or a desktop browser; in-app file previews block outside connections.

## NBM snow data

The Snowfall Forecast's **NBM card** plots NOAA's National Blend of Models from `nbm/ct.json`.
A scheduled GitHub Action (`.github/workflows/nbm.yml`) checks hourly for a new 00/06/12/18Z run,
downloads only the snowfall records from NOAA's NBM files on AWS Open Data, and saves them for a box around Connecticut:

- NBM 6-hour snowfall, out to 8 days
- NBM 6-hour snowfall percentiles, which NOAA publishes for about the first 2 days

The card adds the periods up for the chosen days. The "Chance of 1"/2"/3"+" maps add each period's percentiles
(assuming a storm runs high or low across all its periods) and read off the chance of reaching that amount.
Past the 2-day range of the percentiles, the chance maps fall back to the Open-Meteo model and ensemble blend.

Run it by hand: Actions → NBM snow data → Run workflow, or locally `pip install eccodes numpy && python tools/nbm_ct.py`.
