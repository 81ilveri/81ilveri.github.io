"""Clean the TÜİK labour force participation file into tidy (long) CSVs.

Input (TÜİK MEDAS, Hanehalkı İşgücü Araştırması, never modified):
    data/raw/tuik_labour_participation_by_sex_nuts2_2014_2025.csv
        İşgücüne Katılma Oranı (%), men and women, ages 15+ and 15-64, 2014-2025,
        for the 26 NUTS-2 regions and Türkiye. Only the 15+ rows are used.

Outputs (data/clean/):
    labour_participation.csv   region_code, region, year, sex, rate   (26 regions + Türkiye)
    labour_regions.csv         plate_code, province, region_code, region   (81 provinces)

This is regional data: TÜİK gives the split by women and men for 26 regions, not by province
(only the total rate is published by province).
Each region's column header lists its provinces ("Antalya, Isparta, Burdur-TR61"); the
script maps every province to its region from these names and stops with an error if a
name is unknown, or if a province is missing or appears in two regions.

Layout of the raw file (pipe-separated, UTF-8 with BOM):
    - a title row ("Sütunlar"), then one header row with the units "Adana, Mersin-TR62"
      ... "Türkiye-TR" (regions are in columns, in alphabetical order)
    - a few empty rows
    - data rows: column 0 = measure, column 1 = group label ("1. (15+) ve Kadın"),
      column 2 = year. Measure and label are written only on the first row of their
      group, so we carry them forward.

Run from the project root:
    python src/clean_labour.py
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pandas as pd

if __package__ in (None, ""):  # run as a script: make the project root importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.clean_gdp import (  # noqa: E402  (shared helpers from the GDP cleaning step)
    N_PROVINCES,
    NATIONAL_CODE,
    YEAR_PATTERN,
    ValidationError,
    clean_text,
)

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "tuik_labour_participation_by_sex_nuts2_2014_2025.csv"
GDP_FILE = ROOT / "data" / "clean" / "gdp_per_capita.csv"   # province names and plate codes
OUT_DIR = ROOT / "data" / "clean"
OUT_RATE = OUT_DIR / "labour_participation.csv"
OUT_REGIONS = OUT_DIR / "labour_regions.csv"

MEASURE = "İşgücüne Katılma Oranı (%)"
AGE = "15+"                                   # the age group we use; 15-64 is skipped
SEXES = {"Kadın": "female", "Erkek": "male"}
N_REGIONS = 26
# "Antalya, Isparta, Burdur-TR61" -> names="Antalya, Isparta, Burdur", code="TR61"
REGION_PATTERN = re.compile(r"^(?P<names>.+)-(?P<code>TR[0-9A-C]{2}|TR)$")
# "1. (15+) ve Kadın" -> age="15+", sex="Kadın"
LABEL_PATTERN = re.compile(r"^\d+\.\s*\((?P<age>[^)]+)\)\s+ve\s+(?P<sex>\S+)$")
RATE_RANGE = (0.0, 100.0)


# --- Step 1: read the pivot export -------------------------------------------------------

def read_raw() -> tuple[dict[int, re.Match], pd.DataFrame]:
    """Return the region columns and long rows: region_code, age, sex, year, rate."""
    with RAW.open(encoding="utf-8-sig", newline="") as f:
        rows = [[clean_text(c) for c in r] for r in csv.reader(f, delimiter="|")]

    header = next((r for r in rows if sum(bool(REGION_PATTERN.match(c)) for c in r) > N_REGIONS / 2), None)
    if header is None:
        raise ValidationError(f"{RAW.name}: no header row with units like 'Adana, Mersin-TR62'.")
    units = {c: REGION_PATTERN.match(t) for c, t in enumerate(header) if REGION_PATTERN.match(t)}

    records, measure, label = [], "", ""
    for r in rows[rows.index(header) + 1:]:   # rows above the header are titles ("Sütunlar")
        if len(r) < 3:
            continue
        measure = r[0] or measure
        label = r[1] or label
        if not YEAR_PATTERN.match(r[2]):
            if any(r[c] for c in units if c < len(r)):
                raise ValidationError(f"{RAW.name}: a row with values but no year: {r[:3]}")
            continue  # empty row
        if measure != MEASURE:
            raise ValidationError(f"{RAW.name}: unexpected measure {measure!r}.")
        m = LABEL_PATTERN.match(label)
        if not m or m["sex"] not in SEXES:
            raise ValidationError(f"{RAW.name}: label not like '1. (15+) ve Kadın': {label!r}")
        for c, unit in units.items():
            text = r[c] if c < len(r) else ""
            try:
                rate = float(text)
            except ValueError:
                raise ValidationError(f"{RAW.name}: {unit['code']} {label} {r[2]}: "
                                      f"not a number: {text!r}") from None
            records.append({"region_code": unit["code"], "age": m["age"],
                            "sex": SEXES[m["sex"]], "year": int(r[2]), "rate": rate})
    if not records:
        raise ValidationError(f"{RAW.name}: no data rows.")
    return units, pd.DataFrame(records)


# --- Step 2: provinces to regions --------------------------------------------------------

def region_table(units: dict[int, re.Match]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (regions: region_code, region; provinces: plate_code, province, region_code, region)."""
    codes = [u["code"] for u in units.values()]
    if len(codes) != len(set(codes)):
        raise ValidationError(f"{RAW.name}: a region column appears twice.")
    if codes.count(NATIONAL_CODE) != 1:
        raise ValidationError(f"{RAW.name}: expected exactly one Türkiye column.")
    regions = [u for u in units.values() if u["code"] != NATIONAL_CODE]
    if len(regions) != N_REGIONS:
        raise ValidationError(f"{RAW.name}: expected {N_REGIONS} regions, found {len(regions)}.")

    gdp = pd.read_csv(GDP_FILE, dtype={"plate_code": str})[["plate_code", "province"]].drop_duplicates()
    gdp = gdp[gdp["plate_code"] != NATIONAL_CODE]
    plate_of = dict(zip(gdp["province"], gdp["plate_code"]))
    if len(plate_of) != N_PROVINCES:
        raise ValidationError(f"{GDP_FILE.name}: expected {N_PROVINCES} province names.")

    rows, unknown = [], []
    for u in regions:
        for name in (n.strip() for n in u["names"].split(",")):
            if name not in plate_of:
                unknown.append(f"{name!r} in {u['code']}")
            rows.append({"plate_code": plate_of.get(name), "province": name,
                         "region_code": u["code"], "region": u["names"]})
    if unknown:
        raise ValidationError(f"{RAW.name}: province names not in the GDP data: {unknown}")
    provinces = pd.DataFrame(rows)

    twice = provinces[provinces.duplicated("plate_code", keep=False)]
    if len(twice):
        raise ValidationError("provinces in more than one region: "
                              f"{twice[['province', 'region_code']].to_dict('records')}")
    missing = sorted(set(plate_of) - set(provinces["province"]))
    if missing:
        raise ValidationError(f"provinces in no region: {missing}")

    table = pd.DataFrame([{"region_code": u["code"], "region": u["names"]} for u in units.values()])
    return table, provinces


