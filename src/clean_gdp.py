"""Clean TÜİK provincial GDP per capita data into a tidy (long) CSV.

Input : data/raw/tuik_gdp_per_capita_2004_2025.xls  (TÜİK MEDAS pivot export)
Output: data/clean/gdp_per_capita.csv

The raw file is a wide pivot table:
    - one header row with units such as "Adana-1" ... "Türkiye-TR"
    - a USD block ("ABD Doları ve Cari Fiyatlarla") and a TL block
      ("TL ve Cari Fiyatlarla"), each with one row per year.

Everything is located by its label/content, never by a fixed row number,
so the script keeps working when TÜİK adds a new year.

Run from the project root:
    python src/clean_gdp.py
"""

from __future__ import annotations

import re
import sys
import unicodedata
import warnings
from pathlib import Path

import pandas as pd

# --- Paths & constants -------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data" / "raw" / "tuik_gdp_per_capita_2004_2025.xls"
OUT_FILE = ROOT / "data" / "clean" / "gdp_per_capita.csv"

BLOCK_LABELS = {
    "usd": "ABD Doları ve Cari Fiyatlarla",
    "tl": "TL ve Cari Fiyatlarla",
}
NATIONAL_CODE = "TR"
N_PROVINCES = 81

# "Kahramanmaraş-46" -> name="Kahramanmaraş", code="46"; "Türkiye-TR" -> code="TR"
UNIT_PATTERN = re.compile(r"^(?P<name>.+)-(?P<code>\d{1,2}|TR)$")
YEAR_PATTERN = re.compile(r"^(19|20)\d{2}$")


class ValidationError(Exception):
    """Raised when the raw or cleaned data does not look as expected."""


# --- Small helpers -------------------------------------------------------------

def clean_text(value) -> str:
    """Turn a cell into a trimmed string in Unicode NFC form.

    NFC makes sure that e.g. 'ş' is always stored as one character, so
    'Kahramanmaraş' typed by different systems compares as equal.
    """
    if pd.isna(value):
        return ""
    return unicodedata.normalize("NFC", str(value)).strip()


def as_year(value) -> int | None:
    """Return the cell as an int year (e.g. '2004' or 2004 -> 2004), else None."""
    text = clean_text(value)
    if text.endswith(".0"):  # Excel sometimes stores 2004 as 2004.0
        text = text[:-2]
    return int(text) if YEAR_PATTERN.match(text) else None


# --- Step 1: locate the structure of the sheet ----------------------------------

def find_header_row(raw: pd.DataFrame) -> int:
    """The header row is the row with the most 'Name-Code' cells.

    We only require 'many' matches here; the exact count (81 + Türkiye) is
    checked in validate(), which gives a more precise error message.
    """
    counts = raw.apply(
        lambda row: sum(bool(UNIT_PATTERN.match(clean_text(v))) for v in row), axis=1
    )
    row = int(counts.idxmax())
    if counts[row] < 10:
        raise ValidationError(
            f"Could not find a header row with 'Name-Code' units like 'Adana-1' "
            f"(best candidate: row {row} with {counts[row]} matches)."
        )
    return row


def find_year_column(raw: pd.DataFrame) -> int:
    """The year column is the column with the most 4-digit year values."""
    counts = raw.apply(lambda col: col.map(as_year).notna().sum(), axis=0)
    col = int(counts.idxmax())
    if counts[col] == 0:
        raise ValidationError("Could not find a column containing years.")
    return col


def find_block_starts(raw: pd.DataFrame) -> dict[str, int]:
    """Return the row index where each block label (USD, TL) appears."""
    starts = {}
    for key, label in BLOCK_LABELS.items():
        hits = [
            (r, c)
            for r in range(raw.shape[0])
            for c in range(raw.shape[1])
            if clean_text(raw.iat[r, c]) == label
        ]
        if len(hits) != 1:
            raise ValidationError(
                f"Expected the block label '{label}' exactly once, found {len(hits)} times."
            )
        starts[key] = hits[0][0]
    return starts


