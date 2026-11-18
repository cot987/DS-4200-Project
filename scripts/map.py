# /// script
# requires-python = ">=3.10"
# dependencies = ["pandas", "geopandas", "altair>=5"]
# ///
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

ROOT = Path(__file__).parent.parent  # repo root; this file lives in scripts/
OUT_DIR = ROOT / "charts"

MIN_STRAYS = 50  # below this, chance alone moves a rate as much as real differences
PCT_BAND = 0.12  # color range for both % measures: city value ± 12 points
STAY_BAND = 3  # color range for median stay: city value ± 3 days
WIDTH = 620  # height follows from the map's shape
FEW_LABEL = f"Fewer than {MIN_STRAYS} strays (too few to compare)"
NONE_LABEL = "No strays found here"

# A few place names so readers can find their way around (longitude, latitude)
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
SHELTER = (-121.8500, 37.2945)  # 2750 Monterey Rd


def load_strays():
    """Every stray with a precise found location, tagged with its ZIP code."""
    strays = eligible_strays(pd.read_csv(ROOT / "data" / "shelter_clean.csv"))
    coords = pd.read_csv(ROOT / "data" / "crossing_coords.csv", dtype={"zip": str})
    precise = coords[coords["match_type"].isin(GOOD_MATCHES) & coords["zip"].notna()]
    located = strays.merge(precise[["query", "zip"]], on="query")
    print(
        f"Strays on the map: {len(located)}/{len(strays)} ({len(located) / len(strays):.1%})"
    )
    return located


def vs_city(diff, unit):
    """Describe a difference from the city value in words, e.g. '+5 pts vs. city'."""
    # Percentages to whole points; medians are whole or half days, so keep halves
    diff = round(diff, 1) if unit == "days" else round(diff)
    if diff == 0:
        return "about the same as city"
    word = unit[:-1] if abs(diff) == 1 else unit  # "1 pt", "2 pts"
    return f"{diff:+g} {word} vs. city"


def zip_summary(strays):
    """One row per ZIP: counts, the three measures, and color scores."""
    strays = strays.assign(
        IsSevere=(strays["HealthGroup"] == "Severe medical").astype(int)
    )
    city = {
        "euth": strays["IsEuthanized"].mean(),
        "stay": strays["LengthOfStay"].median(),
        "severe": strays["IsSevere"].mean(),
    }
    print(
        f"City values: euthanasia {city['euth']:.1%}, median stay {city['stay']:g} days, "
        f"severe medical {city['severe']:.1%}"
    )

    by_zip = (
        strays.groupby("zip")
        .agg(
            strays=("AnimalID", "size"),
            cats=("Species", lambda s: (s == "CAT").sum()),
            dogs=("Species", lambda s: (s == "DOG").sum()),
            euth=("IsEuthanized", "mean"),
            stay=("LengthOfStay", "median"),
            severe=("IsSevere", "mean"),
        )
        .reset_index()
    )

    # Color score: distance from the city value, scaled so the band edges are -1 and +1.
    # Positive = worse than city (more euthanasia, longer stay, sicker arrivals).
    by_zip["euth_score"] = (by_zip["euth"] - city["euth"]) / PCT_BAND
    by_zip["stay_score"] = (by_zip["stay"] - city["stay"]) / STAY_BAND
    by_zip["severe_score"] = (by_zip["severe"] - city["severe"]) / PCT_BAND

    # Ready-made tooltip text, e.g. "20% (+5 pts vs. city)"
    by_zip["euth_text"] = [
        f"{r:.0%} ({vs_city((r - city['euth']) * 100, 'pts')})" for r in by_zip["euth"]
    ]
    by_zip["stay_text"] = [
        f"{d:g} days ({vs_city(d - city['stay'], 'days')})" for d in by_zip["stay"]
    ]
    by_zip["severe_text"] = [
        f"{r:.0%} ({vs_city((r - city['severe']) * 100, 'pts')})"
        for r in by_zip["severe"]
    ]
    by_zip["species_text"] = [
        f"{c} cats · {d} dogs · {n - c - d} other"
        for n, c, d in zip(by_zip["strays"], by_zip["cats"], by_zip["dogs"])
    ]
    return by_zip, city


