"""Interactive map of GDP per capita across Turkey's 81 provinces.

Run from the project root:
    streamlit run app.py
"""

import pandas as pd
import streamlit as st

from src.boundaries import BoundaryMatchError, load_province_geojson
from src.map_figure import PLOTLY_CONFIG, make_animated_map

DATA_FILE = "data/clean/gdp_per_capita.csv"

st.set_page_config(page_title="Turkey: GDP per capita by province", layout="wide")


# --- Data loading (cached: runs once, not on every slider move) -------------------

@st.cache_data
def load_data() -> pd.DataFrame:
    # plate_code is read as text so "TR" and "34" live in the same column.
    df = pd.read_csv(DATA_FILE, dtype={"plate_code": str})
    return df[df["plate_code"] != "TR"]  # provinces only


@st.cache_data
def load_geojson(provinces: dict[str, str]) -> dict:
    return load_province_geojson(provinces)


df = load_data()
try:
    geojson = load_geojson(dict(df[["plate_code", "province"]].drop_duplicates().values))
except BoundaryMatchError as e:
    st.error(str(e))
    st.stop()


# --- Map -------------------------------------------------------------------------------

st.title("GDP per capita across Turkey's 81 provinces")
st.caption(
    "Relative index: province GDP per capita ÷ Türkiye GDP per capita × 100. "
    "Blue = above the national average, red = below. "
    "Drag the year slider under the map or press Play."
)

# The animated figure (one frame per year, Plotly's own slider and Play button)
# is built in src/map_figure.py. theme="streamlit" lets Streamlit set the text
# colours, so the legend and slider stay readable in light and dark mode.
# PLOTLY_CONFIG turns off scroll-wheel zoom, so the page scrolls over the map.
fig = make_animated_map(df, geojson)
st.plotly_chart(fig, width="stretch", theme="streamlit", config=PLOTLY_CONFIG)


# --- Top / bottom 5 tables -------------------------------------------------------------

def ranking_table(rows: pd.DataFrame):
    table = rows[["province", "gdp_pc_rel_tr", "gdp_pc_tl", "gdp_pc_usd"]].rename(
        columns={
            "province": "Province",
            "gdp_pc_rel_tr": "Index (TR = 100)",
            "gdp_pc_tl": "GDP pc (TL)",
            "gdp_pc_usd": "GDP pc (USD)",
        }
    )
    return table.style.format(
        {"Index (TR = 100)": "{:.1f}", "GDP pc (TL)": "{:,.0f}", "GDP pc (USD)": "{:,.0f}"}
    )


# st.fragment: changing this year reruns only this function, not the whole page,
# so the map above is not redrawn and keeps the year chosen on its own slider.
@st.fragment
def ranking_tables(df: pd.DataFrame) -> None:
    years = sorted(df["year"].unique())
    st.subheader("Highest and lowest provinces")
    selector, _ = st.columns([2, 3])
    with selector:
        year = st.selectbox(
            "Year for the tables below (separate from the map slider)",
            options=years,
            index=len(years) - 1,          # default: latest year
        )
    ranked = df[df["year"] == year].sort_values("gdp_pc_rel_tr", ascending=False)
    left, right = st.columns(2)
    with left:
        st.markdown(f"**Highest 5 in {year}**")
        st.dataframe(ranking_table(ranked.head(5)), hide_index=True, width="stretch")
    with right:
        st.markdown(f"**Lowest 5 in {year}**")
        st.dataframe(ranking_table(ranked.tail(5).iloc[::-1]), hide_index=True, width="stretch")


ranking_tables(df)

st.caption(
    "Data: TÜİK, Kişi Başına GSYH (2009 bazlı), current prices. "
    "Boundaries: Natural Earth (public domain)."
)
