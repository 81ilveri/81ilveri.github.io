"""Page 2: convergence, nominal and real, population, and the price-effect check.

The analysis itself is in src/convergence.py; this file only lays out the page.
Sentences that describe results are picked from the numbers (p-values, signs),
so the text stays correct if the data are updated.
"""

import pandas as pd
import streamlit as st

from src.convergence import (
    SERIES,
    BetaResult,
    PopulationResult,
    all_beta_results,
    all_population_checks,
    data_gaps,
    load_provinces,
    sigma_convergence,
)
from src.convergence_figures import beta_figure, sigma_figure
from src.i18n import format_interval, format_number, format_p_value, format_percent, t

CHART_CONFIG = {"scrollZoom": False, "displaylogo": False}
ALPHA = 0.05                # significance level used to pick the reading sentences
RECENT = (2022, 2025)       # the period the price-effect section is about


# --- Cached computations (run once; reruns such as a language switch reuse them) -------

@st.cache_data
def compute() -> dict:
    df = load_provinces()
    return {
        "sigma": {name: sigma_convergence(df, col) for name, col in SERIES.items()},
        "beta": {name: all_beta_results(df, col) for name, col in SERIES.items()},
        "population": all_population_checks(df, SERIES["real"]),
        "gaps": data_gaps(),
    }


def period_label(r) -> str:
    return f"{r.start}–{r.end}"


def num(value: float, lang: str, decimals: int = 4) -> str:
    return format_number(value, lang, decimals)


# --- Page --------------------------------------------------------------------------------

def render(lang: str) -> None:
    res = compute()
    st.caption(t(lang, "conv_intro"))

    series = st.radio(
        t(lang, "series_label"),
        options=list(SERIES),                       # ["nominal", "real"]
        format_func=lambda s: t(lang, f"series_{s}"),
        horizontal=True,
        key="series",
    )
    st.caption(t(lang, "series_note"))

    sigma_section(res["sigma"][series], lang)
    beta_section(res["beta"][series], series, lang)
    nominal_real_section(res, lang)
    migration_section(res["population"], lang)
    price_effect_section(res, lang)

    st.info(f"**{t(lang, 'notes_heading')}**\n\n{t(lang, 'notes')}")


# --- Sigma and beta for the chosen series ------------------------------------------------

def sigma_section(sigma: pd.DataFrame, lang: str) -> None:
    st.subheader(t(lang, "sigma_heading"))
    st.markdown(t(lang, "sigma_explain"))
    first, last = sigma.iloc[0], sigma.iloc[-1]
    st.markdown(t(
        lang, "sigma_summary",
        start=int(first["year"]), end=int(last["year"]),
        sd_start=num(first["sd_log"], lang, 3), sd_end=num(last["sd_log"], lang, 3),
        change=format_percent(last["sd_log"] / first["sd_log"] - 1, lang, 1),
        cv_start=num(first["cv"], lang, 3), cv_end=num(last["cv"], lang, 3),
    ))
    st.plotly_chart(sigma_figure(sigma, lang), width="stretch", theme="streamlit", config=CHART_CONFIG)


def results_table(results: list[BetaResult], lang: str):
    rows = pd.DataFrame({
        t(lang, "col_period"): [period_label(r) for r in results],
        t(lang, "col_beta"): [num(r.beta, lang) for r in results],
        t(lang, "col_ci"): [format_interval(r.ci_low, r.ci_high, lang) for r in results],
        t(lang, "col_p"): [format_p_value(r.p_value, lang) for r in results],
        t(lang, "col_r2"): [num(r.r2, lang, 2) for r in results],
        t(lang, "col_lambda"): [format_percent(r.lam, lang, 2) for r in results],
        t(lang, "col_n"): [r.n for r in results],
    })
    return rows.style.set_properties(**{"text-align": "right"})


def beta_section(results: list[BetaResult], series: str, lang: str) -> None:
    st.subheader(t(lang, "beta_heading"))
    st.markdown(t(lang, "beta_explain"))
    chosen = st.radio(
        t(lang, "beta_period_label"),
        options=range(len(results)),
        format_func=lambda i: period_label(results[i]),
        horizontal=True,
        key="beta_period",
    )
    st.plotly_chart(beta_figure(results[chosen], lang, series), width="stretch",
                    theme="streamlit", config=CHART_CONFIG)
    st.markdown(f"**{t(lang, 'beta_table_heading')}**")
    st.dataframe(results_table(results, lang), hide_index=True, width="stretch")
    st.caption(t(lang, "beta_table_note"))


# --- Nominal vs real -----------------------------------------------------------------------

def compare_reading(nom: BetaResult, real: BetaResult, lang: str) -> str:
    """Sentence for one period, chosen from significance and size of the two slopes."""
    nom_sig = nom.p_value < ALPHA and nom.beta < 0
    real_sig = real.p_value < ALPHA and real.beta < 0
    values = dict(period=period_label(nom), nom=num(nom.beta, lang), real=num(real.beta, lang),
                  p_nom=format_p_value(nom.p_value, lang), p_real=format_p_value(real.p_value, lang))
    if real_sig and not nom_sig:
        return t(lang, "nr_reading_hidden", **values)
    if nom_sig and not real_sig:
        return t(lang, "nr_reading_price_only", **values)
    if nom_sig and real_sig:
        if real.beta > nom.beta:   # less negative: weaker in real terms
            return t(lang, "nr_reading_weaker", kept=format_percent(real.beta / nom.beta, lang, 0), **values)
        return t(lang, "nr_reading_stronger", **values)
    return t(lang, "nr_reading_none", **values)


