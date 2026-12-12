"""Plotly charts for the convergence page (sigma line chart, beta scatter plot)."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.convergence import BetaResult
from src.i18n import format_percent, t

TRANSPARENT = "rgba(0, 0, 0, 0)"
GRID = "rgba(128, 128, 128, 0.25)"
BLUE, ORANGE, GREY = "#2b6cb0", "#dd6b20", "rgba(128, 128, 128, 0.7)"


def _base_layout(fig: go.Figure, lang: str, height: int) -> None:
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor=TRANSPARENT,
        plot_bgcolor=TRANSPARENT,
        separators=t(lang, "plotly_separators"),   # 0,345 (tr) vs 0.345 (en)
        legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom"),
        hovermode="closest",
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)


def sigma_figure(sigma: pd.DataFrame, lang: str) -> go.Figure:
    """Two lines over time: sd of ln(index) and coefficient of variation.

    Both are unit-free and of similar size (about 0.3-0.4), so one y axis is enough.
    """
    fig = go.Figure()
    for column, name_key, color in (("sd_log", "sigma_sd_log", BLUE), ("cv", "sigma_cv", ORANGE)):
        fig.add_trace(go.Scatter(
            x=sigma["year"], y=sigma[column], name=t(lang, name_key),
            mode="lines+markers", line=dict(color=color, width=2.5), marker=dict(size=6),
            hovertemplate=f"{t(lang, name_key)}<br>%{{x}}: %{{y:.3f}}<extra></extra>",
        ))
    _base_layout(fig, lang, height=380)
    first, last = int(sigma["year"].min()), int(sigma["year"].max())
    fig.update_xaxes(title=t(lang, "axis_year"), dtick=2, range=[first - 0.5, last + 0.5])
    fig.update_yaxes(title=t(lang, "sigma_axis"), rangemode="tozero")
    return fig


def beta_figure(result: BetaResult, lang: str, series: str = "nominal") -> go.Figure:
    """Scatter of start index (log x axis) vs average annual growth, with the OLS line.

    The regression uses ln(start index); plotting the original index on a log axis
    shows the same relationship with readable tick labels (25, 50, 100, 200).
    """
    pts = result.points
    growth_pct = pts["growth"] * 100
    # Growth as ready-made text: Turkish writes the sign first (-%0,16), which
    # Plotly's own number formatting cannot do.
    growth_text = [format_percent(g, lang, 2) for g in pts["growth"]]
    hover = (
        "<b>%{customdata[0]}</b><br>"
        f"{t(lang, 'beta_hover_start', year=result.start)}: %{{customdata[1]:.1f}}<br>"
        f"{t(lang, 'beta_hover_end', year=result.end)}: %{{customdata[2]:.1f}}<br>"
        f"{t(lang, 'beta_hover_growth')}: %{{customdata[3]}}<extra></extra>"
    )

    # Fitted line: growth = a + beta * ln(index / 100), drawn across the observed range.
    x_line = np.geomspace(pts["rel_start"].min(), pts["rel_start"].max(), 50)
    y_line = (result.intercept + result.beta * np.log(x_line / 100)) * 100

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=pts["rel_start"], y=growth_pct, mode="markers", name=t(lang, "beta_provinces"),
        marker=dict(size=9, color=BLUE, opacity=0.75, line=dict(width=0.5, color="white")),
        customdata=list(zip(pts["province"], pts["rel_start"], pts["rel_end"], growth_text)),
        hovertemplate=hover,
    ))
    fig.add_trace(go.Scatter(
        x=x_line, y=y_line, mode="lines", name=t(lang, "beta_fit"),
        line=dict(color=ORANGE, width=2.5), hoverinfo="skip",
    ))
    # Reference lines: national average (x = 100) and no relative growth (y = 0).
    fig.add_vline(x=100, line=dict(color=GREY, width=1, dash="dot"))
    fig.add_hline(y=0, line=dict(color=GREY, width=1, dash="dot"))

    _base_layout(fig, lang, height=460)
    x_title = t(lang, "beta_x" if series == "nominal" else "beta_x_real", year=result.start)
    fig.update_xaxes(type="log", title=x_title,
                     tickvals=[25, 50, 100, 200], ticktext=["25", "50", "100", "200"])
    fig.update_yaxes(title=t(lang, "beta_y"))
    return fig
