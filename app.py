"""Interactive map of GDP per capita across Turkey's 81 provinces.

Run from the project root:
    streamlit run app.py

All visible text comes from src/i18n.py (Turkish by default, English optional).
"""

import pandas as pd
import streamlit as st

from src.boundaries import BoundaryMatchError, load_province_geojson
from src.device import detect_device
from src.i18n import DEFAULT_LANGUAGE, LANGUAGES, format_number, t
from src.map_figure import PLOTLY_CONFIG, make_animated_map

DATA_FILE = "data/clean/gdp_per_capita.csv"

# Language: the URL (?lang=en / ?lang=tr) is the source of truth, so reloads and
# shared links keep the language. Turkish when the parameter is missing or unknown.
# On the first run of a session we copy it into st.session_state["lang"], which
# is the value the TR / EN switch below shows. We do this before set_page_config
# so the browser-tab title is already in the chosen language.
if "lang" not in st.session_state:
    url_lang = st.query_params.get("lang", DEFAULT_LANGUAGE).lower()
    st.session_state["lang"] = url_lang if url_lang in LANGUAGES else DEFAULT_LANGUAGE
lang = st.session_state["lang"]
st.set_page_config(page_title=t(lang, "page_title"), layout="wide")


# --- Data loading (cached: runs once, not on every interaction) ---------------------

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


# --- Language switch (top right) and title ------------------------------------------

title_col, lang_col = st.columns([8, 1], vertical_alignment="center")
with lang_col:
    lang = st.radio(
        "Dil / Language",
        options=list(LANGUAGES),            # ["tr", "en"]
        format_func=LANGUAGES.get,          # shown as "TR" / "EN"
        horizontal=True,
        label_visibility="collapsed",
        key="lang",                         # initial value set from the URL above
        # Write the choice back into the URL when the switch is clicked.
        on_change=lambda: st.query_params.update(lang=st.session_state["lang"]),
    )
with title_col:
    st.title(t(lang, "title"))
st.caption(t(lang, "description"))


# --- Map -------------------------------------------------------------------------------

# The animated figure (one frame per year, Plotly's own slider and Play button)
# is built in src/map_figure.py. theme="streamlit" lets Streamlit set the text
# colours, so the legend and slider stay readable in light and dark mode.
# PLOTLY_CONFIG turns off scroll-wheel zoom, so the page scrolls over the map.
# On phones/tablets (guessed from the User-Agent header) drag-to-pan is off too,
# so a finger drag scrolls the page; phones also get a shorter map.
touch, phone = detect_device(st.context.headers)
fig = make_animated_map(df, geojson, lang, touch=touch, phone=phone)
st.plotly_chart(fig, width="stretch", theme="streamlit", config=PLOTLY_CONFIG)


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


ranking_tables(df, lang)

st.caption(t(lang, "footer"))
