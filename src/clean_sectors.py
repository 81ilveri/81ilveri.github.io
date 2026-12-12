"""Clean TÜİK sector shares of provincial GDP into a tidy (long) CSV.

Input : data/raw/tuik_sector_shares_2004_2025.xls  (TÜİK MEDAS pivot export)
Output: data/clean/sector_shares.csv

The raw file has the same layout as the GDP file:
    - one header row with units "Adana-1" ... "Türkiye-TR"
    - one block of year rows per sector, labelled e.g.
      "Cari Fiyatlarla ve A. (Tarım, Ormancılık Ve Balıkçılık)"

Two things to know about the numbers (both checked in validate()):
    1. Block "C" (manufacturing) is a part of "BTE" (industry), not an extra
       sector. The 10 A10 sectors are A, BTE, F, GTI, J, K, L, M_N, OTQ, RTU;
       C is kept but flagged with a10 = False so it is never added twice.
    2. The shares are shares of GDP. GDP also contains net taxes on products,
       which are not a sector, so the 10 sectors add up to about 87-90, not 100.
       Within a year this sum is the same for every province (taxes are spread
       in proportion to value added). We add share_gva: the share of the
       province's gross value added (the 10 sectors rescaled to sum to 100).

Run from the project root:
    python src/clean_sectors.py
"""

from __future__ import annotations

import re
import sys
import warnings
from pathlib import Path

import pandas as pd

if __package__ in (None, ""):  # run as a script: make the project root importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.clean_gdp import (  # noqa: E402  (shared helpers from the GDP cleaning step)
    N_PROVINCES,
    NATIONAL_CODE,
    UNIT_PATTERN,
    ValidationError,
    as_year,
    clean_text,
    find_header_row,
    find_year_column,
)

ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data" / "raw" / "tuik_sector_shares_2004_2025.xls"
OUT_FILE = ROOT / "data" / "clean" / "sector_shares.csv"

# "Cari Fiyatlarla ve A. (Tarım, Ormancılık Ve Balıkçılık)" -> code "A", name "Tarım, ..."
BLOCK_PATTERN = re.compile(r"^Cari Fiyatlarla ve (?P<code>[A-Z_]+)\.\s*\((?P<name>.+)\)$")

# NACE Rev.2 A10 grouping, with English names for the bilingual app.
A10_SECTORS = {
    "A": "Agriculture, forestry and fishing",
    "BTE": "Industry (mining, manufacturing, energy, water)",
    "F": "Construction",
    "GTI": "Trade, transport, accommodation and food services",
    "J": "Information and communication",
    "K": "Financial and insurance activities",
    "L": "Real estate activities",
    "M_N": "Professional, scientific, technical and support services",
    "OTQ": "Public administration, defence, education, health and social work",
    "RTU": "Other services",
}
SUB_SECTORS = {"C": ("BTE", "Manufacturing (part of industry)")}  # code -> (parent, English name)

# Sanity bounds for the sum of the 10 sectors (share of GDP that is value added).
SUM_RANGE = (80.0, 100.5)
MAX_SPREAD_WITHIN_YEAR = 0.2   # rounding of the published 2-decimal shares


# --- Step 1: locate the structure ---------------------------------------------------

def find_blocks(raw: pd.DataFrame) -> list[tuple[int, str, str]]:
    """Return [(row, code, Turkish name)] for every sector label, in row order."""
    blocks = []
    for r in range(raw.shape[0]):
        for c in range(raw.shape[1]):
            m = BLOCK_PATTERN.match(clean_text(raw.iat[r, c]))
            if m:
                blocks.append((r, m["code"], m["name"].strip()))
    if not blocks:
        raise ValidationError("No sector blocks like 'Cari Fiyatlarla ve A. (...)' found.")
    return blocks


# --- Step 2: wide -> long -------------------------------------------------------------

