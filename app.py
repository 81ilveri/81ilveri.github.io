"""Turkey's 81 provinces: GDP per capita map and convergence analysis.

Run from the project root:
    streamlit run app.py

This file holds what every page shares: language, data loading, navigation,
the title row and the footer. The pages themselves are in views/.
All visible text comes from src/i18n.py (Turkish by default, English optional).
"""

import pandas as pd
import streamlit as st

from src.boundaries import BoundaryMatchError, load_province_geojson
from src.i18n import DEFAULT_LANGUAGE, LANGUAGES, t
from views import convergence_view, map_view

DATA_FILE = "data/clean/gdp_per_capita.csv"

# Language: the URL (?lang=en / ?lang=tr) is the source of truth, so reloads and
# shared links keep it. Turkish when the parameter is missing or unknown.
# On the first run of a session we copy it into st.session_state["lang"], which
# is the value the TR / EN switch below shows.
if "lang" not in st.session_state:
    url_lang = st.query_params.get("lang", DEFAULT_LANGUAGE).lower()
    st.session_state["lang"] = url_lang if url_lang in LANGUAGES else DEFAULT_LANGUAGE
lang = st.session_state["lang"]
# Written back on every run: keeps ?lang= in the URL after a switch and on every page.
st.query_params["lang"] = lang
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


# --- Pages ---------------------------------------------------------------------------
# st.navigation shows the page links at the top. Each page has a fixed URL path
# (/ and /convergence) while its visible name follows the language.

def map_page() -> None:
    map_view.render(df, geojson, lang)


def convergence_page() -> None:
    convergence_view.render(lang)   # loads its own data (nominal + real)


pages = {
    "map": st.Page(map_page, title=t(lang, "nav_map"), url_path="map", default=True),
    "convergence": st.Page(convergence_page, title=t(lang, "nav_convergence"), url_path="convergence"),
}
page = st.navigation(list(pages.values()), position="top")


# --- Title row with the language switch (top right), the same on every page ----------

title_col, lang_col = st.columns([8, 1], vertical_alignment="center")
with lang_col:
    st.radio(
        "Dil / Language",
        options=list(LANGUAGES),            # ["tr", "en"]
        format_func=LANGUAGES.get,          # shown as "TR" / "EN"
        horizontal=True,
        label_visibility="collapsed",
        key="lang",                         # initial value set from the URL above
    )
with title_col:
    st.title(t(lang, "conv_title" if page == pages["convergence"] else "title"))

page.run()

st.caption(t(lang, "footer"))
