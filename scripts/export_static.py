# /// script
# requires-python = ">=3.10"
# dependencies = ["vl-convert-python"]
# ///
"""Export the website's static charts as PNG images.

Run from the repo root:  python scripts/export_static.py
Reads:   Final_Visualizations.ipynb   (the charts as last run and saved)
         charts/config.json           (font and title style shared with the website)
Writes:  charts/outcome_counts.png, charts/age_by_sex.png, charts/dogs_vs_cats.png

The chart code lives in the notebook, so this script doesn't rebuild the charts. It
takes the chart spec Altair saved in each cell's output and renders it to a PNG.
Rerun the notebook first if you change a chart.
"""

import json
from pathlib import Path

import vl_convert as vlc

ROOT = Path(__file__).parent.parent  # repo root; this file lives in scripts/
NOTEBOOK = ROOT / "Final_Visualizations.ipynb"
CHARTS = ROOT / "charts"

# Each static chart: the comment its notebook cell starts with -> output file
STATIC = {
    "# Visualization 1:": "outcome_counts.png",
    "# Visualization 2:": "age_by_sex.png",
    "# Visualization 6:": "dogs_vs_cats.png",
}

# Same font and title style the website applies to its interactive charts
SHARED_CONFIG = json.loads((CHARTS / "config.json").read_text())

SCALE = 2  # twice the chart's pixel size, so the image stays sharp on any screen


def saved_spec(cell):
    """Pull the Vega-Lite spec out of the HTML that Altair saves as a cell's output."""
    html = "".join(cell["outputs"][0]["data"]["text/html"])
    # Altair's HTML ends by calling its render function with the spec: ...})({spec}, ...
    start = html.rindex("})(") + len("})(")
    spec, _ = json.JSONDecoder().raw_decode(html, start)
    return spec


def main():
    cells = json.loads(NOTEBOOK.read_text())["cells"]
    for header, filename in STATIC.items():
        matches = [c for c in cells if "".join(c["source"]).lstrip().startswith(header)]
        assert len(matches) == 1, f"expected one cell starting with {header!r}"
        spec = saved_spec(matches[0])
        # Vega's default background is transparent; a PNG needs a solid one
        spec.setdefault("background", "white")
        spec["config"] = {**spec.get("config", {}), **SHARED_CONFIG}
        png = vlc.vegalite_to_png(spec, scale=SCALE)
        (CHARTS / filename).write_bytes(png)
        print(f"wrote charts/{filename}")


if __name__ == "__main__":
    main()
