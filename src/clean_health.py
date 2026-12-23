"""Clean the TÜİK health files and the official population into tidy (long) CSVs.

Inputs (TÜİK MEDAS, never modified):
    data/raw/tuik_health_personnel_by_type_sector_2002_2024.csv
        Sağlık Personeli Sayısı: number of health personnel by type (specialist, general
        practitioner, resident, dentist, nurse, midwife, pharmacist) and sector (Ministry of
        Health, university, private), 81 provinces and Türkiye.
    data/raw/tuik_hospital_beds_per_100k_2002_2024.csv
        Yüzbin Kişi Başına Toplam Hastane Yatak Sayısı: hospital beds per 100,000 people,
        a ready rate published by TÜİK.
    data/raw/tuik_visits_per_physician_turkiye_2009_2024.csv
        Hekim Başına Düşen Toplam Müracaat Sayısı: visits per physician, Türkiye only.
    data/raw/tuik_population_adnks_2007_2025.csv
        ADNKS (address-based) population, 81 provinces and Türkiye. Some numbers are written
        in scientific notation (1.2573836E7).

Outputs (data/clean/):
    population_adnks.csv          province, plate_code, year, population
    health_personnel.csv          province, plate_code, year, type, sector, count
    health_doctors_per_100k.csv   province, plate_code, year, doctors, population, per_100k
    health_beds_per_100k.csv      province, plate_code, year, beds_per_100k
    health_visits_per_physician.csv  year, visits

Doctors per 100,000 people = (Uzman + Pratisyen + Asistan Hekim, all three sectors)
    ÷ ADNKS population of the same year × 100,000. Dentists, nurses, midwives and
    pharmacists are left out. The population is the official ADNKS count, not the
    population derived from the GDP files (that one is higher).

The script stops with an error if a province, year, personnel type or sector is missing,
if a value is empty or not a whole number where a count is expected, or if the 81
provinces do not add up to Türkiye (personnel counts and population).

Run from the project root:
    python src/clean_health.py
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
    UNIT_PATTERN,
    YEAR_PATTERN,
    ValidationError,
    clean_text,
)
from src.clean_education import check_units, read_pivot  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW_PERSONNEL = RAW / "tuik_health_personnel_by_type_sector_2002_2024.csv"
RAW_BEDS = RAW / "tuik_hospital_beds_per_100k_2002_2024.csv"
RAW_VISITS = RAW / "tuik_visits_per_physician_turkiye_2009_2024.csv"
RAW_POPULATION = RAW / "tuik_population_adnks_2007_2025.csv"
OUT_DIR = ROOT / "data" / "clean"
OUT_POPULATION = OUT_DIR / "population_adnks.csv"
OUT_PERSONNEL = OUT_DIR / "health_personnel.csv"
OUT_DOCTORS = OUT_DIR / "health_doctors_per_100k.csv"
OUT_BEDS = OUT_DIR / "health_beds_per_100k.csv"
OUT_VISITS = OUT_DIR / "health_visits_per_physician.csv"

PERSONNEL_MEASURE = "Sağlık Personeli Sayısı"
BEDS_MEASURE = "Yüzbin Kişi Başına Toplam Hastane Yatak Sayısı"
VISITS_MEASURE = "Hekim Başına Düşen Toplam Müracaat Sayısı"
TYPES = ["Uzman Hekim", "Pratisyen Hekim", "Asistan Hekim", "Diş Hekimi", "Hemşire", "Ebe", "Eczacı"]
DOCTORS = ["Uzman Hekim", "Pratisyen Hekim", "Asistan Hekim"]   # dentists are not counted
SECTORS = ["Sağlık Bakanlığı", "Üniversite", "Özel"]
# "1. (Uzman Hekim) ve 2. (Üniversite)" -> type="Uzman Hekim", sector="Üniversite"
LABEL_PATTERN = re.compile(r"^\d+\.\s*\((?P<type>[^)]+)\)\s+ve\s+\d+\.\s*\((?P<sector>[^)]+)\)$")
PER = 100_000


def number(text: str, what: str, whole: bool = False) -> float:
    """A number from a cell; '1.2573836E7' is accepted. Empty or bad cells stop the script."""
    try:
        value = float(text)
    except ValueError:
        raise ValidationError(f"{what}: not a number: {text!r}") from None
    if whole and value != round(value):
        raise ValidationError(f"{what}: expected a whole number, found {text!r}")
    return value


def check_years(table: pd.DataFrame, what: str) -> list[int]:
    """Every unit has every year, once, and the years have no gap."""
    years = sorted(int(y) for y in table["year"].unique())
    if years != list(range(years[0], years[-1] + 1)):
        raise ValidationError(f"{what}: years are not consecutive: {years}")
    keys = [c for c in ("plate_code", "type", "sector") if c in table.columns]
    counts = table.groupby(keys)["year"].nunique() if keys else pd.Series([table["year"].nunique()])
    if (counts != len(years)).any() or table.duplicated(keys + ["year"]).any():
        raise ValidationError(f"{what}: a unit is missing a year or has one twice")
    return years


def add_up(table: pd.DataFrame, value: str, keys: list[str], what: str) -> None:
    """The 81 provinces add up to Türkiye, exactly, for every key."""
    provinces = table[table["plate_code"] != NATIONAL_CODE].groupby(keys)[value].sum()
    turkey = table[table["plate_code"] == NATIONAL_CODE].set_index(keys)[value]
    gap = (provinces - turkey).abs()
    if gap.isna().any() or (gap > 0).any():
        worst = gap.sort_values(ascending=False).head(3)
        raise ValidationError(f"{what}: the 81 provinces do not add up to Türkiye: {worst.to_dict()}")


# --- Population (ADNKS) ----------------------------------------------------------------

def population_table() -> pd.DataFrame:
    """Long file: column 0 = year (only on the first row of a year), column 1 = unit, column 2 = value."""
    with RAW_POPULATION.open(encoding="utf-8-sig", newline="") as f:
        rows = [[clean_text(c) for c in r] for r in csv.reader(f, delimiter="|")]
    records, year = [], None
    for r in rows:
        if len(r) < 3:
            continue
        if YEAR_PATTERN.match(r[0]):
            year = int(r[0])
        m = UNIT_PATTERN.match(r[1])
        if not m:
            if r[2] and year is not None and r[0] != "Satırlar" and any(c.isdigit() for c in r[2]):
                raise ValidationError(f"{RAW_POPULATION.name}: a value with no province: {r[:3]}")
            continue
        if year is None:
            raise ValidationError(f"{RAW_POPULATION.name}: a province before the first year: {r[:3]}")
        value = number(r[2], f"{RAW_POPULATION.name} {m['name']} {year}", whole=True)
        records.append({"province": m["name"].strip(), "plate_code": m["code"], "year": year,
                        "population": int(value)})
    if not records:
        raise ValidationError(f"{RAW_POPULATION.name}: no data rows.")
    table = pd.DataFrame(records)
    check_units(table, RAW_POPULATION.name)
    check_years(table, RAW_POPULATION.name)
    if (table["population"] <= 0).any():
        raise ValidationError(f"{RAW_POPULATION.name}: a population is zero or negative")
    add_up(table, "population", ["year"], RAW_POPULATION.name)
    return table


# --- Health personnel --------------------------------------------------------------------

def personnel_table() -> pd.DataFrame:
    raw = read_pivot(RAW_PERSONNEL, PERSONNEL_MEASURE)
    parts = raw["label"].str.extract(LABEL_PATTERN)
    if parts.isna().any().any():
        bad = sorted(set(raw.loc[parts.isna().any(axis=1), "label"]))
        raise ValidationError(f"{RAW_PERSONNEL.name}: labels not like '1. (Uzman Hekim) ve 1. (Sağlık Bakanlığı)': {bad[:3]}")
    raw["type"], raw["sector"] = parts["type"], parts["sector"]
    for name, needed, found in (("types", TYPES, set(raw["type"])), ("sectors", SECTORS, set(raw["sector"]))):
        if set(needed) != found:
            raise ValidationError(f"{RAW_PERSONNEL.name}: {name} missing {sorted(set(needed) - found)}, "
                                  f"unexpected {sorted(found - set(needed))}")
    raw["count"] = [int(number(v, f"{RAW_PERSONNEL.name} {p} {lab} {y}", whole=True))
                    for v, p, lab, y in zip(raw["value"], raw["province"], raw["label"], raw["year"])]
    if (raw["count"] < 0).any():
        raise ValidationError(f"{RAW_PERSONNEL.name}: a negative count")
    table = raw[["province", "plate_code", "year", "type", "sector", "count"]]
    check_units(table, RAW_PERSONNEL.name)
    check_years(table, RAW_PERSONNEL.name)
    if table.groupby(["plate_code", "year"]).size().ne(len(TYPES) * len(SECTORS)).any():
        raise ValidationError(f"{RAW_PERSONNEL.name}: a type or sector is missing for a province and year")
    add_up(table, "count", ["year", "type", "sector"], RAW_PERSONNEL.name)
    return table


def doctors_table(personnel: pd.DataFrame, population: pd.DataFrame) -> pd.DataFrame:
    """Doctors per 100,000 people, for the years both files cover."""
    doctors = (personnel[personnel["type"].isin(DOCTORS)]
               .groupby(["province", "plate_code", "year"], as_index=False)["count"].sum()
               .rename(columns={"count": "doctors"}))
    years = sorted(set(doctors["year"]) & set(population["year"]))
    if not years or years != list(range(years[0], years[-1] + 1)):
        raise ValidationError(f"doctors: the personnel and population years do not overlap well: {years}")
    table = doctors[doctors["year"].isin(years)].merge(
        population[["plate_code", "year", "population"]], on=["plate_code", "year"], how="left")
    if table["population"].isna().any():
        raise ValidationError("doctors: a province and year has no population")
    table["per_100k"] = table["doctors"] / table["population"] * PER
    return table


# --- Hospital beds and visits ---------------------------------------------------------------

def beds_table() -> pd.DataFrame:
    raw = read_pivot(RAW_BEDS, BEDS_MEASURE)
    raw["beds_per_100k"] = [number(v, f"{RAW_BEDS.name} {p} {y}") for v, p, y in
                            zip(raw["value"], raw["province"], raw["year"])]
    table = raw[["province", "plate_code", "year", "beds_per_100k"]]
    check_units(table, RAW_BEDS.name)
    check_years(table, RAW_BEDS.name)
    if (table["beds_per_100k"] <= 0).any():
        raise ValidationError(f"{RAW_BEDS.name}: a rate is zero or negative")
    return table


def visits_table() -> pd.DataFrame:
    """Türkiye only: one unit column, so the province header check of read_pivot does not apply."""
    with RAW_VISITS.open(encoding="utf-8-sig", newline="") as f:
        rows = [[clean_text(c) for c in r] for r in csv.reader(f, delimiter="|")]
    header = next((r for r in rows if f"Türkiye-{NATIONAL_CODE}" in r), None)
    if header is None:
        raise ValidationError(f"{RAW_VISITS.name}: no Türkiye column")
    col = header.index(f"Türkiye-{NATIONAL_CODE}")
    records, measure = [], ""
    for r in rows[rows.index(header) + 1:]:
        if len(r) <= col:
            continue
        measure = r[0] or measure
        if not YEAR_PATTERN.match(r[2]):
            if r[col]:
                raise ValidationError(f"{RAW_VISITS.name}: a value with no year: {r}")
            continue
        if measure != VISITS_MEASURE:
            raise ValidationError(f"{RAW_VISITS.name}: unexpected measure {measure!r}")
        records.append({"year": int(r[2]), "visits": number(r[col], f"{RAW_VISITS.name} {r[2]}")})
    table = pd.DataFrame(records)
    if table.empty:
        raise ValidationError(f"{RAW_VISITS.name}: no data rows")
    check_years(table, RAW_VISITS.name)
    return table


# --- Run -----------------------------------------------------------------------------------

def sort_units(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    order = pd.to_numeric(table["plate_code"], errors="coerce").fillna(999)
    return table.assign(_unit=order).sort_values(["_unit"] + columns).drop(columns="_unit")


def main() -> int:
    try:
        population = population_table()
        personnel = personnel_table()
        doctors = doctors_table(personnel, population)
        beds = beds_table()
        visits = visits_table()
    except (ValidationError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sort_units(population, ["year"]).to_csv(OUT_POPULATION, index=False)
    sort_units(personnel, ["year", "type", "sector"]).to_csv(OUT_PERSONNEL, index=False)
    sort_units(doctors, ["year"]).to_csv(OUT_DOCTORS, index=False, float_format="%.4f")
    sort_units(beds, ["year"]).to_csv(OUT_BEDS, index=False)
    visits.to_csv(OUT_VISITS, index=False)

    span = lambda t: f"{t['year'].min()}–{t['year'].max()}"   # noqa: E731
    print(f"Population (ADNKS): {N_PROVINCES} provinces + Türkiye, {span(population)}; provinces add up to Türkiye")
    print(f"Personnel: {len(TYPES)} types x {len(SECTORS)} sectors, {span(personnel)}; provinces add up to Türkiye")
    print(f"Doctors per 100,000: {span(doctors)} (years with both personnel and population)")
    print(f"Hospital beds per 100,000: {span(beds)}; visits per physician (Türkiye): {span(visits)}")
    for path in (OUT_POPULATION, OUT_PERSONNEL, OUT_DOCTORS, OUT_BEDS, OUT_VISITS):
        print(f"Wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
