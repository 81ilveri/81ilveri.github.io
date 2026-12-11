"""Page 2: sigma and beta convergence (analysis in src/convergence.py)."""

import pandas as pd
import streamlit as st

from src.convergence import BetaResult, all_beta_results, sigma_convergence
from src.convergence_figures import beta_figure, sigma_figure
from src.i18n import format_interval, format_number, format_p_value, format_percent, t

CHART_CONFIG = {"scrollZoom": False, "displaylogo": False}


@st.cache_data
def compute(df: pd.DataFrame) -> tuple[pd.DataFrame, list[BetaResult]]:
    """Run the analysis once and reuse it on every rerun (e.g. language switch)."""
    return sigma_convergence(df), all_beta_results(df)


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

    # --- Caveats (required reading, so always visible) ---
    st.info(f"**{t(lang, 'notes_heading')}**\n\n{t(lang, 'notes')}")
