"""Sigma and beta convergence of provincial GDP per capita (no Streamlit code here).

Variable: y = gdp_pc_rel_tr, province GDP per capita relative to Türkiye (= 100).
Dividing by the national value in the same year removes inflation and national
growth, so only the provinces' position relative to each other is left.

Sigma convergence: is the spread across provinces shrinking over time?
    sd_log = standard deviation of ln(y) across the 81 provinces, per year
    cv     = standard deviation of y / mean of y (coefficient of variation)

Beta convergence: did provinces that started lower grow faster?
    g_i = (ln y_i,end - ln y_i,start) / T          average annual (log) growth
    g_i = a + beta * ln(y_i,start / 100) + e_i      OLS, robust (HC3) errors
    beta < 0  -> poorer provinces caught up (convergence)
    lambda = -ln(1 + beta * T) / T                  implied convergence speed

All provinces count equally (no population weights). The results describe
patterns in the data, not their causes.

Run from the project root for a summary:
    python -m src.convergence
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "clean" / "gdp_per_capita.csv"
SPLIT_YEAR = 2014  # sub-periods: first year-2014 and 2014-last year


def load_provinces(path: Path = DATA_FILE) -> pd.DataFrame:
    """The cleaned data without the national row (plate_code 'TR')."""
    df = pd.read_csv(path, dtype={"plate_code": str})
    return df[df["plate_code"] != "TR"].reset_index(drop=True)


def periods(df: pd.DataFrame) -> list[tuple[int, int]]:
    """Full period plus the two sub-periods split at SPLIT_YEAR."""
    first, last = int(df["year"].min()), int(df["year"].max())
    return [(first, last), (first, SPLIT_YEAR), (SPLIT_YEAR, last)]


# --- Sigma convergence ------------------------------------------------------------

def sigma_convergence(df: pd.DataFrame) -> pd.DataFrame:
    """One row per year: sd of ln(y) and coefficient of variation of y.

    Both use the sample standard deviation (ddof=1, pandas' default).
    """
    by_year = df.groupby("year")["gdp_pc_rel_tr"]
    return pd.DataFrame({
        "sd_log": by_year.apply(lambda y: np.log(y).std()),
        "cv": by_year.std() / by_year.mean(),
        "n": by_year.size(),
    }).reset_index()


# --- Beta convergence -------------------------------------------------------------

@dataclass
class BetaResult:
    start: int
    end: int
    n: int
    beta: float
    ci_low: float           # 95% confidence interval for beta (robust)
    ci_high: float
    p_value: float
    r2: float
    intercept: float
    lam: float              # implied convergence speed per year (NaN if undefined)
    points: pd.DataFrame    # one row per province, for the scatter plot

    @property
    def years(self) -> int:
        return self.end - self.start


def beta_convergence(df: pd.DataFrame, start: int, end: int) -> BetaResult:
    wide = df.pivot(index=["province", "plate_code"], columns="year", values="gdp_pc_rel_tr")
    points = pd.DataFrame({"rel_start": wide[start], "rel_end": wide[end]}).reset_index()
    T = end - start

    points["log_start"] = np.log(points["rel_start"] / 100)  # 0 = national average
    points["growth"] = (np.log(points["rel_end"]) - np.log(points["rel_start"])) / T

    X = sm.add_constant(points["log_start"])
    # HC3: heteroskedasticity-robust standard errors, well suited to small samples (n = 81).
    model = sm.OLS(points["growth"], X).fit(cov_type="HC3")
    beta = model.params["log_start"]
    ci_low, ci_high = model.conf_int(alpha=0.05).loc["log_start"]

    # lambda is only defined when 1 + beta*T > 0 (beta not too negative).
    lam = -np.log(1 + beta * T) / T if 1 + beta * T > 0 else float("nan")

    return BetaResult(
        start=start, end=end, n=int(model.nobs),
        beta=float(beta), ci_low=float(ci_low), ci_high=float(ci_high),
        p_value=float(model.pvalues["log_start"]), r2=float(model.rsquared),
        intercept=float(model.params["const"]), lam=float(lam), points=points,
    )


def all_beta_results(df: pd.DataFrame) -> list[BetaResult]:
    return [beta_convergence(df, s, e) for s, e in periods(df)]


# --- Terminal summary -------------------------------------------------------------

def main() -> None:
    df = load_provinces()
    sigma = sigma_convergence(df)
    assert (sigma["n"] == 81).all(), "expected 81 provinces in every year"

    first, last = sigma.iloc[0], sigma.iloc[-1]
    low = sigma.loc[sigma["sd_log"].idxmin()]
    print("Sigma convergence (81 provinces, unweighted)")
    print(f"  sd of ln(index): {first.sd_log:.3f} in {first.year:.0f} -> {last.sd_log:.3f} in {last.year:.0f} "
          f"({(last.sd_log / first.sd_log - 1) * 100:+.1f}%), lowest {low.sd_log:.3f} in {low.year:.0f}")
    print(f"  coeff. of variation: {first.cv:.3f} -> {last.cv:.3f} "
          f"({(last.cv / first.cv - 1) * 100:+.1f}%)")

    print("\nBeta convergence: growth of ln(index) per year on ln(start index / 100), OLS, HC3 errors")
    print(f"  {'period':<11} {'beta':>8} {'95% CI':>20} {'p':>8} {'R2':>6} {'lambda':>8} {'n':>4}")
    for r in all_beta_results(df):
        print(f"  {r.start}-{r.end}  {r.beta:8.4f}  [{r.ci_low:8.4f}, {r.ci_high:8.4f}] "
              f"{r.p_value:8.4f} {r.r2:6.3f} {r.lam * 100:7.2f}% {r.n:4d}")
    print("\nbeta < 0: provinces that started lower grew faster relative to Türkiye.")
    print("lambda: share of the gap to the common path closed per year.")


if __name__ == "__main__":
    main()
