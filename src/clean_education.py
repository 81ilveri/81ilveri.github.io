"""Clean the two TÜİK education files into tidy (long) CSVs.

Inputs (TÜİK MEDAS, Ulusal Eğitim İstatistikleri, never modified):
    data/raw/tuik_mean_years_schooling_2011_2025.csv
        Ortalama Eğitim Süresi (yıl), population aged 25+, both sexes, 2011-2025.
    data/raw/tuik_education_level_by_sex_age_2011_2025.csv
        Bitirilen Eğitim Düzeyi: number of people by sex, age group and level, 2011 and 2025.

Outputs (data/clean/):
    education_mean_years.csv        province, plate_code, year, mean_years
    education_level.csv             province, plate_code, year, sex, age_group, level, count
    education_university_share.csv  share of university graduates by sex and age band

Layout of both raw files (pipe-separated, UTF-8 with BOM):
    - one header row with the units "Adana-1" ... "Türkiye-TR" (provinces are in columns)
    - a few empty rows
    - data rows: column 0 = measure, column 1 = group label, column 2 = year.
      A group label (e.g. "Kadın ve 25-29 ve Yüksekokul Veya Fakülte") is written only on
      the first row of its group; the next rows leave it empty, so we carry it forward.
    - empty cells in the counts file mean zero. A group that is zero in one year has no row
      for that year at all, so missing years of a group are filled with zero too.

University graduate share = (Yüksekokul Veya Fakülte + Yüksek Lisans + Doktora)
    ÷ everyone in that sex and age band except "Bilinmeyen" (level unknown) × 100.

Run from the project root:
    python src/clean_education.py
"""

from __future__ import annotations

import csv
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

ROOT = Path(__file__).resolve().parents[1]
RAW_MEAN = ROOT / "data" / "raw" / "tuik_mean_years_schooling_2011_2025.csv"
RAW_LEVEL = ROOT / "data" / "raw" / "tuik_education_level_by_sex_age_2011_2025.csv"
GDP_FILE = ROOT / "data" / "clean" / "gdp_per_capita.csv"   # used to check province names
OUT_DIR = ROOT / "data" / "clean"
OUT_MEAN = OUT_DIR / "education_mean_years.csv"
OUT_LEVEL = OUT_DIR / "education_level.csv"
OUT_SHARE = OUT_DIR / "education_university_share.csv"

MEAN_MEASURE = "Ortalama Eğitim Süresi (Yıl)"
LEVEL_MEASURE = "Bitirilen Eğitim Düzeyi"
SEXES = {"Kadın": "female", "Erkek": "male"}
UNKNOWN = "Bilinmeyen"
UNIVERSITY = ["Yüksekokul Veya Fakülte",
              "Yüksek Lisans (5 Veya 6 Yıllık Fakülteler Dahil)",
              "Doktora"]