# --- Step 3: validation ------------------------------------------------------------------

def validate(rates: pd.DataFrame) -> list[int]:
    if AGE not in set(rates["age"]):
        raise ValidationError(f"{RAW.name}: no rows for ages {AGE}.")
    years = sorted(int(y) for y in rates["year"].unique())
    if years != list(range(years[0], years[-1] + 1)):
        raise ValidationError(f"years are not consecutive: {years}")
    if rates.duplicated(["region_code", "age", "sex", "year"]).any():
        raise ValidationError("a region, age, sex and year appears twice.")
    for sex in SEXES.values():
        part = rates[(rates["age"] == AGE) & (rates["sex"] == sex)]
        if len(part) != (N_REGIONS + 1) * len(years):
            raise ValidationError(f"ages {AGE}, {sex}: a region or year is missing.")
    low, high = RATE_RANGE
    if not rates["rate"].between(low, high, inclusive="neither").all():
        raise ValidationError(f"rates outside {RATE_RANGE}.")
    # Türkiye is a weighted mean of the regions, so it lies between the lowest and highest.
    used = rates[rates["age"] == AGE]
    for (sex, year), part in used.groupby(["sex", "year"]):
        national = part.loc[part["region_code"] == NATIONAL_CODE, "rate"].iloc[0]
        others = part.loc[part["region_code"] != NATIONAL_CODE, "rate"]
        if not others.min() <= national <= others.max():
            raise ValidationError(f"{sex} {year}: Türkiye ({national}) is outside the regional range.")
    return years


# --- Step 4: run -------------------------------------------------------------------------

def main() -> int:
    try:
        units, rates = read_raw()
        regions, provinces = region_table(units)
        years = validate(rates)
    except (ValidationError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    tidy = rates[rates["age"] == AGE].merge(regions, on="region_code")
    tidy = tidy.assign(_tr=tidy["region_code"] == NATIONAL_CODE)
    tidy = tidy.sort_values(["_tr", "region_code", "sex", "year"])
    provinces = provinces.assign(_plate=provinces["plate_code"].astype(int)).sort_values("_plate")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tidy[["region_code", "region", "year", "sex", "rate"]].to_csv(OUT_RATE, index=False)
    provinces[["plate_code", "province", "region_code", "region"]].to_csv(OUT_REGIONS, index=False)

    print(f"Labour force participation, ages {AGE}: {N_REGIONS} regions + Türkiye, "
          f"{years[0]}–{years[-1]} ({len(years)} years), women and men")
    print(f"Regions: all {N_PROVINCES} provinces matched to exactly one region")
    for path in (OUT_RATE, OUT_REGIONS):
        print(f"Wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
