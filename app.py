"""Interactive map of GDP per capita across Turkey's 81 provinces.

Run from the project root:
    streamlit run app.py
"""

import pandas as pd
import plotly.express as px
import streamlit as st

from src.boundaries import BoundaryMatchError, load_province_geojson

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


# --- Controls ------------------------------------------------------------------------

st.title("GDP per capita across Turkey's 81 provinces")
st.caption(
    "Relative index: province GDP per capita ÷ Türkiye GDP per capita × 100. "
    "Blue = above the national average, red = below."
)

year = st.slider(
    "Year",
    min_value=int(df["year"].min()),
    max_value=int(df["year"].max()),
    value=int(df["year"].max()),
)
year_df = df[df["year"] == year]


# --- Map -------------------------------------------------------------------------------

# A fixed colour range, symmetric around 100 and the same for every year,
# so a colour means the same index value whichever year is selected.
max_distance = (df["gdp_pc_rel_tr"] - 100).abs().max()

fig = px.choropleth(
    year_df,
    geojson=geojson,
    locations="plate_code",          # matched to each feature's "id" (= plate code)
    color="gdp_pc_rel_tr",
    color_continuous_scale="RdBu",   # diverging: red (low) - white (100) - blue (high)
    range_color=(100 - max_distance, 100 + max_distance),
    custom_data=["province", "gdp_pc_rel_tr", "gdp_pc_tl", "gdp_pc_usd"],
)
fig.update_traces(
    hovertemplate=(
        "<b>%{customdata[0]}</b><br>"
        "Index (Türkiye = 100): %{customdata[1]:.1f}<br>"
        "GDP per capita: %{customdata[2]:,.0f} TL<br>"
        "GDP per capita: $%{customdata[3]:,.0f}"
        "<extra></extra>"            # hides the default trace-name box
    ),
    marker_line_color="white",
    marker_line_width=0.5,
)
fig.update_geos(fitbounds="locations", visible=False)  # zoom to Turkey, no world map
fig.update_layout(
    height=520,
    margin=dict(l=0, r=0, t=0, b=0),
    coloraxis_colorbar=dict(title="Türkiye<br>= 100"),
)
st.plotly_chart(fig, width="stretch")


# --- Top / bottom 5 table ----------------------------------------------------------------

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


ranked = year_df.sort_values("gdp_pc_rel_tr", ascending=False)
left, right = st.columns(2)
with left:
    st.subheader(f"Highest 5 in {year}")
    st.dataframe(ranking_table(ranked.head(5)), hide_index=True, width="stretch")
with right:
    st.subheader(f"Lowest 5 in {year}")
    st.dataframe(ranking_table(ranked.tail(5).iloc[::-1]), hide_index=True, width="stretch")

st.caption(
    "Data: TÜİK, Kişi Başına GSYH (2009 bazlı), current prices. "
    "Boundaries: Natural Earth (public domain)."
)