ADULT_AGES = ["25-29", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-64", "65+"]
AGE_BANDS = {"25-34": ["25-29", "30-34"], "25+": ADULT_AGES}
MEAN_RANGE = (0.0, 20.0)   # sanity bounds for mean years of schooling


# --- Step 1: read a MEDAS pivot export -------------------------------------------------

def read_pivot(path: Path, measure: str) -> pd.DataFrame:
    """Return long rows: province, plate_code, label, year, value (text, '' if empty)."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = [[clean_text(c) for c in r] for r in csv.reader(f, delimiter="|")]

    header = next((r for r in rows if sum(bool(UNIT_PATTERN.match(c)) for c in r) > N_PROVINCES / 2), None)
    if header is None:
        raise ValidationError(f"{path.name}: no header row with units like 'Adana-1'.")
    units = {c: UNIT_PATTERN.match(text) for c, text in enumerate(header) if UNIT_PATTERN.match(text)}

    records, current_measure, current_label = [], "", ""
    for r in rows[rows.index(header) + 1:]:   # rows above the header are titles ("Sütunlar")
        if len(r) < 3:
            continue
        current_measure = r[0] or current_measure
        current_label = r[1] or current_label
        if not YEAR_PATTERN.match(r[2]):
            if any(r[c] for c in units if c < len(r)):
                raise ValidationError(f"{path.name}: a row with values but no year: {r[:3]}")
            continue  # empty row
        if current_measure != measure:
            raise ValidationError(f"{path.name}: unexpected measure {current_measure!r}.")
        for c, m in units.items():
            records.append({"province": m["name"].strip(), "plate_code": m["code"],
                            "label": current_label, "year": int(r[2]),
                            "value": r[c] if c < len(r) else ""})
    if not records:
        raise ValidationError(f"{path.name}: no data rows.")
    return pd.DataFrame(records)


def to_number(values: pd.Series, what: str) -> pd.Series:
    numbers = pd.to_numeric(values, errors="coerce")
    bad = values[numbers.isna() & (values != "")]
    if len(bad):
        raise ValidationError(f"{what}: values that are not numbers: {sorted(set(bad))[:5]}")
    return numbers


# --- Step 2: the two tidy tables -------------------------------------------------------

def mean_years_table() -> pd.DataFrame:
    raw = read_pivot(RAW_MEAN, MEAN_MEASURE)
    raw["mean_years"] = to_number(raw["value"], RAW_MEAN.name)
    return raw[["province", "plate_code", "year", "mean_years"]]


def level_table() -> pd.DataFrame:
    raw = read_pivot(RAW_LEVEL, LEVEL_MEASURE)
    parts = raw["label"].str.split(" ve ", n=2, expand=True)
    if parts.shape[1] != 3 or parts.isna().any().any():
        raise ValidationError(f"{RAW_LEVEL.name}: labels not like 'Kadın ve 25-29 ve <level>'.")
    raw["sex"], raw["age_group"], raw["level"] = parts[0], parts[1], parts[2]
    unknown_sex = set(raw["sex"]) - set(SEXES)
    if unknown_sex:
        raise ValidationError(f"{RAW_LEVEL.name}: unknown sex values {unknown_sex}.")

    count = to_number(raw["value"], RAW_LEVEL.name).fillna(0)   # empty cell = zero
    if (count != count.round()).any() or (count < 0).any():
        raise ValidationError(f"{RAW_LEVEL.name}: counts must be whole numbers >= 0.")
    raw["count"] = count.astype("int64")

    # A group that is zero in a year has no row for that year: add it as zero.
    keys = ["province", "plate_code", "sex", "age_group", "level"]
    groups = raw[keys].drop_duplicates()
    years = pd.DataFrame({"year": sorted(raw["year"].unique())})
    full = groups.merge(years, how="cross")
    tidy = full.merge(raw[keys + ["year", "count"]], on=keys + ["year"], how="left")
    tidy["count"] = tidy["count"].fillna(0).astype("int64")
    tidy["sex_en"] = tidy["sex"].map(SEXES)
    return tidy[["province", "plate_code", "year", "sex", "sex_en", "age_group", "level", "count"]]


def university_share_table(level: pd.DataFrame) -> pd.DataFrame:
    """Graduates, known level, unknown level and share, by sex (female/male/total) and band."""
    out = []
    for band, ages in AGE_BANDS.items():
        part = level[level["age_group"].isin(ages)].copy()
        part["graduates"] = part["count"].where(part["level"].isin(UNIVERSITY), 0)
        part["unknown"] = part["count"].where(part["level"] == UNKNOWN, 0)
        part["known"] = part["count"].where(part["level"] != UNKNOWN, 0)
        keys = ["province", "plate_code", "year"]
        by_sex = part.groupby(keys + ["sex_en"], as_index=False)[["graduates", "known", "unknown"]].sum()
        total = part.groupby(keys, as_index=False)[["graduates", "known", "unknown"]].sum()
        total["sex_en"] = "total"
        both = pd.concat([by_sex, total], ignore_index=True)
        both["age_band"] = band
        out.append(both)
    share = pd.concat(out, ignore_index=True)
    if (share["known"] <= 0).any():
        bad = share.loc[share["known"] <= 0, ["province", "year", "sex_en", "age_band"]]
        raise ValidationError(f"no people with a known level for: {bad.head().to_dict('records')}")
    share["share"] = share["graduates"] / share["known"] * 100
    share = share.rename(columns={"sex_en": "sex"})
    return share[["province", "plate_code", "year", "sex", "age_band",
                  "graduates", "known", "unknown", "share"]]


# --- Step 3: validation ------------------------------------------------------------------

def check_units(table: pd.DataFrame, what: str) -> None:
    units = table[["province", "plate_code"]].drop_duplicates()
    provinces = units[units["plate_code"] != NATIONAL_CODE]
    if (units["plate_code"] == NATIONAL_CODE).sum() != 1:
        raise ValidationError(f"{what}: expected exactly one Türkiye column.")
    codes = set(pd.to_numeric(provinces["plate_code"]).astype(int))
    if len(provinces) != N_PROVINCES or codes != set(range(1, N_PROVINCES + 1)):
        raise ValidationError(f"{what}: expected {N_PROVINCES} provinces, found {len(provinces)}; "
                              f"missing plate codes {sorted(set(range(1, N_PROVINCES + 1)) - codes)}.")
    # Same names as the GDP data, matched by plate code.
    gdp = pd.read_csv(GDP_FILE, dtype={"plate_code": str})[["plate_code", "province"]].drop_duplicates()
    merged = provinces.merge(gdp, on="plate_code", suffixes=("", "_gdp"))
    differ = merged[merged["province"] != merged["province_gdp"]]
    if len(differ):
        raise ValidationError(f"{what}: names differ from the GDP data: "
                              f"{differ[['plate_code', 'province', 'province_gdp']].to_dict('records')}")


def validate(mean: pd.DataFrame, level: pd.DataFrame) -> None:
    check_units(mean, RAW_MEAN.name)
    check_units(level, RAW_LEVEL.name)

    # Mean years: every unit, every year from first to last, no gaps, no empty cell.
    years = sorted(int(y) for y in mean["year"].unique())
    if years != list(range(years[0], years[-1] + 1)):
        raise ValidationError(f"mean years: years are not consecutive: {years}")
    if mean.duplicated(["plate_code", "year"]).any():
        raise ValidationError("mean years: a province appears twice in a year.")
    if len(mean) != (N_PROVINCES + 1) * len(years):
        raise ValidationError("mean years: a province-year is missing.")
    missing = mean[mean["mean_years"].isna()]
    if len(missing):
        raise ValidationError(f"mean years: empty values: {missing.head().to_dict('records')}")
    low, high = MEAN_RANGE
    if not mean["mean_years"].between(low, high, inclusive="neither").all():
        raise ValidationError(f"mean years: values outside {MEAN_RANGE}.")

    # Counts: the first and last year of the mean-years file, nothing else.
    level_years = sorted(int(y) for y in level["year"].unique())
    if level_years != [years[0], years[-1]]:
        raise ValidationError(f"counts: expected years {[years[0], years[-1]]}, found {level_years}.")
    for name, needed in (("age groups", ADULT_AGES), ("levels", UNIVERSITY + [UNKNOWN])):
        column = "age_group" if name == "age groups" else "level"
        absent = set(needed) - set(level[column])
        if absent:
            raise ValidationError(f"counts: {name} missing: {sorted(absent)}")
    if level.duplicated(["plate_code", "year", "sex", "age_group", "level"]).any():
        raise ValidationError("counts: a group appears twice.")
    # Every province has people aged 25+ for each sex and year (otherwise its column is missing).
    adults = (level[level["age_group"].isin(ADULT_AGES)]
              .groupby(["plate_code", "year", "sex"])["count"].sum())
    expected = (N_PROVINCES + 1) * len(level_years) * len(SEXES)
    if len(adults) != expected or (adults <= 0).any():
        raise ValidationError(f"counts: a province, year or sex has no people aged 25+: "
                              f"{adults[adults <= 0].index.tolist()[:5]}")

    # The 81 provinces add up to Türkiye, exactly, in every cell.
    keys = ["year", "sex", "age_group", "level"]
    provinces = level[level["plate_code"] != NATIONAL_CODE].groupby(keys)["count"].sum()
    turkey = level[level["plate_code"] == NATIONAL_CODE].set_index(keys)["count"]
    gap = (provinces - turkey).abs()
    if gap.isna().any() or (gap > 0).any():
        worst = gap.sort_values(ascending=False).head(3)
        raise ValidationError(f"counts: the 81 provinces do not add up to Türkiye: {worst.to_dict()}")


# --- Step 4: run -------------------------------------------------------------------------

def sort_units(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    order = pd.to_numeric(table["plate_code"], errors="coerce").fillna(999)
    return table.assign(_unit=order).sort_values(["_unit"] + columns).drop(columns="_unit")


def main() -> int:
    try:
        mean = mean_years_table()
        level = level_table()
        validate(mean, level)
        share = university_share_table(level)
    except (ValidationError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sort_units(mean, ["year"]).to_csv(OUT_MEAN, index=False)
    sort_units(level, ["year", "sex", "age_group", "level"]).to_csv(OUT_LEVEL, index=False)
    sort_units(share, ["age_band", "year", "sex"]).to_csv(OUT_SHARE, index=False, float_format="%.4f")

    years = sorted(int(y) for y in mean["year"].unique())
    print(f"Mean years: {N_PROVINCES} provinces + Türkiye, {years[0]}–{years[-1]} ({len(years)} years)")
    print(f"Counts: years {sorted(int(y) for y in level['year'].unique())}, {level['age_group'].nunique()} age groups, "
          f"{level['level'].nunique()} levels; 81 provinces add up to Türkiye in every cell")
    for path in (OUT_MEAN, OUT_LEVEL, OUT_SHARE):
        print(f"Wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
