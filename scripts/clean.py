# /// script
# requires-python = ">=3.10"
# dependencies = ["pandas"]
# ///
"""Clean the San José animal shelter data (FY 2025-26) and add derived columns.

Run from the repo root:  python scripts/clean.py
Reads:   animalshelterdata_fy2526.csv   (raw export, one row per shelter stay)
Writes:  data/shelter_clean.csv         (every chart should read this file)

Guiding question: what decides how long an animal stays and whether it's adopted
or euthanized: its traits (species, age, breed, sex) or its arrival circumstances
(health at intake, intake type, where it was found)?
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent.parent  # repo root; this file lives in scripts/
RAW_PATH = ROOT / "animalshelterdata_fy2526.csv"
OUT_PATH = ROOT / "data" / "shelter_clean.csv"

# Columns we don't need:
# - OutcomeSubtype is empty in every row; IntakeReason is ~95% empty.
# - AnimalName and LastUpdate are record-keeping, not about the animal.
# - Age is a whole number measured on inconsistent dates, so we rebuild it from DOB.
DROP_COLUMNS = ["OutcomeSubtype", "IntakeReason", "AnimalName", "LastUpdate", "Age"]

# Raw columns allowed to be blank. A blank in any other raw column drops the row.
# (Name, secondary color and location are often unrecorded; the last two columns
# are mostly empty and get dropped anyway.)
OPTIONAL_COLUMNS = [
    "AnimalName",
    "SecondaryColor",
    "Jurisdiction",
    "Crossing",
    "OutcomeSubtype",
    "IntakeReason",
]

# Raw outcome codes -> a handful of readable groups (one color each on every chart).
OUTCOME_GROUPS = {
    "ADOPTION": "Adoption",
    "RESCUE": "Transfer to partner",
    "TRANSFER": "Transfer to partner",
    "RTO": "Returned to owner",
    "RTF": "Returned to field",
    "EUTH": "Euthanasia",
    "REQ EUTH": "Euthanasia",
    "DIED": "Died",
    "MISSING": "Other",
    "FOUND ANIM": "Other",
}

# Raw intake-condition codes -> health groups.
# Our reading of the codes: R = rehabilitatable, M = manageable, U = unmanageable,
# SEV = severe, EMERG = emergency. Double-check against the city's data dictionary.
HEALTH_GROUPS = {
    "HEALTHY": "Healthy",
    "MED R": "Treatable medical",
    "MED M": "Treatable medical",
    "MED SEV": "Severe medical",
    "MED EMERG": "Severe medical",
    "BEH R": "Behavioral or feral",
    "BEH M": "Behavioral or feral",
    "BEH U": "Behavioral or feral",
    "FERAL": "Behavioral or feral",
    "NURSING": "Nursing or pregnant",
    "PREGNANT": "Nursing or pregnant",
}

# Age (years at intake) at which cats and dogs count as "Senior".
SENIOR_AGE = {"CAT": 10, "DOG": 8}

# How many named breeds to keep per species; the rest become "Other".
TOP_BREEDS = 8


def load_raw(path):
    """Read the raw CSV, turn date columns into real dates, drop duplicate stays."""
    df = pd.read_csv(path)
    # Blank strings count as missing
    df = df.replace(r"^\s*$", np.nan, regex=True)
    for col in ["DOB", "IntakeDate", "OutcomeDate", "LastUpdate"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    print(f"Raw data: {len(df)} rows")

    # Same animal, same intake and outcome dates = the same stay entered twice
    dupes = df.duplicated(subset=["AnimalID", "IntakeDate", "OutcomeDate"])
    print(f"  dropped {dupes.sum():>4} rows: duplicate stay")
    return df[~dupes].copy()


def drop_bad_rows(df):
    """Remove rows we can't use and print how many each rule removed.

    A row can break more than one rule, so the counts can add up to more than
    the total dropped.
    """
    required = [col for col in df.columns if col not in OPTIONAL_COLUMNS]
    steps = [
        # No outcome yet (still in the shelter, or never recorded)
        ("no outcome", df["OutcomeDate"].isna() | df["OutcomeType"].isna()),
        # Missing info we need, e.g. birth date, intake subtype, outcome condition
        ("blank in a required column", df[required].isna().any(axis=1)),
        # Outcome dated after the record was last edited = typo (e.g. year 2029)
        ("outcome date in the future", df["OutcomeDate"] > df["LastUpdate"]),
    ]
    for reason, bad in steps:
        print(f"  dropped {bad.sum():>4} rows: {reason}")

    any_bad = np.logical_or.reduce([bad for _, bad in steps])
    print(f"  dropped {any_bad.sum():>4} rows in total (some broke several rules)")
    return df[~any_bad].copy()


def add_repeat_intakes(df):
    """Number each animal's stays in date order (1 = first time we see it)."""
    df = df.sort_values(["AnimalID", "IntakeDate", "OutcomeDate"])
    df["IntakeNumber"] = df.groupby("AnimalID").cumcount() + 1
    df["IsRepeatIntake"] = (df["IntakeNumber"] > 1).astype(int)
    return df


