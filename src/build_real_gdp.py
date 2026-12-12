"""Derive population and real GDP per capita from the cleaned TÜİK files.

Inputs : data/clean/gdp_per_capita.csv  (clean_gdp.py)
         data/clean/gdp_total.csv       (clean_gdp_volume.py)
Output : data/clean/gdp_real_per_capita.csv
         province, plate_code, year, population, gdp_pc_real_tl,
         gdp_pc_real_rel_tr, gdp_pc_rel_tr

Steps
    population          = total GDP at current prices / GDP per capita at current prices
                          (both published by TÜİK, so this recovers the population
                          TÜİK itself used; it is not an official population series)
    gdp_pc_real_tl      = chained-volume GDP / population   (TL at 2009 prices)
    gdp_pc_real_rel_tr  = province value / Türkiye value in the same year × 100
    gdp_pc_rel_tr       = the nominal index from gdp_per_capita.csv, for comparison

In 2009 (the reference year) chained volume equals current prices, so the real and
nominal indices are equal that year; afterwards they differ by how much each
province's prices (GDP deflator) rose compared with Türkiye's.

Run from the project root:
    python src/build_real_gdp.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PER_CAPITA_FILE = ROOT / "data" / "clean" / "gdp_per_capita.csv"
TOTAL_FILE = ROOT / "data" / "clean" / "gdp_total.csv"
OUT_FILE = ROOT / "data" / "clean" / "gdp_real_per_capita.csv"

NATIONAL_CODE = "TR"
REFERENCE_YEAR = 2009
MAX_POPULATION_GAP = 0.001     # 81 provinces vs Türkiye, relative (0.1%)
MAX_REFERENCE_DIFF = 0.05      # real vs nominal index in 2009 (rounding of the 2-decimal index)


class ValidationError(Exception):
    pass


def build() -> tuple[pd.DataFrame, pd.Series]:
    pc = pd.read_csv(PER_CAPITA_FILE, dtype={"plate_code": str})
    total = pd.read_csv(TOTAL_FILE, dtype={"plate_code": str})
    df = pc.merge(total.drop(columns="province"), on=["plate_code", "year"], how="outer",
                  indicator=True, validate="one_to_one")
    if (df["_merge"] != "both").any():
        missing = df.loc[df["_merge"] != "both", ["plate_code", "year", "_merge"]]
        raise ValidationError(f"Per-capita and total GDP files do not cover the same units/years:\n{missing.head()}")

    df["population"] = df["gdp_current_thousand_tl"] * 1000 / df["gdp_pc_tl"]
    df["gdp_pc_real_tl"] = df["gdp_chained_thousand_tl"] * 1000 / df["population"]

    national = df.loc[df["plate_code"] == NATIONAL_CODE].set_index("year")["gdp_pc_real_tl"]
    df["gdp_pc_real_rel_tr"] = (df["gdp_pc_real_tl"] / df["year"].map(national) * 100).round(2)

    # Check: the 81 provinces' populations add up to Türkiye's
    provinces = df["plate_code"] != NATIONAL_CODE
    pop_sum = df[provinces].groupby("year")["population"].sum()
    pop_tr = df[~provinces].set_index("year")["population"]
    gap = pop_sum / pop_tr - 1
    return df, gap


def validate(df: pd.DataFrame, gap: pd.Series) -> None:
    errors = []
    if gap.abs().max() > MAX_POPULATION_GAP:
        errors.append(f"81 provinces' population differs from Türkiye's by up to {gap.abs().max():.3%}.")
    if (df["population"] <= 0).any() or df["population"].isna().any():
        errors.append("Missing or non-positive population.")
    if df["gdp_pc_real_rel_tr"].isna().any() or (df["gdp_pc_real_rel_tr"] <= 0).any():
        errors.append("Missing or non-positive real index.")
    ref = df[df["year"] == REFERENCE_YEAR]
    diff = (ref["gdp_pc_real_rel_tr"] - ref["gdp_pc_rel_tr"]).abs().max()
    if diff > MAX_REFERENCE_DIFF:
        errors.append(f"Real and nominal index should match in {REFERENCE_YEAR}; max difference {diff:.3f}.")
    if errors:
        raise ValidationError("Validation failed:\n- " + "\n- ".join(errors))


def main() -> int:
    try:
        df, gap = build()
        validate(df, gap)
    except ValidationError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    out = df[["province", "plate_code", "year", "population", "gdp_pc_real_tl",
              "gdp_pc_real_rel_tr", "gdp_pc_rel_tr"]].copy()
    out["population"] = out["population"].round().astype("int64")
    out["gdp_pc_real_tl"] = out["gdp_pc_real_tl"].round().astype("int64")
    out.to_csv(OUT_FILE, index=False, encoding="utf-8")

    tr = df[df["plate_code"] == NATIONAL_CODE].set_index("year")["population"]
    worst = gap.abs().idxmax()
    print(f"Wrote {OUT_FILE.relative_to(ROOT)} ({len(out)} rows)")
    print(f"Population (derived): Türkiye {tr.iloc[0] / 1e6:.2f} m in {tr.index[0]} -> "
          f"{tr.iloc[-1] / 1e6:.2f} m in {tr.index[-1]}")
    print(f"81 provinces vs Türkiye: largest gap {gap[worst]:+.4%} in {worst} "
          f"({gap[worst] * tr[worst]:+,.0f} people)")
    ref = df[df["year"] == REFERENCE_YEAR]
    print(f"Real = nominal index in {REFERENCE_YEAR}: max difference "
          f"{(ref['gdp_pc_real_rel_tr'] - ref['gdp_pc_rel_tr']).abs().max():.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
