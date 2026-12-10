"""Build the choropleth map figure (kept separate from app.py so it can be tested).

Colour uses a log scale: the colour value is log2(index / 100), so
    100 (national average) -> 0      (centre, white)
     50 (half)             -> -1     200 (double) -> +1
     25 (a quarter)        -> -2     400 (4x)     -> +2
Halving and doubling are therefore equally far from the centre.
The legend and the hover still show the original index values.
"""

import numpy as np
import pandas as pd
import plotly.express as px

TICK_VALUES = [25, 50, 100, 200]   # original index values shown on the legend
LOG_LIMIT = 2                      # colour range: 100 / 2**2 = 25 to 100 * 2**2 = 400

# Semi-transparent grey: visible against both a white and a dark page, and
# against both pale (near 100) and saturated province colours.
BORDER_COLOR = "rgba(128, 128, 128, 0.6)"
TRANSPARENT = "rgba(0, 0, 0, 0)"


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


def make_choropleth(year_df: pd.DataFrame, geojson: dict):
    df = year_df.assign(log_index=np.log2(year_df["gdp_pc_rel_tr"] / 100))

    fig = px.choropleth(
        df,
        geojson=geojson,
        locations="plate_code",          # matched to each feature's "id" (= plate code)
        color="log_index",
        color_continuous_scale="RdBu",   # red (below 100) - white (100) - blue (above)
        range_color=(-LOG_LIMIT, LOG_LIMIT),  # symmetric and the same for every year
        custom_data=["province", "gdp_pc_rel_tr", "gdp_pc_tl", "gdp_pc_usd"],
        projection="mercator",
    )
    fig.update_traces(
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "Index (Türkiye = 100): %{customdata[1]:.1f}<br>"
            "GDP per capita: %{customdata[2]:,.0f} TL<br>"
            "GDP per capita: $%{customdata[3]:,.0f}"
            "<extra></extra>"            # hides the default trace-name box
        ),
        marker_line_color=BORDER_COLOR,
        marker_line_width=0.6,
    )
    # Zoom to the provinces' bounding box; visible=False: no world map behind them.
    lon_range, lat_range = geojson_bounds(geojson)
    fig.update_geos(
        fitbounds=False,
        lonaxis_range=lon_range,
        lataxis_range=lat_range,
        visible=False,
        bgcolor=TRANSPARENT,
    )
    fig.update_layout(
        height=540,
        margin=dict(l=0, r=0, t=0, b=70),  # bottom margin holds the legend
        paper_bgcolor=TRANSPARENT,
        plot_bgcolor=TRANSPARENT,
        # Horizontal legend under the map, so the map gets the full width.
        coloraxis_colorbar=dict(
            title=dict(text="Index, Türkiye = 100 (log scale)", side="top"),
            orientation="h",
            x=0.5, xanchor="center",
            y=0, yanchor="top",
            len=0.45,
            thickness=12,
            tickvals=np.log2(np.array(TICK_VALUES) / 100),  # positions on the log scale
            ticktext=[str(v) for v in TICK_VALUES],          # labels in original values
            outlinewidth=0,
        ),
    )
    return fig
