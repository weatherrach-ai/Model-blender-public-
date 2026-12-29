# Hartford Weather Model Tools

Single-page forecasting tools for Hartford and Connecticut, served with GitHub Pages:

- `index.html`: home page linking the tools
- `snowfall-forecast.html`: snow odds, sticking, timing, and 16:9 / 4:5 / 9:16 graphics (Connecticut map, blend map, boom or bust, CT close-up)
- `nbm-snow.html`: NBM snow card: NOAA snowfall totals and the odds of 0.1", 1", 2", 3", 4" and 6"; reads only `nbm/ct.json`, no Open-Meteo
- `precip-forecast.html`: NBM rain card: NOAA total precipitation and the odds of 1/2", 1", 2" and 3", in the same graphics sizes; separate from the snow page
- `model-blender.html`: weighted blend of deterministic models
- `ensemble-blender.html`: ensemble odds and spreads
- `model-verification.html`: recent model scores at 11 Connecticut-area airports (scores built in; "Update scores" refreshes them)

The pages (except `nbm-snow.html` and `precip-forecast.html`) fetch live data from Open-Meteo's free API (no key needed, non-commercial use) and api.weather.gov.
They must be opened from a web address (GitHub Pages) or a desktop browser; in-app file previews block outside connections.

## NBM snow data

`nbm-snow.html` and the Snowfall Forecast's **NBM card** plot NOAA's National Blend of Models from `nbm/ct.json`.
A scheduled GitHub Action (`.github/workflows/nbm.yml`) checks hourly for a new 00/06/12/18Z run,
downloads only the snowfall records from NOAA's NBM files on AWS Open Data, and saves them for a box around Connecticut:

- NBM 6-hour snowfall, out to 8 days
- NBM 6-hour snowfall percentiles, which NOAA publishes for about the first 2 days

The card adds the periods up for the chosen days. The "Chance of 1"/2"/3"+" maps add each period's percentiles
(assuming a storm runs high or low across all its periods) and read off the chance of reaching that amount.
Past the 2-day range of the percentiles, the chance maps fall back to the Open-Meteo model and ensemble blend.

Run it by hand: Actions → NBM snow data → Run workflow, or locally `pip install eccodes numpy && python tools/nbm_ct.py`.

## NBM rain data

`precip-forecast.html` reads only `nbm/precip.json`, written by its own hourly job (`.github/workflows/precip.yml`, `tools/nbm_precip.py`).
It shares no data with the snow card and makes no Open-Meteo requests.

- Amounts: NBM total precipitation (rain plus the water in snow or ice), out to 8 days. Hour-by-hour amounts are added up for the first 48 hours (matches WeatherBELL's NBM total map), then NOAA's 6-hour amounts
- Odds: NOAA's own 24, 48 and 72 hour chances of more than 1/2", 1", 2" and 3" from the NBM "qmd" files, posted about 6 hours after the amounts
- The odds are used as published and never added across windows. The page picks the window closest to the days chosen and prints its exact hours
- If NOAA has no 1/2" odds for a 72-hour window, that one is read from NOAA's 72-hour percentiles
- Amount colors are the rain scale in the Style-guide repo's `maps/storm-set`
- When the highest total in Connecticut is under 3", the amount map uses the blue/green/gold low-wind gust colors instead (Style-guide `low_wind_colors.json`), one color per quarter inch up to 2"

## Connecticut Model Center

`model-center/` is the public version of Rachel's Model Center. It has no Google WeatherNext data, because Google's terms limit that to internal use. Do not add it here. It makes no Open-Meteo requests.

- Refresh: automatic at 7:07 AM, 2:07 PM, 5:07 PM and 8:07 PM Eastern (GitHub often starts scheduled jobs late). To refresh at any other time: Actions → Refresh Model Center → Run workflow. It takes 5 to 15 minutes. The page itself links to that button
- `.github/workflows/model-center.yml` runs `tools/model-center/collect.py` (town data) and `ctmap.py` (CT map grid), then saves `data.json` and `ctmap.json`
- Rachel always wants the newest of everything. Each model uses its newest finished run: 00Z or 12Z for the Euro and Canadian (the Euro's 06Z and 18Z stop at 6 days), and any of the four daily runs for the GFS and Euro AI. A run that is still loading is skipped for the one before it, so models can be on different runs, and the page says which
- When a run starts partway through today, today's earlier hours come from that model's last run before 1 AM EST, so every day is still a full day
- NWS and NBM are as of the time it runs. If fewer than 3 ensembles load, the old data stays up. Each refresh gets 25 minutes, then one more try. The Canadian models come from Environment Canada's backup server when the main one can't be reached, and are left out if both are down
- Font: Proxima Nova when the computer has it installed, otherwise Figtree (free, see `figtree-LICENSE.txt`). Never add the Proxima Nova files, this repo is public
