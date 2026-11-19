"""Map: does where a stray was found change what happens to it? (runs offline)

Run from the repo root:  python scripts/map.py
Reads:   data/shelter_clean.csv, data/crossing_coords.csv, data/zip_boundaries.geojson
Writes:  charts/map.html  (open in a browser to preview)
         charts/map.json  (Vega-Lite spec, for embedding on the website)

Each ZIP code is colored by how far it sits from the citywide value, for one of
three measures picked from a dropdown. ZIPs with fewer than 50 strays are gray.
"""

import math
from pathlib import Path

import altair as alt
import geopandas as gpd
import pandas as pd
import shapely

from geocode import GOOD_MATCHES, eligible_strays

ROOT = Path(__file__).parent.parent
OUT_DIR = ROOT / "charts"

MIN_STRAYS = 50

EUTH = "Euthanasia rate"
STAY = "Median length of stay"
SEVERE = "Severe medical at intake"
MEASURES = [EUTH, STAY, SEVERE]

PCT_CUTS = [-9, -6, -3, 3, 6, 9]
DAY_CUTS = [-2.5, -1.5, -0.5, 0.5, 1.5, 2.5]
PCT_LABELS = [
    "9+ pts below city",
    "6 to 9 pts below",
    "3 to 6 pts below",
    "Within 3 pts of city",
    "3 to 6 pts above",
    "6 to 9 pts above",
    "9+ pts above city",
]
DAY_LABELS = [
    "3+ days shorter",
    "2 days shorter",
    "1 day shorter",
    "Same as city",
    "1 day longer",
    "2 days longer",
    "3+ days longer",
]

COLORS = ["#1b7837", "#7fbf7b", "#d9f0d3", "#dcdcdc", "#e7d4e8", "#af8dc3", "#762a83"]

PLACES = [
    ("Downtown", -121.8907, 37.3337),
    ("Alum Rock", -121.8270, 37.3680),
    ("Berryessa", -121.8630, 37.3900),
    ("Milpitas", -121.8996, 37.4323),
    ("North San José", -121.9480, 37.4150),
    ("Willow Glen", -121.8950, 37.3020),
    ("Evergreen", -121.7800, 37.3110),
    ("Almaden", -121.8640, 37.2200),
]
SHELTER = (-121.8500, 37.2945)


def load_data():
    """ZIP shapes with one row of stray stats each, plus the citywide values."""
    strays = eligible_strays(pd.read_csv(ROOT / "data" / "shelter_clean.csv"))
    coords = pd.read_csv(ROOT / "data" / "crossing_coords.csv", dtype={"zip": str})
    precise = coords[coords["match_type"].isin(GOOD_MATCHES) & coords["zip"].notna()]
    strays = strays.merge(precise[["query", "zip"]], on="query")
    strays["IsSevere"] = (strays["HealthGroup"] == "Severe medical").astype(int)
    print(f"Strays on the map: {len(strays)}")

    city = {
        "euth": strays["IsEuthanized"].mean(),
        "stay": strays["LengthOfStay"].median(),
        "severe": strays["IsSevere"].mean(),
    }

    by_zip = (
        strays.groupby("zip")
        .agg(
            strays=("AnimalID", "size"),
            euth=("IsEuthanized", "mean"),
            stay=("LengthOfStay", "median"),
            severe=("IsSevere", "mean"),
        )
        .reset_index()
    )

    # Which color step (0-6) each ZIP falls in, based on its distance from the city
    def step(diff, cuts):
        return pd.cut(diff, [-math.inf, *cuts, math.inf], labels=False, right=False)

    by_zip[EUTH] = step((by_zip["euth"] - city["euth"]) * 100, PCT_CUTS)
    by_zip[STAY] = step(by_zip["stay"] - city["stay"], DAY_CUTS)
    by_zip[SEVERE] = step((by_zip["severe"] - city["severe"]) * 100, PCT_CUTS)

    shapes = gpd.read_file(ROOT / "data" / "zip_boundaries.geojson")
    shapes = shapes.rename(columns={"ZIPCODE": "zip"})
    zips = pd.merge(shapes, by_zip, on="zip", how="left")
    zips["strays"] = zips["strays"].fillna(0).astype(int)
    zips["enough"] = zips["strays"] >= MIN_STRAYS

    xmin, ymin, xmax, ymax = zips[zips["enough"]].total_bounds
    zips = gpd.clip(zips, (xmin - 0.02, ymin - 0.02, xmax + 0.02, ymax + 0.02))
    zips = zips[zips.geom_type.isin(["Polygon", "MultiPolygon"])].copy()

    zips["geometry"] = shapely.orient_polygons(zips.geometry, exterior_cw=True)

    return zips, city