def nominal_real_section(res: dict, lang: str) -> None:
    st.subheader(t(lang, "nr_heading"))
    st.markdown(t(lang, "nr_explain"))

    sig_n, sig_r = res["sigma"]["nominal"], res["sigma"]["real"]
    st.markdown(t(
        lang, "nr_sigma",
        start=int(sig_n["year"].iloc[0]), end=int(sig_n["year"].iloc[-1]),
        nom_start=num(sig_n["sd_log"].iloc[0], lang, 3), nom_end=num(sig_n["sd_log"].iloc[-1], lang, 3),
        nom_change=format_percent(sig_n["sd_log"].iloc[-1] / sig_n["sd_log"].iloc[0] - 1, lang, 1),
        real_start=num(sig_r["sd_log"].iloc[0], lang, 3), real_end=num(sig_r["sd_log"].iloc[-1], lang, 3),
        real_change=format_percent(sig_r["sd_log"].iloc[-1] / sig_r["sd_log"].iloc[0] - 1, lang, 1),
    ))

    nominal, real = res["beta"]["nominal"], res["beta"]["real"]
    table = pd.DataFrame({
        t(lang, "col_period"): [period_label(r) for r in nominal],
        t(lang, "col_beta_nominal"): [num(r.beta, lang) for r in nominal],
        t(lang, "col_p_nominal"): [format_p_value(r.p_value, lang) for r in nominal],
        t(lang, "col_beta_real"): [num(r.beta, lang) for r in real],
        t(lang, "col_p_real"): [format_p_value(r.p_value, lang) for r in real],
        t(lang, "col_lambda_nominal"): [format_percent(r.lam, lang, 2) for r in nominal],
        t(lang, "col_lambda_real"): [format_percent(r.lam, lang, 2) for r in real],
    })
    st.dataframe(table.style.set_properties(**{"text-align": "right"}), hide_index=True, width="stretch")
    for n, r in zip(nominal[1:], real[1:]):   # the sub-periods
        st.markdown(compare_reading(n, r, lang))

    gaps = res["gaps"]
    st.caption(t(lang, "nr_caveats",
                 chain_gap=format_percent(gaps["chain"], lang, 2),
                 pop_gap=format_percent(gaps["population"], lang, 3)))


# --- Population and migration --------------------------------------------------------------

def migration_section(checks: list[PopulationResult], lang: str) -> None:
    st.subheader(t(lang, "mig_heading"))
    st.markdown(t(lang, "mig_explain"))
    table = pd.DataFrame({
        t(lang, "col_period"): [period_label(c) for c in checks],
        t(lang, "col_beta_pop"): [num(c.beta_pop.estimate, lang) for c in checks],
        t(lang, "col_p"): [format_p_value(c.beta_pop.p_value, lang) for c in checks],
        t(lang, "col_beta_gdp"): [num(c.beta_gdp, lang) for c in checks],
        t(lang, "col_beta_pc"): [num(c.beta_pc, lang) for c in checks],
        t(lang, "col_migration"): [format_percent(c.migration_part, lang, 0)
                                   if c.migration_part == c.migration_part else "" for c in checks],
    })
    st.dataframe(table.style.set_properties(**{"text-align": "right"}), hide_index=True, width="stretch")
    full = checks[0]
    if full.beta_pop.p_value < ALPHA and full.beta_pop.estimate > 0 and full.beta_pc < 0:
        st.markdown(t(lang, "mig_reading", period=period_label(full), beta_pop=num(full.beta_pop.estimate, lang),
                      p=format_p_value(full.beta_pop.p_value, lang),
                      part=format_percent(full.migration_part, lang, 0)))
    else:
        st.markdown(t(lang, "mig_reading_none", period=period_label(full)))


# --- Is it a price effect? -------------------------------------------------------------------

def _recent(results):
    return next(r for r in results if (r.start, r.end) == RECENT)


def price_effect_section(res: dict, lang: str) -> None:
    """The nominal-vs-real comparison for the recent period. (The agriculture-share check is
    in src/convergence.py and the terminal output only.)"""
    st.subheader(t(lang, "price_heading"))
    st.warning(t(lang, "price_preliminary"))
    st.markdown(t(lang, "price_intro"))

    nom, real = _recent(res["beta"]["nominal"]), _recent(res["beta"]["real"])
    values = dict(period=period_label(nom), nom=num(nom.beta, lang), real=num(real.beta, lang),
                  p_real=format_p_value(real.p_value, lang))
    real_sig = real.p_value < ALPHA and real.beta < 0
    if real_sig and nom.beta < 0 and real.beta > nom.beta:   # real slope less negative: weaker
        kept = real.beta / nom.beta
        st.markdown(t(lang, "price_real_weaker", kept=format_percent(kept, lang, 0),
                      price=format_percent(1 - kept, lang, 0), **values))
    elif not real_sig:
        st.markdown(t(lang, "price_real_none", **values))
    else:
        st.markdown(t(lang, "price_real_stronger", **values))
    st.caption(t(lang, "price_limits"))