def add_who_it_is(df):
    """Columns describing the animal itself: species, age, life stage, breed, sex."""
    # KITTEN/PUPPY are just young CAT/DOG, so merge them into one species column
    df["Species"] = df["AnimalType"].replace({"KITTEN": "CAT", "PUPPY": "DOG"})

    # A birth date after intake is impossible, so treat that birth date as unknown
    bad_dob = df["DOB"] > df["IntakeDate"]
    print(f"  blanked {bad_dob.sum():>4} birth dates that fall after intake")
    df.loc[bad_dob, "DOB"] = pd.NaT

    # Exact age in years on the day the animal arrived
    df["AgeAtIntake"] = ((df["IntakeDate"] - df["DOB"]).dt.days / 365.25).round(2)

    # Life stage depends on species: a 9-year-old cat is an adult, a 9-year-old dog
    # is a senior. "Other" animals (rabbits, chickens, turtles...) age too differently
    # to share one rule, so we don't stage them. np.select uses the first rule that
    # matches, so KITTEN/PUPPY rows are "Baby" even when their birth date is unknown.
    age = df["AgeAtIntake"]
    senior_cutoff = df["Species"].map(SENIOR_AGE)
    df["LifeStage"] = np.select(
        [
            df["AnimalType"].isin(["KITTEN", "PUPPY"]),
            age.isna(),
            df["Species"] == "OTHER",
            age < 0.5,
            age < 2,
            age >= senior_cutoff,
        ],
        ["Baby", "Unknown", "Not staged", "Baby", "Young", "Senior"],
        default="Adult",
    )

    # Keep the most common breeds per species; lump the long tail into "Other"
    top = (
        df.groupby("Species")["PrimaryBreed"]
        .value_counts()
        .groupby(level=0)
        .head(TOP_BREEDS)
        .index
    )
    is_top = pd.MultiIndex.from_frame(df[["Species", "PrimaryBreed"]]).isin(top)
    df["BreedGroup"] = np.where(is_top, df["PrimaryBreed"], "Other")

    # The raw Sex column mixes sex with spay/neuter status. Spay/neuter usually happens
    # right before adoption, so it reflects the outcome, not the animal. Keep sex only.
    df["SexBasic"] = df["Sex"].replace({"SPAYED": "FEMALE", "NEUTERED": "MALE"})
    return df


def add_how_it_arrived(df):
    """Columns describing the intake: grouped health condition and intake month."""
    df["HealthGroup"] = df["IntakeCondition"].map(HEALTH_GROUPS)
    df["IntakeMonth"] = df["IntakeDate"].dt.strftime("%Y-%m")
    return df


def add_outcome_columns(df):
    """Columns describing what happened: stay length, grouped outcome, yes/no flags."""
    df["LengthOfStay"] = (df["OutcomeDate"] - df["IntakeDate"]).dt.days
    df["StayGroup"] = pd.cut(
        df["LengthOfStay"],
        bins=[-1, 0, 7, 30, 90, np.inf],
        labels=["Same day", "1-7 days", "8-30 days", "31-90 days", "91+ days"],
    )
    df["OutcomeGroup"] = df["OutcomeType"].map(OUTCOME_GROUPS)
    df["IsAdopted"] = (df["OutcomeGroup"] == "Adoption").astype(int)
    df["IsEuthanized"] = (df["OutcomeGroup"] == "Euthanasia").astype(int)
    return df


def check(df):
    """Stop with an error if the cleaned data breaks any of our assumptions."""
    assert not df.duplicated(["AnimalID", "IntakeDate", "OutcomeDate"]).any()
    assert (df["LengthOfStay"] >= 0).all(), "outcome before intake"
    assert (df["AgeAtIntake"].dropna() >= 0).all(), "negative age"
    # Every raw code must have landed in a group (catches new codes in future data)
    for col in ["OutcomeGroup", "HealthGroup", "StayGroup"]:
        assert df[col].notna().all(), f"unmapped values in {col}"
    # Course requirements for tabular data
    assert len(df) > 2000, "need more than 2000 rows"
    assert df.shape[1] > 10, "need more than 10 features"


# Final column order: id, traits, arrival circumstances, what happened, where
COLUMNS = [
    "AnimalID",
    # traits
    "AnimalType",
    "Species",
    "PrimaryBreed",
    "BreedGroup",
    "PrimaryColor",
    "SecondaryColor",
    "Sex",
    "SexBasic",
    "DOB",
    "AgeAtIntake",
    "LifeStage",
    # arrival circumstances
    "IntakeDate",
    "IntakeMonth",
    "IntakeType",
    "IntakeSubtype",
    "IntakeCondition",
    "HealthGroup",
    "IntakeNumber",
    "IsRepeatIntake",
    # what happened
    "OutcomeDate",
    "OutcomeType",
    "OutcomeGroup",
    "OutcomeCondition",
    "LengthOfStay",
    "StayGroup",
    "IsAdopted",
    "IsEuthanized",
    # where it was found (for the map)
    "Crossing",
    "Jurisdiction",
]


def main():
    df = load_raw(RAW_PATH)
    df = add_repeat_intakes(df)  # before dropping rows, so dropped stays still count
    df = drop_bad_rows(df)
    df = add_who_it_is(df)
    df = add_how_it_arrived(df)
    df = add_outcome_columns(df)
    df = df.drop(columns=DROP_COLUMNS)[COLUMNS].reset_index(drop=True)
    check(df)

    OUT_PATH.parent.mkdir(exist_ok=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Clean data: {len(df)} rows x {df.shape[1]} columns -> {OUT_PATH}")


if __name__ == "__main__":
    main()