def build_tidy_table(raw: pd.DataFrame) -> pd.DataFrame:
    header_row = find_header_row(raw)
    year_col = find_year_column(raw)
    blocks = find_blocks(raw)

    unit_cols = {}
    for c in range(raw.shape[1]):
        m = UNIT_PATTERN.match(clean_text(raw.iat[header_row, c]))
        if m:
            unit_cols[c] = (m["name"].strip(), m["code"])

    records = []
    for i, (start, code, name) in enumerate(blocks):
        end = blocks[i + 1][0] if i + 1 < len(blocks) else raw.shape[0]
        for r in range(start, end):
            year = as_year(raw.iat[r, year_col])
            if year is None:
                continue
            for c, (province, plate) in unit_cols.items():
                records.append({
                    "province": province, "plate_code": plate, "year": year,
                    "sector_code": code, "sector_name": name, "share": raw.iat[r, c],
                })
    tidy = pd.DataFrame(records)
    tidy["share"] = pd.to_numeric(tidy["share"], errors="coerce")  # text -> NaN -> caught below
    tidy["a10"] = tidy["sector_code"].isin(A10_SECTORS)
    tidy["sector_name_en"] = tidy["sector_code"].map(
        {**A10_SECTORS, **{k: v[1] for k, v in SUB_SECTORS.items()}}
    )

    # Share of gross value added: rescale so the 10 A10 sectors sum to 100.
    a10_sum = tidy[tidy["a10"]].groupby(["plate_code", "year"])["share"].sum().rename("a10_sum")
    tidy = tidy.join(a10_sum, on=["plate_code", "year"])
    tidy["share_gva"] = (tidy["share"] / tidy["a10_sum"] * 100).round(2)

    # Order: provinces by plate code, then Türkiye; sectors in file order; years.
    tidy["_unit"] = pd.to_numeric(tidy["plate_code"], errors="coerce").fillna(999)
    sector_order = {code: i for i, (_, code, _) in enumerate(blocks)}
    tidy["_sector"] = tidy["sector_code"].map(sector_order)
    tidy = tidy.sort_values(["_unit", "_sector", "year"]).reset_index(drop=True)
    return tidy[["province", "plate_code", "year", "sector_code", "sector_name",
                 "sector_name_en", "a10", "share", "share_gva", "a10_sum"]]


# --- Step 3: validation --------------------------------------------------------------

