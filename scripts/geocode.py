# /// script
# requires-python = ">=3.10"
# dependencies = ["pandas", "geopandas", "requests"]
# ///
"""Turn stray animals' found locations into map coordinates (needs internet, run once).

Run:     uv run scripts/geocode.py   (from the repo root)
Reads:   data/shelter_clean.csv          (from clean.py)
Writes:  data/crossing_coords.csv        (one row per cleaned street intersection,
                                          with its coordinates and ZIP code)
         data/zip_boundaries.geojson     (simplified ZIP code shapes, for drawing)

Both outputs are committed, so teammates never need to run this. Rerunning is
safe: intersections already in crossing_coords.csv are never geocoded again.
"""

import json
import re
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent.parent  # repo root; this file lives in scripts/
CLEAN_PATH = ROOT / "data" / "shelter_clean.csv"
COORDS_PATH = ROOT / "data" / "crossing_coords.csv"
ZIPS_PATH = ROOT / "data" / "zip_boundaries.geojson"

# Santa Clara County's free address locator; it understands "A & B" intersections
LOCATOR_URL = (
    "https://geo.sanjoseca.gov/server/rest/services/Locators/"
    "DPW_CountyLocator/GeocodeServer/geocodeAddresses"
)
# City of San José ZIP code boundaries (official open data)
ZIP_URL = (
    "https://gisdata-csj.opendata.arcgis.com/api/download/v1/items/"
    "a8ba452a1cb546d69a1c31f9e2d439f2/geojson?layers=181"
)
HEADERS = {"User-Agent": "ds4200-class-project/0.1"}
COORD_COLUMNS = ["query", "lon", "lat", "score", "match_type", "matched_address", "zip"]

# Match types precise enough to trust: an intersection, a block, or an address.
# Street-name-only matches are dropped: they land mid-street, often in the wrong ZIP.
GOOD_MATCHES = {
    "StreetInt",
    "StreetMidBlock",
    "StreetAddress",
    "StreetAddressExt",
    "PointAddress",
}

# Separators people typed between the two street names: "/", " X ", "&", " AND "
SEPARATORS = re.compile(r"\s*/+\s*|\s+X\s+|\s*&\s*|\s+AND\s+")


def clean_crossing(text):
    """Tidy one typed intersection so the same place is always written the same way."""
    t = text.upper().replace("MONTEREYX", "MONTEREY X")  # missing space before "X"
    t = re.sub(r"[`.,?:]", " ", t)  # stray punctuation
    t = re.sub(r"\s+", " ", t).strip()
    t = SEPARATORS.sub(" & ", t)
    return re.sub(r"\s+", " ", t).strip(" &")  # e.g. "ROSE CREEK DR /" -> no dangling &


def eligible_strays(df):
    """Strays with a found location, minus animals that were left at the shelter.

    Adds a `query` column: the text sent to the geocoder. map.py reuses this.
    """
    # Only strays have a Crossing; for other intake types it is always blank
    strays = df[(df["IntakeType"] == "STRAY") & df["Crossing"].notna()].copy()
    place = strays["Crossing"].str.upper().str.strip()

    # These animals were not *found* there; the shelter is at 2750 Monterey Rd,
    # next to Monterey & Umbarger. Keeping them would fake a hotspot at the shelter.
    at_shelter = (
        place.isin(["BORN IN SHELTER", "BACK OF SHELTER", "DUMPED AT SHELTER"])
        | (place.str.contains("UMBARGER") & place.str.contains(r"MONTE?R+E?Y"))
        | place.str.contains(r"^27\d\d\s+(?:BLOCK|BLK)\s+(?:OF\s+)?MONTE?R+E?Y")
    )
    strays = strays[~at_shelter].copy()

    city = strays["Jurisdiction"].fillna("SAN JOSE")
    strays["query"] = strays["Crossing"].map(clean_crossing) + ", " + city + ", CA"
    return strays


