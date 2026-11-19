# DS-4200-Project

## Guiding question

What decides how long an animal stays and whether it's adopted or euthanized: who it is (species, age, breed, sex) or how it arrived (health condition, intake type)?

## Data

San José Animal Care Center intakes and outcomes, fiscal year 2025–26, from the [City of San José open data portal](https://data.sanjoseca.gov/dataset/animal-shelter-intake-and-outcomes). The raw export (`animalshelterdata_fy2526.csv`) has 10,739 rows, one per shelter stay. After cleaning, it has 10,687 rows and 30 columns.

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
*.ipynb                        exploratory charts (read data/shelter_clean.csv)
requirements.txt               Python packages the scripts and notebooks need
.venv/                         your local Python environment (not committed)
```

## How to run

All outputs are committed, so you only need to rerun a step if you change it or the step before it.

1. Create a virtual environment and install the packages (once):

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -U -r requirements.txt
   ```

   Activate it again (`source .venv/bin/activate`) in every new terminal. For the notebooks, pick
   `.venv` as the kernel. If you use uv: `uv venv && uv pip install -r requirements.txt`.
   If `requirements.txt` changes, rerun the `pip install` line.

2. Run the steps from the repo root, in order:

   ```bash
   python scripts/clean.py     # raw CSV -> data/shelter_clean.csv
   python scripts/geocode.py   # needs internet; only geocodes locations not already saved
   python scripts/map.py       # offline -> charts/map.html and charts/map.json
   ```

## Charts

| Chart | Status | File |
| --- | --- | --- |
| Map + linked scatterplot: ZIP codes with more euthanasia also have more strays arriving in severe medical condition | Done (interactive: metric dropdown, brush on scatterplot highlights map, linked hover + tooltips) | `charts/map.html` |
| Exploratory charts | Early drafts | notebooks |