def validate(tidy: pd.DataFrame) -> pd.DataFrame:
    """Raise ValidationError on any problem; return the per-year sum summary."""
    errors = []

    # Units: 81 provinces with plate codes 1..81, plus Türkiye
    units = tidy[["province", "plate_code"]].drop_duplicates()
    provinces = units[units["plate_code"] != NATIONAL_CODE]
    if (units["plate_code"] == NATIONAL_CODE).sum() != 1:
        errors.append("Expected exactly one national unit (plate_code 'TR').")
    codes = set(pd.to_numeric(provinces["plate_code"]).astype(int))
    if len(provinces) != N_PROVINCES or codes != set(range(1, N_PROVINCES + 1)):
        errors.append(f"Expected {N_PROVINCES} provinces with plate codes 1-{N_PROVINCES}, "
                      f"found {len(provinces)} (missing codes: {sorted(set(range(1, 82)) - codes)}).")

    # Sectors: exactly the A10 set plus the known sub-sector(s)
    found = set(tidy["sector_code"])
    expected = set(A10_SECTORS) | set(SUB_SECTORS)
    if found != expected:
        errors.append(f"Unexpected sector blocks. Missing: {sorted(expected - found)}, "
                      f"new: {sorted(found - expected)}.")

    # Complete panel, valid values, no duplicates
    keys = ["plate_code", "year", "sector_code"]
    if tidy.duplicated(keys).any():
        errors.append(f"{tidy.duplicated(keys).sum()} duplicate unit-year-sector rows.")
    n_years = tidy["year"].nunique()
    expected_rows = len(units) * len(found) * n_years
    if len(tidy) != expected_rows:
        errors.append(f"Expected {expected_rows} rows (units × sectors × years), found {len(tidy)}.")
    bad = tidy[tidy["share"].isna() | (tidy["share"] < 0) | (tidy["share"] > 100)]
    if not bad.empty:
        errors.append(f"{len(bad)} missing or out-of-range shares, e.g.:\n"
                      f"{bad[['province', 'year', 'sector_code', 'share']].head().to_string(index=False)}")

    # Sub-sector must not exceed its parent (manufacturing <= industry)
    for sub, (parent, _) in SUB_SECTORS.items():
        if not {sub, parent} <= found:  # a missing block is already reported above
            continue
        wide = tidy[tidy["sector_code"].isin([sub, parent])].pivot(
            index=["plate_code", "year"], columns="sector_code", values="share")
        if (wide[sub] > wide[parent] + 0.01).any():
            errors.append(f"Sector {sub} is larger than its parent {parent} somewhere.")

    # Sum of the 10 sectors: plausible, and the same for every unit within a year
    sums = tidy[tidy["a10"]].groupby(["year", "plate_code"])["share"].sum()
    per_year = sums.groupby("year").agg(["min", "max"])
    per_year["spread"] = per_year["max"] - per_year["min"]
    if ((sums < SUM_RANGE[0]) | (sums > SUM_RANGE[1])).any():
        errors.append(f"Sum of the 10 sectors outside {SUM_RANGE} for some province-years.")
    if (per_year["spread"] > MAX_SPREAD_WITHIN_YEAR).any():
        errors.append("Sum of the 10 sectors differs across provinces within a year by more than "
                      f"{MAX_SPREAD_WITHIN_YEAR}:\n{per_year[per_year['spread'] > MAX_SPREAD_WITHIN_YEAR]}")

    if errors:
        raise ValidationError("Validation failed:\n- " + "\n- ".join(errors))
    return per_year


# --- Main ----------------------------------------------------------------------------

def main() -> int:
    if not RAW_FILE.exists():
        print(f"ERROR: raw file not found: {RAW_FILE}", file=sys.stderr)
        return 1
    with warnings.catch_warnings():  # xlrd is the only reader for old .xls (see clean_gdp.py)
        warnings.filterwarnings("ignore", message=".*xlrd engine is deprecated.*")
        raw = pd.read_excel(RAW_FILE, header=None, dtype=object, engine="xlrd")
    try:
        tidy = build_tidy_table(raw)
        per_year = validate(tidy)
    except ValidationError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    tidy.drop(columns="a10_sum").to_csv(OUT_FILE, index=False, encoding="utf-8")

    years = sorted(tidy["year"].unique())
    print(f"Wrote {OUT_FILE.relative_to(ROOT)}")
    print(f"Years: {years[0]}–{years[-1]}   Rows: {len(tidy)} "
          f"({tidy['plate_code'].nunique()} units × {tidy['sector_code'].nunique()} sectors × {len(years)} years)")
    print("\nSum of the 10 A10 sectors (share of GDP), per year:")
    print(f"  range {per_year['min'].min():.2f}–{per_year['max'].max():.2f}; "
          f"largest difference between provinces within a year: {per_year['spread'].max():.2f}")
    print("  -> not 100: the remaining ~10–12% of GDP is net taxes on products, which is no sector.")
    print("     share_gva rescales the 10 sectors to 100% of gross value added.")
    print("  Manufacturing (C) is part of industry (BTE) and is excluded from the sums (a10 = False).")

    latest = tidy[(tidy["year"] == years[-1]) & (tidy["sector_code"] == "A")
                  & (tidy["plate_code"] != NATIONAL_CODE)].sort_values("share", ascending=False)
    tr = tidy[(tidy["year"] == years[-1]) & (tidy["sector_code"] == "A")
              & (tidy["plate_code"] == NATIONAL_CODE)]["share"].iloc[0]
    print(f"\nAgriculture share of GDP in {years[-1]}: Türkiye {tr:.1f}%; highest:")
    print(latest[["province", "share"]].head(5).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
