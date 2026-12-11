"""Build the animated choropleth map (kept separate from app.py so it can be tested).

Colour uses a log scale: the colour value is log2(index / 100), so
    100 (national average) -> 0      (centre, white)
     50 (half)             -> -1     200 (double) -> +1
     25 (a quarter)        -> -2     400 (4x)     -> +2
Halving and doubling are therefore equally far from the centre.
The legend and the hover still show the original index values.

Animation: the figure holds one "frame" per year. Plotly's own slider and
Play button switch between frames inside the browser, so the map updates
while the slider is dragged, without a round trip to the Python server.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.i18n import DEFAULT_LANGUAGE, t

TICK_VALUES = [25, 50, 100, 200]   # original index values shown on the legend
LOG_LIMIT = 2                      # colour range: 100 / 2**2 = 25 to 100 * 2**2 = 400

# Semi-transparent grey: visible against both a white and a dark page, and
# against both pale (near 100) and saturated province colours.
BORDER_COLOR = "rgba(128, 128, 128, 0.6)"
TRANSPARENT = "rgba(0, 0, 0, 0)"
CONTROL_BG = "rgba(128, 128, 128, 0.25)"  # slider rail / buttons, fine in both themes


def hover_template(lang: str) -> str:
    """Tooltip text; the numbers are formatted by Plotly using layout.separators."""
    return (
        "<b>%{customdata[0]}</b><br>"                                  # province name
        f"{t(lang, 'hover_index')}: %{{customdata[1]:.1f}}<br>"
        f"{t(lang, 'hover_gdp')}: {t(lang, 'hover_tl')}<br>"
        f"{t(lang, 'hover_gdp')}: {t(lang, 'hover_usd')}"
        "<extra></extra>"            # hides the default trace-name box
    )

# Passed to st.plotly_chart(config=...): the mouse wheel / trackpad scrolls the
# page instead of zooming the map. Zoom stays available via the +/- buttons.
PLOTLY_CONFIG = {
    "scrollZoom": False,
    "displaylogo": False,
    "modeBarButtonsToRemove": ["select2d", "lasso2d", "toImage"],
}


def geojson_bounds(geojson: dict, pad: float = 0.25) -> tuple[list[float], list[float]]:
    """Return ([lon_min, lon_max], [lat_min, lat_max]) of all shapes, plus a small padding.

    We zoom with these explicit ranges instead of Plotly's fitbounds="locations",
    which left a wide empty border around Turkey.
    """
    lons, lats = [], []

    def collect(coords):
        if isinstance(coords[0], (int, float)):  # a single [lon, lat] point
            lons.append(coords[0])
            lats.append(coords[1])
        else:                                    # a list of points/rings/polygons
            for c in coords:
                collect(c)

    for feature in geojson["features"]:
        collect(feature["geometry"]["coordinates"])
    return [min(lons) - pad, max(lons) + pad], [min(lats) - pad, max(lats) + pad]


def _year_values(year_df: pd.DataFrame) -> dict:
    """The parts of the map that change from year to year."""
    year_df = year_df.sort_values("plate_code")  # same province order in every frame
    return dict(
        locations=year_df["plate_code"],
        z=np.log2(year_df["gdp_pc_rel_tr"] / 100),
        customdata=year_df[["province", "gdp_pc_rel_tr", "gdp_pc_tl", "gdp_pc_usd"]].values,
    )


def make_animated_map(
    df: pd.DataFrame,
    geojson: dict,
    lang: str = DEFAULT_LANGUAGE,
    *,
    touch: bool = False,
    phone: bool = False,
    start_year: int | None = None,
):
    """Build the animated map.

    df: provinces only, all years. lang: "tr" or "en".
    touch: True on phones/tablets -> no drag-to-pan, so a finger drag scrolls the page.
    phone: True on small screens -> shorter figure.
    start_year: year shown when the page opens (default: latest).
    """
    years = sorted(df["year"].unique())
    start_year = start_year or years[-1]

    # Vertical layout in pixels: [ map | slider block (~100 px) | legend (70 px margin) ].
    height = 380 if phone else 640
    legend_px, slider_px = 70, 100
    slider_top = slider_px / (height - legend_px)  # top of the slider block, as a fraction

    # 1) The visible trace: shapes, hover and styling are set once, here.
    fig = go.Figure(
        go.Choropleth(
            geojson=geojson,               # features carry "id" = plate code
            coloraxis="coloraxis",         # colour settings shared by all frames
            hovertemplate=hover_template(lang),
            marker_line_color=BORDER_COLOR,
            marker_line_width=0.6,
            **_year_values(df[df["year"] == start_year]),
        )
    )

    # 2) One frame per year with only the changing values (small and fast).
    fig.frames = [
        go.Frame(name=str(y), data=[go.Choropleth(**_year_values(df[df["year"] == y]))])
        for y in years
    ]

    # 3) Plotly's slider and Play/Pause buttons, which run in the browser.
    #    redraw=True is required for maps; duration=0 makes dragging instant.
    def go_to(frame_names, duration):
        return [frame_names, {"mode": "immediate", "frame": {"duration": duration, "redraw": True},
                              "transition": {"duration": 0}}]

    slider = dict(
        active=years.index(start_year),
        steps=[dict(label=str(y), method="animate", args=go_to([str(y)], 0)) for y in years],
        currentvalue=dict(prefix=t(lang, "slider_prefix"), font=dict(size=16)),
        x=0, len=1, y=slider_top, yanchor="top",   # full width
        pad=dict(t=0, b=0),
        bgcolor=CONTROL_BG, bordercolor=CONTROL_BG, activebgcolor="#888",
        tickcolor="#888",
        font=dict(size=10),   # on narrow screens Plotly skips labels that would overlap
    )
    play_pause = dict(
        type="buttons",
        direction="left",
        showactive=False,
        # Right end of the "Year: 2025" row, above the slider. (Placed left of the
        # slider, the buttons stuck out and Plotly shrank the map to make room.)
        x=1, xanchor="right", y=slider_top, yanchor="top",
        pad=dict(t=0, r=0),
        bgcolor=CONTROL_BG, bordercolor=CONTROL_BG,
        buttons=[
            # Play always runs 2004 -> latest (the page opens on the last year).
            dict(label=t(lang, "play"), method="animate", args=go_to([str(y) for y in years], 600)),
            dict(label=t(lang, "pause"), method="animate", args=go_to([None], 0)),
        ],
    )

    lon_range, lat_range = geojson_bounds(geojson)
    fig.update_geos(
        domain=dict(y=[slider_top + 0.02, 1]),  # map above the slider block
        fitbounds=False,
        lonaxis_range=lon_range,
        lataxis_range=lat_range,
        projection_type="mercator",
        visible=False,                     # no world map behind the provinces
        bgcolor=TRANSPARENT,
    )
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=0, t=0, b=legend_px),  # bottom margin holds the legend
        # Desktop: drag pans the map. Touch: dragging is off, so a finger drag
        # scrolls the page. Zoom stays available via the +/- buttons either way.
        dragmode=False if touch else "pan",
        paper_bgcolor=TRANSPARENT,
        plot_bgcolor=TRANSPARENT,
        # Decimal and thousands separators for all numbers Plotly formats (hover).
        separators=t(lang, "plotly_separators"),
        sliders=[slider],
        updatemenus=[play_pause],
        coloraxis=dict(
            colorscale="RdBu",             # red (below 100) - white (100) - blue (above)
            cmin=-LOG_LIMIT, cmax=LOG_LIMIT,  # fixed and symmetric for every frame
            colorbar=dict(
                title=dict(text=t(lang, "legend_title"), side="top"),
                orientation="h",
                x=0.5, xanchor="center",
                y=0, yanchor="top",
                len=0.45,
                thickness=12,
                tickvals=np.log2(np.array(TICK_VALUES) / 100),  # positions on the log scale
                ticktext=[str(v) for v in TICK_VALUES],          # labels in original values
                outlinewidth=0,
            ),
        ),
    )
    return fig