def make_chart(zips, city):
    """Gray base map + colored ZIPs + place names + shelter marker."""
    base = (
        alt.Chart(zips)
        .mark_geoshape(fill="white", stroke="#bbb", strokeWidth=0.5)
        .encode(
            tooltip=[
                alt.Tooltip("zip:N", title="ZIP code"),
                alt.Tooltip("strays:Q", title="Strays found here"),
            ]
        )
    )

    dropdown = alt.binding_select(options=MEASURES, name="Color ZIP codes by: ")
    measure = alt.param(name="measure", value=EUTH, bind=dropdown)
    hover = alt.selection_point(
        on="mouseover", clear="mouseout", fields=["zip"], empty=False
    )

    colored = (
        alt.Chart(zips[zips["enough"]])
        .mark_geoshape()
        .transform_fold(MEASURES, as_=["variable", "value"])
        .transform_filter(alt.datum.variable == measure)
        .encode(
            color=alt.Color(
                "value:O",
                # Listed 6 -> 0 so "above city" sits at the top of the legend
                scale=alt.Scale(domain=[6, 5, 4, 3, 2, 1, 0], range=COLORS[::-1]),
                legend=alt.Legend(
                    title="Compared with city",
                    # Show step names in days or % points, to match the dropdown
                    labelExpr=f"(measure == '{STAY}' ? {DAY_LABELS} : {PCT_LABELS})"
                    "[datum.value]",
                    labelLimit=200,
                ),
            ),
            stroke=alt.condition(hover, alt.value("#222"), alt.value("white")),
            strokeWidth=alt.condition(hover, alt.value(2.5), alt.value(0.8)),
            tooltip=[
                alt.Tooltip("zip:N", title="ZIP code"),
                alt.Tooltip("strays:Q", title="Strays found here"),
                alt.Tooltip("euth:Q", title="Euthanasia rate", format=".0%"),
                alt.Tooltip("stay:Q", title="Median stay (days)"),
                alt.Tooltip("severe:Q", title="Severe medical at intake", format=".0%"),
            ],
        )
        .add_params(measure, hover)
    )

    places = alt.Chart(pd.DataFrame(PLACES, columns=["name", "lon", "lat"])).encode(
        longitude="lon:Q", latitude="lat:Q", text="name:N"
    )
    place_halo = places.mark_text(
        fontSize=11, fontWeight="bold", stroke="white", strokeWidth=3
    )
    place_text = places.mark_text(fontSize=11, fontWeight="bold", color="#333")

    shelter = (
        alt.Chart(pd.DataFrame({"lon": [SHELTER[0]], "lat": [SHELTER[1]]}))
        .mark_point(shape="diamond", size=90, filled=True, color="black")
        .encode(
            longitude="lon:Q",
            latitude="lat:Q",
            tooltip=alt.value("San José Animal Care Center, 2750 Monterey Rd"),
        )
    )

    colored_zips = zips[zips["enough"]]
    r = colored_zips["euth"].corr(colored_zips["severe"])

    return (
        alt.layer(base, colored, place_halo, place_text, shelter)
        .project(type="mercator")
        .properties(
            width=620,
            height=380,
            title=alt.Title(
                "ZIP codes with more euthanasia also have more strays arriving in severe medical condition",
                subtitle=[
                    f"Across the {len(colored_zips)} colored ZIP codes, r = {r:.2f}.",
                    f"City values: {city['euth']:.0%} euthanized, "
                    f"{city['stay']:g}-day median stay, "
                    f"{city['severe']:.0%} arrive in severe medical condition.",
                    f"Blank = fewer than {MIN_STRAYS} strays (too few to compare). "
                    "◆ = the shelter. Strays only.",
                ],
                anchor="start",
            ),
        )
        .configure_view(stroke=None)
    )


def build_map():
    """Build the map. Returns (chart, per-ZIP table, citywide values).

    Notebooks can call this directly to show the map without saving files.
    """
    zips, city = load_data()
    return make_chart(zips, city), zips, city


def main():
    chart, _, _ = build_map()
    OUT_DIR.mkdir(exist_ok=True)
    chart.save(OUT_DIR / "map.html")
    chart.save(OUT_DIR / "map.json")
    print(f"Saved {OUT_DIR / 'map.html'} and map.json")


if __name__ == "__main__":
    main()