def mercator_y(lat):
    """Vertical position of a latitude on a Mercator map."""
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def map_height(bounds):
    """Chart height that keeps the map's true shape at WIDTH pixels wide."""
    xmin, ymin, xmax, ymax = bounds
    shape = (mercator_y(ymax) - mercator_y(ymin)) / math.radians(xmax - xmin)
    return round(WIDTH * shape)


def crop_to_view(zips, pad=0.02):
    """Cut every ZIP shape to a box around the colored ZIPs.

    Huge, nearly empty ZIPs (Morgan Hill, Mt. Hamilton) would otherwise shrink the
    city to a corner. Cutting them in Python (instead of clipping in the chart)
    also keeps hover working: clipped-in-chart shapes still "catch" the mouse
    outside their visible edges and show the wrong tooltip.
    """
    xmin, ymin, xmax, ymax = zips[zips["enough"]].total_bounds
    cropped = gpd.clip(zips, (xmin - pad, ymin - pad, xmax + pad, ymax + pad))
    cropped = cropped[cropped.geom_type.isin(["Polygon", "MultiPolygon"])].copy()
    # The map engine (d3) needs outlines drawn clockwise; counter-clockwise ones
    # are read as "the whole world except this ZIP" and flood the map
    cropped["geometry"] = shapely.orient_polygons(cropped.geometry, exterior_cw=True)
    return cropped