def geocode_batch(queries):
    """Send up to 1000 addresses to the County locator in one request."""
    import requests

    records = [
        {"attributes": {"OBJECTID": i, "SingleLine": q}} for i, q in enumerate(queries)
    ]
    response = requests.post(
        LOCATOR_URL,
        data={
            "addresses": json.dumps({"records": records}),
            "outSR": 4326,  # return plain longitude/latitude
            "f": "json",
        },
        headers=HEADERS,
        timeout=600,
    )
    response.raise_for_status()
    result = response.json()
    if "error" in result:
        raise RuntimeError(result["error"])

    rows = []
    for match in result["locations"]:
        attrs = match["attributes"]
        point = match.get("location") or {}
        has_point = point.get("x") not in (None, "NaN")
        rows.append(
            {
                # ResultID tells us which of our queries this answer belongs to
                "query": queries[attrs["ResultID"]],
                "lon": point["x"] if has_point else None,
                "lat": point["y"] if has_point else None,
                "score": attrs.get("Score"),
                "match_type": attrs.get("Addr_type") or "Unmatched",
                "matched_address": attrs.get("Match_addr"),
            }
        )
    return pd.DataFrame(rows)


def update_coords(queries):
    """Geocode any queries not already saved, 1000 at a time, saving as we go."""
    if COORDS_PATH.exists():
        coords = pd.read_csv(COORDS_PATH, dtype={"zip": str})
    else:
        coords = pd.DataFrame(columns=COORD_COLUMNS)

    todo = sorted(set(queries) - set(coords["query"]))
    print(f"  {len(set(queries))} unique locations, {len(todo)} not yet geocoded")
    for start in range(0, len(todo), 1000):
        chunk = todo[start : start + 1000]
        coords = pd.concat([coords, geocode_batch(chunk)], ignore_index=True)
        coords.to_csv(COORDS_PATH, index=False)  # save progress after every batch
        print(f"  geocoded {start + len(chunk)}/{len(todo)}")
        time.sleep(5)  # go easy on the city's server
    return coords


def add_zips(coords):
    """Record the ZIP code of every precise match, and save simplified ZIP shapes.

    ZIP borders often run along streets, so many intersections sit right on a
    border. Simplified shapes overlap slightly there, so ZIPs are assigned here
    using the full-detail shapes, before simplifying.
    """
    if "zip" not in coords:
        coords["zip"] = None
    good = coords["match_type"].isin(GOOD_MATCHES) & coords["lat"].notna()
    needs_zip = good & coords["zip"].isna()
    if not needs_zip.any() and ZIPS_PATH.exists():
        print("  every location already has a ZIP; shapes already saved")
        return coords

    import geopandas as gpd

    zips = gpd.read_file(ZIP_URL)[["ZIPCODE", "SANJOSELIMITS", "geometry"]]

    if needs_zip.any():
        todo = coords[needs_zip]
        points = gpd.GeoDataFrame(
            todo,
            geometry=gpd.points_from_xy(todo["lon"], todo["lat"]),
            crs="EPSG:4326",
        )
        # For each point, find the ZIP shape it falls inside
        joined = gpd.sjoin(points, zips, how="left", predicate="within")
        joined = joined[~joined.index.duplicated()]  # exactly on a border: keep one
        coords.loc[joined.index, "zip"] = joined["ZIPCODE"].fillna("NONE")
        coords.to_csv(COORDS_PATH, index=False)
        print(f"  assigned ZIPs to {len(joined)} locations")

    if not ZIPS_PATH.exists():
        # Drop detail finer than ~30 m: invisible at city scale, shrinks the file ~20x
        zips["geometry"] = zips.simplify(0.0003, preserve_topology=True)
        zips.to_file(ZIPS_PATH, driver="GeoJSON", COORDINATE_PRECISION=5)
        print(f"  saved {len(zips)} simplified ZIP shapes -> {ZIPS_PATH.name}")
    return coords


def main():
    df = pd.read_csv(CLEAN_PATH)
    strays = eligible_strays(df)
    print(f"Strays with a usable found location: {len(strays)}")

    coords = update_coords(strays["query"])
    good = coords[coords["match_type"].isin(GOOD_MATCHES) & coords["lat"].notna()]
    matched = strays["query"].isin(good["query"])
    print(
        f"  precise match for {matched.sum()}/{len(strays)} strays ({matched.mean():.1%})"
    )

    print("ZIP codes:")
    add_zips(coords)


if __name__ == "__main__":
    main()