# --- Step 2: turn each wide block into a long table ------------------------------

def extract_block(
    raw: pd.DataFrame,
    start: int,
    end: int,
    year_col: int,
    unit_cols: dict[int, tuple[str, str]],
    value_name: str,
) -> pd.DataFrame:
    """Read rows [start, end) of one block and reshape them to long format.

    Returns columns: province, plate_code, year, <value_name>
    """
    records = []
    for r in range(start, end):
        year = as_year(raw.iat[r, year_col])
        if year is None:  # skip blank/notes rows inside the block
            continue
        for c, (name, code) in unit_cols.items():
            records.append(
                {"province": name, "plate_code": code, "year": year,
                 value_name: raw.iat[r, c]}
            )
    block = pd.DataFrame(records)
    if block.empty:
        raise ValidationError(f"No year rows found in the '{value_name}' block.")
    # Non-numeric cells (e.g. '-' or text) become NaN and are caught by validation.
    block[value_name] = pd.to_numeric(block[value_name], errors="coerce")
    return block


def build_tidy_table(raw: pd.DataFrame) -> pd.DataFrame:
    header_row = find_header_row(raw)
    year_col = find_year_column(raw)
    starts = find_block_starts(raw)

    # Map each data column to (province name, plate code) from the header row.
    unit_cols: dict[int, tuple[str, str]] = {}
    for c in range(raw.shape[1]):
        m = UNIT_PATTERN.match(clean_text(raw.iat[header_row, c]))
        if m:
            unit_cols[c] = (m["name"].strip(), m["code"])

    # A block runs from its label row up to the next block's label (or the end).
    ordered = sorted(starts.items(), key=lambda kv: kv[1])
    bounds = {
        key: (row, ordered[i + 1][1] if i + 1 < len(ordered) else raw.shape[0])
        for i, (key, row) in enumerate(ordered)
    }

    usd = extract_block(raw, *bounds["usd"], year_col, unit_cols, "gdp_pc_usd")
    tl = extract_block(raw, *bounds["tl"], year_col, unit_cols, "gdp_pc_tl")

    keys = ["province", "plate_code", "year"]
    # Duplicates are checked BEFORE merging, otherwise a merge would multiply them.
    for name, block in (("USD", usd), ("TL", tl)):
        dups = block[block.duplicated(keys, keep=False)]
        if not dups.empty:
            raise ValidationError(f"Duplicate province-year rows in {name} block:\n{dups}")

    # Outer merge: a province-year present in only one block shows up with a NaN.
    tidy = tl.merge(usd, on=keys, how="outer")

    # Relative index: province TL value / Türkiye TL value in the same year × 100.
    national = (
        tidy.loc[tidy["plate_code"] == NATIONAL_CODE, ["year", "gdp_pc_tl"]]
        .rename(columns={"gdp_pc_tl": "tr_tl"})
    )
    tidy = tidy.merge(national, on="year", how="left")
    tidy["gdp_pc_rel_tr"] = (tidy["gdp_pc_tl"] / tidy["tr_tl"] * 100).round(2)
    tidy = tidy.drop(columns="tr_tl")

    # Sort: provinces by plate code 1..81, then Türkiye; each by year.
    tidy["_order"] = pd.to_numeric(tidy["plate_code"], errors="coerce").fillna(999)
    tidy = (
        tidy.sort_values(["_order", "year"])
        .drop(columns="_order")
        .reset_index(drop=True)
    )
    return tidy[["province", "plate_code", "year", "gdp_pc_tl", "gdp_pc_usd", "gdp_pc_rel_tr"]]


# --- Step 3: validation ----------------------------------------------------------

