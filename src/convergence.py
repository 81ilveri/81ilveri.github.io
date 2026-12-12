"""Sigma and beta convergence of provincial GDP per capita (no Streamlit code here).

Variable: y = province GDP per capita relative to Türkiye (= 100), as either
    nominal: gdp_pc_rel_tr       (current prices)
    real:    gdp_pc_real_rel_tr  (chained volume, 2009 prices; see build_real_gdp.py)
Dividing by the national value in the same year removes national inflation and
growth. The nominal index still moves when a province's prices rise faster or
slower than Türkiye's; the real index does not, so comparing them shows how much
of the pattern comes from relative prices.

Sigma convergence: is the spread across provinces shrinking over time?
    sd_log = standard deviation of ln(y) across the 81 provinces, per year
    cv     = standard deviation of y / mean of y (coefficient of variation)

Beta convergence: did provinces that started lower grow faster?
    g_i = (ln y_i,end - ln y_i,start) / T          average annual (log) growth
    g_i = a + beta * ln(y_i,start / 100) + e_i      OLS, robust (HC3) errors
    beta < 0  -> poorer provinces caught up (convergence)
    lambda = -ln(1 + beta * T) / T                  implied convergence speed

Population: per-capita index = GDP share / population share, so for the same
regressor ln(y_start):  beta(per capita) = beta(GDP share) - beta(population share).
beta(population share) > 0 means richer provinces gained population share, which
on its own makes per-capita incomes converge. Population shares move with both
migration and birth rates; these data cannot separate the two.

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
DATA_FILE = ROOT / "data" / "clean" / "gdp_real_per_capita.csv"   # nominal + real + population
SECTOR_FILE = ROOT / "data" / "clean" / "sector_shares.csv"
PERIOD_BREAKS = [2014, 2022]   # sub-periods: first-2014, 2014-2022, 2022-last

SERIES = {"nominal": "gdp_pc_rel_tr", "real": "gdp_pc_real_rel_tr"}
NOMINAL = SERIES["nominal"]

# Agriculture check: (start, end, year of the agriculture share = year before start)
AGRICULTURE_PERIODS = [(2022, 2025, 2021), (2014, 2022, 2013)]


def load_provinces(path: Path = DATA_FILE) -> pd.DataFrame:
    """The cleaned data without the national row (plate_code 'TR')."""
    df = pd.read_csv(path, dtype={"plate_code": str})
    return df[df["plate_code"] != "TR"].reset_index(drop=True)


def data_gaps(total_path: Path = ROOT / "data" / "clean" / "gdp_total.csv",
              real_path: Path = DATA_FILE) -> dict[str, float]:
    """Largest relative gaps between the 81 provinces' sum and the Türkiye figure.

    chain: chained-volume GDP (not additive by construction)
    population: derived population (should add up, up to rounding)
    """
    gaps = {}
    for key, path, column in (("chain", total_path, "gdp_chained_thousand_tl"),
                              ("population", real_path, "population")):
        d = pd.read_csv(path, dtype={"plate_code": str})
        national = d[d["plate_code"] == "TR"].set_index("year")[column]
        provinces = d[d["plate_code"] != "TR"].groupby("year")[column].sum()
        gaps[key] = float((provinces / national - 1).abs().max())
    return gaps


def periods(df: pd.DataFrame) -> list[tuple[int, int]]:
    """Full period plus the sub-periods between PERIOD_BREAKS."""
    first, last = int(df["year"].min()), int(df["year"].max())
    edges = [first, *PERIOD_BREAKS, last]
    return [(first, last), *zip(edges[:-1], edges[1:])]


# --- Sigma convergence ------------------------------------------------------------

def sigma_convergence(df: pd.DataFrame, column: str = NOMINAL) -> pd.DataFrame:
    """One row per year: sd of ln(y) and coefficient of variation of y.

    Both use the sample standard deviation (ddof=1, pandas' default).
    """
    by_year = df.groupby("year")[column]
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


def beta_convergence(df: pd.DataFrame, start: int, end: int, column: str = NOMINAL) -> BetaResult:
    wide = df.pivot(index=["province", "plate_code"], columns="year", values=column)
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


def all_beta_results(df: pd.DataFrame, column: str = NOMINAL) -> list[BetaResult]:
    return [beta_convergence(df, s, e, column) for s, e in periods(df)]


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


def agriculture_check(df: pd.DataFrame, agri: pd.DataFrame, start: int, end: int,
                      share_year: int, column: str = NOMINAL) -> AgricultureCheck:
    points = beta_convergence(df, start, end, column).points  # growth and log_start per province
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


# --- Population: did people move toward richer provinces? ---------------------------

@dataclass
class PopulationResult:
    start: int
    end: int
    beta_pop: Coefficient      # population-share growth on ln(start index)
    r2: float
    beta_pc: float             # per-capita beta (same regressor)
    beta_gdp: float            # GDP-share beta = beta_pc + beta_pop

    @property
    def migration_part(self) -> float:
        """Share of the per-capita catch-up that comes from population shifts (if beta_pc < 0)."""
        return -self.beta_pop.estimate / self.beta_pc if self.beta_pc < 0 else float("nan")


def population_check(df: pd.DataFrame, start: int, end: int, column: str = NOMINAL) -> PopulationResult:
    """Average annual growth of each province's population share on ln(start index / 100).

    Population share = province population / sum over the 81 provinces in that year.
    """
    share = df["population"] / df.groupby("year")["population"].transform("sum")
    wide = df.assign(pop_share=share).pivot(index="plate_code", columns="year", values="pop_share")
    beta = beta_convergence(df, start, end, column)
    points = beta.points.set_index("plate_code")
    growth_pop = (np.log(wide[end]) - np.log(wide[start])) / (end - start)
    coefs, r2, _ = _ols_hc3(growth_pop.reindex(points.index), points[["log_start"]])
    b_pop = coefs["log_start"]
    return PopulationResult(start, end, b_pop, r2, beta.beta, beta.beta + b_pop.estimate)


def all_population_checks(df: pd.DataFrame, column: str = NOMINAL) -> list[PopulationResult]:
    return [population_check(df, s, e, column) for s, e in periods(df)]


# --- Terminal summary -------------------------------------------------------------

def main() -> None:
    df = load_provinces()
    print("Convergence of GDP per capita across 81 provinces (unweighted), Türkiye = 100")
    print("nominal = current prices; real = chained volume (2009 prices)\n")

    print("Sigma: sd of ln(index)")
    sig = {name: sigma_convergence(df, col).set_index("year") for name, col in SERIES.items()}
    for name, s in sig.items():
        assert (s["n"] == 81).all(), "expected 81 provinces in every year"
    marks = [int(df["year"].min()), *PERIOD_BREAKS, int(df["year"].max())]
    print("  " + f"{'':9}" + "".join(f"{y:>9}" for y in marks) + f"{'change':>10}")
    for name, s in sig.items():
        vals = [s.loc[y, "sd_log"] for y in marks]
        print(f"  {name:9}" + "".join(f"{v:9.3f}" for v in vals) + f"{(vals[-1] / vals[0] - 1) * 100:+9.1f}%")

    print("\nBeta: growth of ln(index) per year on ln(start index / 100), OLS, HC3 errors")
    print(f"  {'period':<11}{'':3}{'nominal beta':>14} {'p':>7} {'lambda':>7}   {'real beta':>11} {'p':>7} {'lambda':>7}")
    nom, real = all_beta_results(df, SERIES["nominal"]), all_beta_results(df, SERIES["real"])
    for n, r in zip(nom, real):
        print(f"  {n.start}-{n.end}{'':3}{n.beta:+14.4f} {n.p_value:7.3f} {n.lam * 100:6.2f}%   "
              f"{r.beta:+11.4f} {r.p_value:7.3f} {r.lam * 100:6.2f}%")
    print("  beta < 0: provinces that started lower grew faster. lambda: gap closed per year.")

    print("\nPopulation: growth of population share on ln(start real index / 100), HC3 errors")
    print("  beta(per capita) = beta(GDP share) - beta(population share)")
    print(f"  {'period':<11}{'beta pop':>10} {'p':>7} {'R2':>5}  {'beta pc':>9} {'beta GDP':>9}  population part")
    for pr in all_population_checks(df, SERIES["real"]):
        part = f"{pr.migration_part:6.0%}" if pr.migration_part == pr.migration_part else "   n/a"
        print(f"  {pr.start}-{pr.end} {pr.beta_pop.estimate:+10.4f} {pr.beta_pop.p_value:7.3f} {pr.r2:5.2f}  "
              f"{pr.beta_pc:+9.4f} {pr.beta_gdp:+9.4f}  {part}")
    print("  beta pop > 0: richer provinces gained population share (migration and birth rates; not separable here).")

    print("\nAgriculture check (nominal series): growth on ln(start index) and agriculture share")
    print("  agri coefficient per 10 percentage points, in % growth per year")
    for check in all_agriculture_checks(df, load_agriculture_share()):
        print(f"  {check.start}-{check.end} (agriculture share in {check.share_year})")
        for m in check.models:
            parts = []
            if "log_start" in m.coefs:
                c = m.coefs["log_start"]
                parts.append(f"ln start {c.estimate:+.4f} p={c.p_value:.3f}")
            if "agri_share" in m.coefs:
                c = m.coefs["agri_share"]
                parts.append(f"agri {c.estimate * 1000:+.2f}%/yr p={c.p_value:.3f}")
            print(f"    ({m.name}) " + "; ".join(parts) + f"; R2={m.r2:.2f}")


if __name__ == "__main__":
    main()
