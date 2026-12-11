# DS-4200-Project

## Guiding question

What decides how long an animal stays and whether it's adopted or euthanized: its traits (species, age, breed, sex) or its arrival circumstances (health at intake, intake type, where it was found)?

## Data

San José Animal Care Center intakes and outcomes, fiscal year 2025–26, from the [City of San José open data portal](https://data.sanjoseca.gov/dataset/animal-shelter-intake-and-outcomes). The raw export (`animalshelterdata_fy2526.csv`) has 10,739 rows, one per shelter stay. After cleaning, it has 9,945 rows and 30 columns.

## Project layout

```text
animalshelterdata_fy2526.csv   raw data (don't edit)
scripts/
  clean.py                     cleans the raw data and adds derived columns
  geocode.py                   turns stray found-locations into coordinates + ZIP codes
  map.py                       builds the ZIP code map
data/
  shelter_clean.csv            cleaned data: every chart should start from this
  crossing_coords.csv          coordinates and ZIP code per found-location
  zip_boundaries.geojson       simplified San José-area ZIP code shapes
charts/
  map.html, map.json           the map (preview in a browser / embed on the website)
  outcomes_by_life_stage.json  V3, saved by Final_Visualizations.ipynb
  length_of_stay.json          V4, saved by Final_Visualizations.ipynb
  defied_the_odds.json         V5, saved by Final_Visualizations.ipynb
  outcome_counts.png           V1 as a static image for the website
  age_by_sex.png               V2 as a static image for the website
  coat_color.json              V8, saved by Final_Visualizations.ipynb
  intake_pressure.json         V7, saved by Final_Visualizations.ipynb
  dogs_vs_cats.png             V6 as a static image for the website
  config.json                  font and title style shared by every chart on the website
index.html                     the project website (one scrolling page)
css/style.css                  website styles
js/charts.js                   draws the interactive charts from charts/*.json
*.ipynb                        exploratory charts (read data/shelter_clean.csv)
requirements.txt               Python packages the scripts and notebooks need
.venv/                         your local Python environment (not committed)
```

## How to run

All outputs are committed, so you only need to rerun a step if you change it or the step before it.

1. Create a virtual environment and install the packages (once):

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -U -r requirements.txt
   ```

1. Run the steps from the repo root, in order:

   ```bash
   python scripts/clean.py
   python scripts/geocode.py
   python scripts/map.py
   ```

1. If you change a chart in `Final_Visualizations.ipynb`, rerun the whole notebook, then
   re-export the static PNGs (V1, V2 and V6):

   ```bash
   jupyter nbconvert --to notebook --execute --inplace Final_Visualizations.ipynb
   uv run scripts/export_static.py
   ```

## Website

`index.html` is the project website. It loads the chart JSON files with `fetch`, which
browsers block for pages opened straight from disk, so preview it through a local server:

```bash
python3 -m http.server
```

Then open <http://localhost:8000>. If you change a chart in `Final_Visualizations.ipynb`,
rerun the notebook: V3, V4, V5, V7, and V8 save their JSON into `charts/` themselves.

## Charts

| Chart | Status | File |
| --- | --- | --- |
| V1 Outcome counts | Static image | `charts/outcome_counts.png` |
| V2 Age at intake by sex | Static image | `charts/age_by_sex.png` |
| V3 Outcomes by life stage | Interactive: hover, click a bar to filter | `charts/outcomes_by_life_stage.json` |
| V8 Adoption rate by coat color | Interactive: animal dropdown, tooltips | `charts/coat_color.json` |
| V6 Dogs vs. cats | Static image | `charts/dogs_vs_cats.png` |
| V4 Length of stay by factor | Interactive: dropdown, click a bar to highlight | `charts/length_of_stay.json` |
| Map + linked scatterplot: ZIP codes with more euthanasia also have more strays arriving in severe medical condition | Interactive: measure radio buttons, brush on scatterplot highlights map, linked hover + tooltips | `charts/map.json` |
| V5 Defied the odds | Interactive: click a region, brush, tooltips | `charts/defied_the_odds.json` |
| V7 Net intake vs. euthanasia rate (Future work) | Interactive: species and timing dropdowns, tooltips | `charts/intake_pressure.json` |