def validate(tidy: pd.DataFrame) -> None:
    errors = []

    # 81 provinces + Türkiye, plate codes exactly 1..81
    units = tidy[["province", "plate_code"]].drop_duplicates()
    provinces = units[units["plate_code"] != NATIONAL_CODE]
    national = units[units["plate_code"] == NATIONAL_CODE]

    if len(national) != 1:
        errors.append(f"Expected exactly 1 national row (plate_code 'TR'), found {len(national)}.")
    if len(provinces) != N_PROVINCES:
        errors.append(f"Expected {N_PROVINCES} provinces, found {len(provinces)}.")
    if provinces["province"].duplicated().any():
        errors.append(f"Province names repeated: {sorted(provinces.loc[provinces['province'].duplicated(), 'province'])}")
    codes = set(provinces["plate_code"].astype(int))
    expected_codes = set(range(1, N_PROVINCES + 1))
    if codes != expected_codes or provinces["plate_code"].duplicated().any():
        errors.append(
            f"Plate codes are not exactly 1-{N_PROVINCES}. "
            f"Missing: {sorted(expected_codes - codes)}, unexpected: {sorted(codes - expected_codes)}, "
            f"duplicated: {sorted(provinces.loc[provinces['plate_code'].duplicated(), 'plate_code'])}"
        )

    # Complete panel: every unit has every year
    years = sorted(tidy["year"].unique())
    per_unit = tidy.groupby("province")["year"].nunique()
    incomplete = per_unit[per_unit != len(years)]
    if not incomplete.empty:
        errors.append(f"Units missing some years ({len(years)} expected): {incomplete.to_dict()}")

    # No missing or non-positive values
    for col in ["gdp_pc_tl", "gdp_pc_usd", "gdp_pc_rel_tr"]:
        bad = tidy[tidy[col].isna() | (tidy[col] <= 0)]
        if not bad.empty:
            errors.append(
                f"{len(bad)} missing or non-positive values in {col}, e.g.:\n"
                f"{bad[['province', 'year', col]].head().to_string(index=False)}"
            )

    # No duplicate province-year rows
    dups = tidy.duplicated(["province", "year"]).sum()
    if dups:
        errors.append(f"{dups} duplicate province-year rows.")

    if errors:
        raise ValidationError("Validation failed:\n- " + "\n- ".join(errors))


# --- Step 4: summary ---------------------------------------------------------------

def print_summary(tidy: pd.DataFrame) -> None:
    latest = tidy["year"].max()
    ranked = (
        tidy[(tidy["year"] == latest) & (tidy["plate_code"] != NATIONAL_CODE)]
        .sort_values("gdp_pc_rel_tr", ascending=False)
        [["province", "plate_code", "gdp_pc_rel_tr"]]
    )
    print(f"Wrote {OUT_FILE.relative_to(ROOT)}")
    print(f"Years: {tidy['year'].min()}–{latest}   Rows: {len(tidy)} "
          f"({tidy['province'].nunique()} units × {tidy['year'].nunique()} years)")
    print(f"\nTop 5 provinces in {latest} (Türkiye = 100):")
    print(ranked.head(5).to_string(index=False))
    print(f"\nBottom 5 provinces in {latest} (Türkiye = 100):")
    print(ranked.tail(5).to_string(index=False))


# --- Main ----------------------------------------------------------------------------

def main() -> int:
    if not RAW_FILE.exists():
        print(f"ERROR: raw file not found: {RAW_FILE}", file=sys.stderr)
        return 1
    # header=None: read the sheet as a plain grid, we find the structure ourselves.
    # dtype=object: keep cells as they are (no guessing of types by pandas).
    # TÜİK still exports the old binary .xls format, which only xlrd can read.
    # pandas 3.x warns that its xlrd engine is deprecated; we silence just that
    # warning. (Future option: engine="calamine" via the python-calamine package.)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*xlrd engine is deprecated.*")
        raw = pd.read_excel(RAW_FILE, header=None, dtype=object, engine="xlrd")
    try:
        tidy = build_tidy_table(raw)
        validate(tidy)
    except ValidationError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    tidy.to_csv(OUT_FILE, index=False, encoding="utf-8")
    print_summary(tidy)
    return 0


if __name__ == "__main__":
    sys.exit(main())
