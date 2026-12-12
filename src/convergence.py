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
SECTOR_FILE = ROOT / "data" / "clean" / "sector_shares.csv"
SPLIT_YEAR = 2014  # sub-periods: first year-2014 and 2014-last year

# Agriculture check: (start, end, year of the agriculture share = year before start)
AGRICULTURE_PERIODS = [(2022, 2025, 2021), (2014, 2022, 2013)]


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


# --- Is it a price effect? Agriculture check (preliminary) --------------------------
# Question: the 2022-2025 catch-up could come from agricultural provinces, whose
# nominal GDP rises when farm prices rise (a price effect, not real convergence).
# Test: does the agriculture share before the period predict growth, and does it
# take over the role of the starting index (ln y_start)?
#   (a) g = a + b1 * ln(y_start / 100)
#   (b) g = a + b2 * agri_share
#   (c) g = a + b1 * ln(y_start / 100) + b2 * agri_share
# If (c) keeps b1 negative and significant while b2 is small, agriculture does
# not explain the catch-up. All OLS with HC3 robust standard errors.

def load_agriculture_share(path: Path = SECTOR_FILE) -> pd.DataFrame:
    """Agriculture (sector A) share of GDP in %, provinces only: plate_code, year, agri_share."""
    sec = pd.read_csv(path, dtype={"plate_code": str})
    agri = sec[(sec["sector_code"] == "A") & (sec["plate_code"] != "TR")]
    return agri[["plate_code", "year", "share"]].rename(columns={"share": "agri_share"})


def national_agriculture_share(path: Path = SECTOR_FILE) -> pd.Series:
    """Türkiye's agriculture share of GDP (%) by year."""
    sec = pd.read_csv(path, dtype={"plate_code": str})
    national = sec[(sec["sector_code"] == "A") & (sec["plate_code"] == "TR")]
    return national.set_index("year")["share"]


@dataclass
class Coefficient:
    estimate: float
    ci_low: float
    ci_high: float
    p_value: float


@dataclass
class ModelResult:
    name: str                          # "a", "b" or "c"
    coefs: dict[str, Coefficient]      # "log_start" and/or "agri_share"
    r2: float
    n: int


@dataclass
class AgricultureCheck:
    start: int
    end: int
    share_year: int
    models: list[ModelResult]


def _ols_hc3(y: pd.Series, X: pd.DataFrame) -> tuple[dict[str, Coefficient], float, int]:
    model = sm.OLS(y, sm.add_constant(X)).fit(cov_type="HC3")
    ci = model.conf_int(alpha=0.05)
    coefs = {
        name: Coefficient(float(model.params[name]), float(ci.loc[name, 0]),
                          float(ci.loc[name, 1]), float(model.pvalues[name]))
        for name in X.columns
    }
    return coefs, float(model.rsquared), int(model.nobs)


def agriculture_check(df: pd.DataFrame, agri: pd.DataFrame,
                      start: int, end: int, share_year: int) -> AgricultureCheck:
    points = beta_convergence(df, start, end).points        # growth and log_start per province
    shares = agri[agri["year"] == share_year].set_index("plate_code")["agri_share"]
    points = points.assign(agri_share=points["plate_code"].map(shares))
    if points["agri_share"].isna().any():
        raise ValueError(f"Missing agriculture share in {share_year} for some provinces.")

    specs = {"a": ["log_start"], "b": ["agri_share"], "c": ["log_start", "agri_share"]}
    models = []
    for name, cols in specs.items():
        coefs, r2, n = _ols_hc3(points["growth"], points[cols])
        models.append(ModelResult(name, coefs, r2, n))
    return AgricultureCheck(start, end, share_year, models)


def all_agriculture_checks(df: pd.DataFrame, agri: pd.DataFrame) -> list[AgricultureCheck]:
    return [agriculture_check(df, agri, s, e, sy) for s, e, sy in AGRICULTURE_PERIODS]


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

    print("\nIs it a price effect? Growth of ln(index) per year (OLS, HC3 errors)")
    print("  ln start = ln(start index / 100); agri = agriculture share of GDP (%) the year before")
    print("  agri coefficient shown per 10 percentage points, in % growth per year")
    for check in all_agriculture_checks(df, load_agriculture_share()):
        print(f"\n  {check.start}-{check.end} (agriculture share in {check.share_year})")
        for m in check.models:
            parts = []
            if "log_start" in m.coefs:
                c = m.coefs["log_start"]
                parts.append(f"ln start {c.estimate:+.4f} [{c.ci_low:+.4f}, {c.ci_high:+.4f}] p={c.p_value:.3f}")
            if "agri_share" in m.coefs:
                c = m.coefs["agri_share"]
                k = 10 * 100   # per 10 pp, in % per year
                parts.append(f"agri {c.estimate * k:+.2f}%/yr per 10pp "
                             f"[{c.ci_low * k:+.2f}, {c.ci_high * k:+.2f}] p={c.p_value:.3f}")
            print(f"    ({m.name}) " + "; ".join(parts) + f"; R2={m.r2:.2f}")


if __name__ == "__main__":
    main()
