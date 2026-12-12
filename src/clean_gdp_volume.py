"""Clean TÜİK provincial total GDP (levels) and GDP volume index into tidy CSVs.

Inputs (TÜİK MEDAS pivot exports, Bölgesel Hesaplar, 2009 base):
    data/raw/tuik_gdp_total_2004_2025.xls         thousand TL; current prices and
                                                   chained volume; items B1G, B1GQ, D21X31
    data/raw/tuik_gdp_volume_index_2004_2025.xls  chained volume index, 2009 = 100
Outputs (only B1GQ = GDP is kept):
    data/clean/gdp_total.csv         province, plate_code, year, gdp_current_thousand_tl,
                                     gdp_chained_thousand_tl
    data/clean/gdp_volume_index.csv  province, plate_code, year, gdp_volume_index

Items: B1G = gross value added, D21X31 = taxes less subsidies on products,
B1GQ = GDP = B1G + D21X31 (exactly so at current prices).

Chained-volume figures are NOT additive: the 81 provinces do not sum exactly to
Türkiye, and B1G + D21X31 is not exactly B1GQ. This is how chain-linking works,
so those gaps are reported, not treated as errors. The checks that must hold
(identities at current prices, 2009 reference year, index = level / 2009 level)
stop the script if they fail.

Run from the project root:
    python src/clean_gdp_volume.py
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
LEVELS_FILE = ROOT / "data" / "raw" / "tuik_gdp_total_2004_2025.xls"
INDEX_FILE = ROOT / "data" / "raw" / "tuik_gdp_volume_index_2004_2025.xls"
OUT_TOTAL = ROOT / "data" / "clean" / "gdp_total.csv"
OUT_INDEX = ROOT / "data" / "clean" / "gdp_volume_index.csv"

# "Bin TL ve Cari Fiyatlarla ve B1GQ. (Gayrisafi Yurtiçi Hasıla (Gsyh))"
# "Zincirlenmiş Hacim ve B1GQ. (...)"  (index file: no unit prefix)
BLOCK_PATTERN = re.compile(
    r"^(?:Bin TL ve )?(?P<price>Cari Fiyatlarla|Zincirlenmiş Hacim) ve (?P<item>[A-Z0-9]+)\."
)
PRICE_KEYS = {"Cari Fiyatlarla": "current", "Zincirlenmiş Hacim": "chained"}
ITEMS = {"B1G", "B1GQ", "D21X31"}
REFERENCE_YEAR = 2009

# Tolerances (the published numbers are rounded)
TOL_IDENTITY_THOUSAND_TL = 2        # B1G + D21X31 = B1GQ at current prices (integers)
TOL_SUM_CURRENT = 1e-6              # 81 provinces vs Türkiye, relative, current prices
TOL_REFERENCE_YEAR = 1e-6           # chained = current in 2009, relative
TOL_INDEX = 0.06                    # index has one decimal


def read_raw(path: Path) -> pd.DataFrame:
    with warnings.catch_warnings():  # xlrd is the only reader for old .xls (see clean_gdp.py)
        warnings.filterwarnings("ignore", message=".*xlrd engine is deprecated.*")
        return pd.read_excel(path, header=None, dtype=object, engine="xlrd")


def to_long(raw: pd.DataFrame, value_name: str) -> pd.DataFrame:
    """Wide pivot -> province, plate_code, year, price, item, <value_name>."""
    header_row = find_header_row(raw)
    year_col = find_year_column(raw)

    blocks = []  # (row, price, item)
    for r in range(raw.shape[0]):
        for c in range(raw.shape[1]):
            m = BLOCK_PATTERN.match(clean_text(raw.iat[r, c]))
            if m:
                blocks.append((r, PRICE_KEYS[m["price"]], m["item"]))
    if not blocks:
        raise ValidationError("No blocks like 'Cari Fiyatlarla ve B1GQ.' found.")

    unit_cols = {}
    for c in range(raw.shape[1]):
        m = UNIT_PATTERN.match(clean_text(raw.iat[header_row, c]))
        if m:
            unit_cols[c] = (m["name"].strip(), m["code"])

    records = []
    for i, (start, price, item) in enumerate(blocks):
        end = blocks[i + 1][0] if i + 1 < len(blocks) else raw.shape[0]
        for r in range(start, end):
            year = as_year(raw.iat[r, year_col])
            if year is None:
                continue
            for c, (province, plate) in unit_cols.items():
                records.append({"province": province, "plate_code": plate, "year": year,
                                "price": price, "item": item, value_name: raw.iat[r, c]})
    long = pd.DataFrame(records)
    long[value_name] = pd.to_numeric(long[value_name], errors="coerce")
    return long


def check_panel(long: pd.DataFrame, value_name: str, expected_blocks: set, name: str) -> list[str]:
    """Units, plate codes, blocks, completeness, missing values, duplicates."""
    errors = []
    units = long[["province", "plate_code"]].drop_duplicates()
    provinces = units[units["plate_code"] != NATIONAL_CODE]
    codes = set(pd.to_numeric(provinces["plate_code"]).astype(int))
    if (units["plate_code"] == NATIONAL_CODE).sum() != 1:
        errors.append(f"{name}: expected one national unit 'TR'.")
    if len(provinces) != N_PROVINCES or codes != set(range(1, N_PROVINCES + 1)):
        errors.append(f"{name}: expected {N_PROVINCES} provinces with plate codes 1-81, found {len(provinces)}.")
    blocks = set(map(tuple, long[["price", "item"]].drop_duplicates().values))
    if blocks != expected_blocks:
        errors.append(f"{name}: blocks differ. Missing: {sorted(expected_blocks - blocks)}, "
                      f"new: {sorted(blocks - expected_blocks)}.")
    keys = ["plate_code", "year", "price", "item"]
    if long.duplicated(keys).any():
        errors.append(f"{name}: {long.duplicated(keys).sum()} duplicate rows.")
    expected_rows = len(units) * len(blocks) * long["year"].nunique()
    if len(long) != expected_rows:
        errors.append(f"{name}: expected {expected_rows} rows, found {len(long)} (some years missing).")
    if long[value_name].isna().any():
        errors.append(f"{name}: {long[value_name].isna().sum()} missing or non-numeric values.")
    gdp = long[long["item"] == "B1GQ"]
    if (gdp[value_name] <= 0).any():
        errors.append(f"{name}: non-positive GDP (B1GQ) values.")
    return errors


def main() -> int:
    for path in (LEVELS_FILE, INDEX_FILE):
        if not path.exists():
            print(f"ERROR: raw file not found: {path}", file=sys.stderr)
            return 1
    try:
        levels = to_long(read_raw(LEVELS_FILE), "value")
        index = to_long(read_raw(INDEX_FILE), "value")

        errors = check_panel(levels, "value", {(p, i) for p in PRICE_KEYS.values() for i in ITEMS}, "levels")
        errors += check_panel(index, "value", {("chained", i) for i in ITEMS}, "index")
        if errors:
            raise ValidationError("Validation failed:\n- " + "\n- ".join(errors))

        wide = levels.pivot_table(index=["plate_code", "year"], columns=["price", "item"], values="value")
        cur, ch = wide["current"], wide["chained"]
        provinces = wide.index.get_level_values("plate_code") != NATIONAL_CODE
        national = ~provinces

        # 1) Identity at current prices: GVA + net taxes = GDP
        gap = (cur["B1G"] + cur["D21X31"] - cur["B1GQ"]).abs().max()
        if gap > TOL_IDENTITY_THOUSAND_TL:
            errors.append(f"B1G + D21X31 differs from B1GQ at current prices by up to {gap:.0f} thousand TL.")
        # 2) Additivity at current prices: 81 provinces = Türkiye
        sum_cur = cur.loc[provinces, "B1GQ"].groupby("year").sum()
        tr_cur = cur.loc[national, "B1GQ"].droplevel("plate_code")
        rel_cur = (sum_cur / tr_cur - 1).abs().max()
        if rel_cur > TOL_SUM_CURRENT:
            errors.append(f"81 provinces do not sum to Türkiye at current prices (max gap {rel_cur:.2e}).")
        # 3) Reference year: chained volume equals current prices in 2009
        ref = (ch.xs(REFERENCE_YEAR, level="year")["B1GQ"] / cur.xs(REFERENCE_YEAR, level="year")["B1GQ"] - 1).abs().max()
        if ref > TOL_REFERENCE_YEAR:
            errors.append(f"Chained volume differs from current prices in {REFERENCE_YEAR} (max {ref:.2e}).")
        # 4) The index file agrees with the chained levels (index = level / 2009 level * 100)
        idx = index[index["item"] == "B1GQ"].set_index(["plate_code", "year"])["value"]
        base = ch["B1GQ"].xs(REFERENCE_YEAR, level="year")
        implied = ch["B1GQ"] / base.reindex(ch.index.get_level_values("plate_code")).values * 100
        idx_gap = (idx.reindex(implied.index) - implied).abs().max()
        if idx_gap > TOL_INDEX:
            errors.append(f"Volume index differs from chained levels / {REFERENCE_YEAR} level by up to {idx_gap:.2f}.")
        if errors:
            raise ValidationError("Validation failed:\n- " + "\n- ".join(errors))
    except ValidationError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    # Not errors, but worth reporting: chained volumes are not additive.
    sum_ch = ch.loc[provinces, "B1GQ"].groupby("year").sum()
    tr_ch = ch.loc[national, "B1GQ"].droplevel("plate_code")
    nonadd = (sum_ch / tr_ch - 1) * 100
    comp = ((ch["B1G"] + ch["D21X31"]) / ch["B1GQ"] - 1).abs().max() * 100

    # Outputs: GDP (B1GQ) only
    names = levels[["province", "plate_code"]].drop_duplicates()
    total = (pd.DataFrame({"gdp_current_thousand_tl": cur["B1GQ"], "gdp_chained_thousand_tl": ch["B1GQ"]})
             .reset_index().merge(names, on="plate_code"))
    vol = idx.rename("gdp_volume_index").reset_index().merge(names, on="plate_code")
    order = lambda d: d.assign(_o=pd.to_numeric(d["plate_code"], errors="coerce").fillna(999)) \
        .sort_values(["_o", "year"]).drop(columns="_o")
    total = order(total)[["province", "plate_code", "year", "gdp_current_thousand_tl", "gdp_chained_thousand_tl"]]
    vol = order(vol)[["province", "plate_code", "year", "gdp_volume_index"]]
    total["gdp_current_thousand_tl"] = total["gdp_current_thousand_tl"].astype("int64")
    total["gdp_chained_thousand_tl"] = total["gdp_chained_thousand_tl"].astype("int64")
    OUT_TOTAL.parent.mkdir(parents=True, exist_ok=True)
    total.to_csv(OUT_TOTAL, index=False, encoding="utf-8")
    vol.to_csv(OUT_INDEX, index=False, encoding="utf-8")

    years = sorted(total["year"].unique())
    print(f"Wrote {OUT_TOTAL.relative_to(ROOT)} and {OUT_INDEX.relative_to(ROOT)}")
    print(f"Years: {years[0]}–{years[-1]}   Rows: {len(total)} each "
          f"({total['plate_code'].nunique()} units × {len(years)} years), GDP (B1GQ) only")
    print("Checks passed: B1G + D21X31 = B1GQ at current prices; 81 provinces = Türkiye at current "
          f"prices; chained = current in {REFERENCE_YEAR}; index file = chained levels / {REFERENCE_YEAR} × 100 "
          f"(max diff {idx_gap:.3f}).")
    print("Chained volumes are not additive (expected, reported only):")
    print(f"  81 provinces vs Türkiye: {nonadd.min():+.3f}% to {nonadd.max():+.3f}% "
          f"(largest in {int(nonadd.abs().idxmax())}); B1G + D21X31 vs B1GQ: up to {comp:.2f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
