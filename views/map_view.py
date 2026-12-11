"""Page 1: the animated map and the top / bottom 5 tables."""

import pandas as pd
import streamlit as st

from src.device import detect_device
from src.i18n import format_number, t
from src.map_figure import PLOTLY_CONFIG, make_animated_map


def render(df: pd.DataFrame, geojson: dict, lang: str) -> None:
    st.caption(t(lang, "description"))

    # The animated figure (one frame per year, Plotly's own slider and Play button)
    # is built in src/map_figure.py. theme="streamlit" lets Streamlit set the text
    # colours, so the legend and slider stay readable in light and dark mode.
    # PLOTLY_CONFIG turns off scroll-wheel zoom, so the page scrolls over the map.
    # On phones/tablets (guessed from the User-Agent header) drag-to-pan is off too,
    # so a finger drag scrolls the page; phones also get a shorter map.
    touch, phone = detect_device(st.context.headers)
    fig = make_animated_map(df, geojson, lang, touch=touch, phone=phone)
    st.plotly_chart(fig, width="stretch", theme="streamlit", config=PLOTLY_CONFIG)

    ranking_tables(df, lang)


# --- Top / bottom 5 tables -------------------------------------------------------------

def ranking_table(rows: pd.DataFrame, lang: str):
    columns = {
        "province": t(lang, "col_province"),
        "gdp_pc_rel_tr": t(lang, "col_index"),
        "gdp_pc_tl": t(lang, "col_tl"),
        "gdp_pc_usd": t(lang, "col_usd"),
    }
    table = rows[list(columns)].rename(columns=columns)
    # Format numbers as text in the chosen language (1.142.649 vs 1,142,649).
    return table.style.format({
        columns["gdp_pc_rel_tr"]: lambda v: format_number(v, lang, decimals=1),
        columns["gdp_pc_tl"]: lambda v: format_number(v, lang),
        columns["gdp_pc_usd"]: lambda v: format_number(v, lang),
    })


# st.fragment: changing this year reruns only this function, not the whole page,
# so the map above is not redrawn and keeps the year chosen on its own slider.
@st.fragment
def ranking_tables(df: pd.DataFrame, lang: str) -> None:
    years = sorted(df["year"].unique())
    st.subheader(t(lang, "tables_heading"))
    selector, _ = st.columns([2, 3])
    with selector:
        year = st.selectbox(
            t(lang, "table_year_label"),
            options=years,
            index=len(years) - 1,          # default: latest year
            key="table_year",              # keeps the chosen year when the language changes
        )
    ranked = df[df["year"] == year].sort_values("gdp_pc_rel_tr", ascending=False)
    left, right = st.columns(2)
    with left:
        st.markdown(f"**{t(lang, 'top5', year=year)}**")
        st.dataframe(ranking_table(ranked.head(5), lang), hide_index=True, width="stretch")
    with right:
        st.markdown(f"**{t(lang, 'bottom5', year=year)}**")
        st.dataframe(ranking_table(ranked.tail(5).iloc[::-1], lang), hide_index=True, width="stretch")