def build_chart(zips, city):
    """Layer the colored ZIPs, gray ZIPs, place labels and shelter marker."""
    colored = zips[zips["enough"]]
    gray = zips[~zips["enough"]]

    # Two corner points are enough for the map to fit itself to the shapes
    xmin, ymin, xmax, ymax = zips.total_bounds
    height = map_height((xmin, ymin, xmax, ymax))
    corners = {
        "type": "Feature",
        "properties": {},
        "geometry": {"type": "MultiPoint", "coordinates": [[xmin, ymin], [xmax, ymax]]},
    }
    projection = dict(type="mercator", fit=corners)

    # Dropdown that picks which measure colors the map
    metric = alt.param(
        name="metric",
        value="euth",
        bind=alt.binding_select(
            options=["euth", "stay", "severe"],
            labels=[
                "Euthanasia rate",
                "Median length of stay",
                "% arriving in severe medical condition",
            ],
            name="Color ZIP codes by: ",
        ),
    )
    # Outline the ZIP under the mouse
    hover = alt.selection_point(
        name="hover", on="pointerover", clear="pointerout", fields=["zip"], empty=False
    )

    # Legend labels show real values for whichever measure is selected
    label_expr = (
        "(metric == 'stay'"
        f" ? format({city['stay']} + datum.value * {STAY_BAND}, '.1~f') + ' days'"
        f" : format((metric == 'euth' ? {city['euth']} : {city['severe']})"
        f" + datum.value * {PCT_BAND}, datum.value == 0 ? '.1%' : '.0%'))"
        " + (datum.value == 0 ? ' (city)' : '')"
    )

    colored_layer = (
        alt.Chart(colored)
        .transform_calculate(
            score="metric == 'euth' ? datum.euth_score"
            " : metric == 'stay' ? datum.stay_score : datum.severe_score"
        )
        .mark_geoshape()
        .encode(
            color=alt.Color(
                "score:Q",
                scale=alt.Scale(
                    scheme="purplegreen", reverse=True, domain=[-1, 1], clamp=True
                ),
                legend=alt.Legend(
                    title=["Compared with", "all strays"],
                    values=[-1, -0.5, 0, 0.5, 1],
                    labelExpr=label_expr,
                    gradientLength=160,
                    orient="right",
                ),
            ),
            stroke=alt.condition(hover, alt.value("#222"), alt.value("white")),
            strokeWidth=alt.condition(hover, alt.value(2.5), alt.value(0.8)),
            tooltip=[
                alt.Tooltip("zip:N", title="ZIP code"),
                alt.Tooltip("strays:Q", title="Strays found here"),
                alt.Tooltip("species_text:N", title="Species"),
                alt.Tooltip("euth_text:N", title="Euthanasia rate"),
                alt.Tooltip("stay_text:N", title="Median stay"),
                alt.Tooltip("severe_text:N", title="Severe medical at intake"),
            ],
        )
        .add_params(metric, hover)
    )

    gray_layer = (
        alt.Chart(gray)
        .mark_geoshape(stroke="white", strokeWidth=0.5)
        .encode(
            color=alt.Color(
                "gray_label:N",
                scale=alt.Scale(
                    domain=[FEW_LABEL, NONE_LABEL], range=["#dcdcdc", "#f3f3f3"]
                ),
                legend=alt.Legend(title=None, orient="right", labelLimit=300),
            ),
            tooltip=[
                alt.Tooltip("zip:N", title="ZIP code"),
                alt.Tooltip("strays:Q", title="Strays found here"),
                alt.Tooltip("gray_label:N", title="Note"),
            ],
        )
    )

    places = pd.DataFrame(PLACES, columns=["name", "lon", "lat"])
    place_base = alt.Chart(places).encode(
        longitude="lon:Q", latitude="lat:Q", text="name:N"
    )
    # White outline under the dark text keeps labels readable on any color
    place_halo = place_base.mark_text(
        fontSize=11, fontWeight="bold", stroke="white", strokeWidth=3, opacity=0.9
    )
    place_text = place_base.mark_text(fontSize=11, fontWeight="bold", color="#333")

    shelter = pd.DataFrame(
        {"lon": [SHELTER[0]], "lat": [SHELTER[1]], "name": ["Shelter"]}
    )
    shelter_base = alt.Chart(shelter).encode(longitude="lon:Q", latitude="lat:Q")
    shelter_dot = shelter_base.mark_point(
        shape="diamond", size=90, filled=True, color="#111", stroke="white"
    ).encode(tooltip=alt.value("San José Animal Care Center, 2750 Monterey Rd"))
    shelter_text = shelter_base.mark_text(
        dx=8, align="left", fontSize=10, fontStyle="italic", color="#111"
    ).encode(text="name:N")

    return (
        alt.layer(
            colored_layer,  # first, so its legend sits above the gray one
            gray_layer,
            place_halo,
            place_text,
            shelter_dot,
            shelter_text,
        )
        .resolve_scale(color="independent")
        .project(**projection)
        .properties(
            width=WIDTH,
            height=height,
            title=alt.Title(
                "Does where a stray is found change what happens to it?",
                subtitle=[
                    "Each ZIP code compared with all geocoded strays. "
                    "Green = lower than the city value, purple = higher.",
                    f"Strays only; {MIN_STRAYS}+ strays needed to color a ZIP. "
                    "Animals left at the shelter excluded.",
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
    strays = load_strays()
    by_zip, city = zip_summary(strays)

    shapes = gpd.read_file(ROOT / "data" / "zip_boundaries.geojson")
    # Keep every ZIP, even ones no strays came from, so the map has no holes
    zips = shapes.rename(columns={"ZIPCODE": "zip"}).merge(by_zip, on="zip", how="left")
    zips["strays"] = zips["strays"].fillna(0).astype(int)
    zips["enough"] = zips["strays"] >= MIN_STRAYS
    zips["gray_label"] = [FEW_LABEL if n > 0 else NONE_LABEL for n in zips["strays"]]
    zips = crop_to_view(zips)
    print(
        f"ZIPs in view: {len(zips)} ({zips['enough'].sum()} colored, "
        f"{((zips['strays'] > 0) & ~zips['enough']).sum()} too few, "
        f"{(zips['strays'] == 0).sum()} with no strays)"
    )

    return build_chart(zips, city), zips, city


def main():
    chart, _, _ = build_map()
    OUT_DIR.mkdir(exist_ok=True)
    chart.save(OUT_DIR / "map.html")
    chart.save(OUT_DIR / "map.json")
    print(f"Saved {OUT_DIR / 'map.html'} and map.json")


if __name__ == "__main__":
    main()
