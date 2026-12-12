"""Page 2: sigma and beta convergence, plus the agriculture (price-effect) check.

The analysis itself is in src/convergence.py; this file only lays out the page.
"""

import pandas as pd
import streamlit as st

from src.convergence import (
    AgricultureCheck,
    BetaResult,
    all_agriculture_checks,
    all_beta_results,
    load_agriculture_share,
    national_agriculture_share,
    sigma_convergence,
)
from src.convergence_figures import beta_figure, sigma_figure
from src.i18n import format_interval, format_number, format_p_value, format_percent, t

CHART_CONFIG = {"scrollZoom": False, "displaylogo": False}


@st.cache_data
def compute(df: pd.DataFrame) -> tuple[pd.DataFrame, list[BetaResult]]:
    """Run the analysis once and reuse it on every rerun (e.g. language switch)."""
    return sigma_convergence(df), all_beta_results(df)


@st.cache_data
def compute_agriculture(df: pd.DataFrame) -> tuple[list[AgricultureCheck], pd.Series]:
    return all_agriculture_checks(df, load_agriculture_share()), national_agriculture_share()


def period_label(r: BetaResult) -> str:
    return f"{r.start}–{r.end}"


def results_table(results: list[BetaResult], lang: str):
    rows = pd.DataFrame({
        t(lang, "col_period"): [period_label(r) for r in results],
        t(lang, "col_beta"): [format_number(r.beta, lang, 4) for r in results],
        t(lang, "col_ci"): [format_interval(r.ci_low, r.ci_high, lang) for r in results],
        t(lang, "col_p"): [format_p_value(r.p_value, lang) for r in results],
        t(lang, "col_r2"): [format_number(r.r2, lang, 2) for r in results],
        t(lang, "col_lambda"): [format_percent(r.lam, lang, 2) for r in results],
        t(lang, "col_n"): [r.n for r in results],
    })
    # Numbers are pre-formatted as text in the chosen language; align them right.
    return rows.style.set_properties(**{"text-align": "right"})


def render(df: pd.DataFrame, lang: str) -> None:
    sigma, results = compute(df)
    st.caption(t(lang, "conv_intro"))

    # --- Sigma convergence ---
    st.subheader(t(lang, "sigma_heading"))
    st.markdown(t(lang, "sigma_explain"))
    first, last = sigma.iloc[0], sigma.iloc[-1]
    st.markdown(t(
        lang, "sigma_summary",
        start=int(first["year"]), end=int(last["year"]),
        sd_start=format_number(first["sd_log"], lang, 3),
        sd_end=format_number(last["sd_log"], lang, 3),
        change=format_percent(last["sd_log"] / first["sd_log"] - 1, lang, 1),
        cv_start=format_number(first["cv"], lang, 3),
        cv_end=format_number(last["cv"], lang, 3),
    ))
    st.plotly_chart(sigma_figure(sigma, lang), width="stretch", theme="streamlit", config=CHART_CONFIG)

    # --- Beta convergence ---
    st.subheader(t(lang, "beta_heading"))
    st.markdown(t(lang, "beta_explain"))
    chosen = st.radio(
        t(lang, "beta_period_label"),
        options=range(len(results)),
        format_func=lambda i: period_label(results[i]),
        horizontal=True,
        key="beta_period",
    )
    st.plotly_chart(beta_figure(results[chosen], lang), width="stretch", theme="streamlit",
                    config=CHART_CONFIG)

    st.markdown(f"**{t(lang, 'beta_table_heading')}**")
    st.dataframe(results_table(results, lang), hide_index=True, width="stretch")
    st.caption(t(lang, "beta_table_note"))

    # --- Is it a price effect? (agriculture check) ---
    price_effect_section(df, lang)

    # --- Caveats (required reading, so always visible) ---
    st.info(f"**{t(lang, 'notes_heading')}**\n\n{t(lang, 'notes')}")


# --- Price-effect section ------------------------------------------------------------

def _coef(model, name):
    return model.coefs.get(name)


def agriculture_table(checks: list[AgricultureCheck], lang: str):
    """One row per period and model; empty cells where a variable is not in the model."""
    rows = []
    for check in checks:
        for m in check.models:
            ln, agri = _coef(m, "log_start"), _coef(m, "agri_share")
            rows.append({
                t(lang, "col_period"): f"{check.start}–{check.end}",
                t(lang, "col_model"): t(lang, f"model_{m.name}"),
                t(lang, "col_log_start"): format_number(ln.estimate, lang, 4) if ln else "",
                t(lang, "col_p_log"): format_p_value(ln.p_value, lang) if ln else "",
                # agriculture share is in %, growth in log points per year:
                # +10 percentage points -> estimate * 10, shown as % per year
                t(lang, "col_agri"): format_percent(agri.estimate * 10, lang, 2) if agri else "",
                t(lang, "col_p_agri"): format_p_value(agri.p_value, lang) if agri else "",
                t(lang, "col_r2"): format_number(m.r2, lang, 2),
            })
    return pd.DataFrame(rows)


def reading(check: AgricultureCheck, lang: str) -> str:
    """Pick the sentence that matches the result, so the text stays right if data change."""
    a, b, c = check.models
    period = f"{check.start}–{check.end}"
    log_c, agri_c = c.coefs["log_start"], c.coefs["agri_share"]
    if a.coefs["log_start"].p_value >= 0.05 and b.coefs["agri_share"].p_value >= 0.05:
        return t(lang, "price_reading_no_pattern", period=period, r2=format_number(c.r2, lang, 2))
    if log_c.p_value < 0.05 and agri_c.p_value >= 0.05:
        return t(
            lang, "price_reading_not_explained", period=period,
            agri_b=format_percent(b.coefs["agri_share"].estimate * 10, lang, 2),
            p_b=format_p_value(b.coefs["agri_share"].p_value, lang),
            agri_c=format_percent(agri_c.estimate * 10, lang, 2),
            p_c=format_p_value(agri_c.p_value, lang),
            beta_a=format_number(a.coefs["log_start"].estimate, lang, 3),
            beta_c=format_number(log_c.estimate, lang, 3),
        )
    return t(lang, "price_reading_mixed", period=period)


def price_effect_section(df: pd.DataFrame, lang: str) -> None:
    checks, national = compute_agriculture(df)
    st.subheader(t(lang, "price_heading"))
    st.warning(t(lang, "price_preliminary"))
    st.markdown(t(lang, "price_explain"))
    st.dataframe(agriculture_table(checks, lang), hide_index=True, width="stretch")
    for check in checks:
        st.markdown(reading(check, lang))
    first = checks[0]   # the recent period
    st.caption(t(
        lang, "price_limits",
        year_start=first.start, year_end=first.end,
        share_start=format_percent(national[first.start] / 100, lang, 1),
        share_end=format_percent(national[first.end] / 100, lang, 1),
    ))
