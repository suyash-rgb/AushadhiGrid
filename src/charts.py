"""Plotly chart builders for AushadhiGrid (dark-slate theme)."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.config import DARK_CANVAS_BG


def build_top_regions_bar_chart(
    df: pd.DataFrame,
    metric: str = "store_count",
    title: str = "Top 5 Regions by Store Count",
) -> go.Figure:
    """Build a compact horizontal bar chart for the right-hand KPI panel."""
    if df is None or df.empty:
        fig = go.Figure()
        fig.update_layout(
            title=title,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#94A3B8"),
            height=240,
            annotations=[
                dict(
                    text="No stores match current filters",
                    showarrow=False,
                    font=dict(color="#64748B", size=12),
                )
            ],
        )
        return fig

    y_col = "public_share_pct" if metric == "lowest_public_share" else "store_count"
    bar_color = "#F97316" if metric == "lowest_public_share" else "#10B981"
    label_suffix = "%" if metric == "lowest_public_share" else ""

    plot_df = df.iloc[::-1].copy()
    fig = go.Figure(
        go.Bar(
            x=plot_df[y_col],
            y=plot_df["region"],
            orientation="h",
            marker=dict(color=bar_color, line=dict(width=0)),
            text=[f"{v:.1f}{label_suffix}" if label_suffix else f"{int(v):,}" for v in plot_df[y_col]],
            textposition="outside",
            textfont=dict(color="#E2E8F0", size=11),
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Stores: %{customdata[0]:,}<br>"
                "Public: %{customdata[1]:,} | Private: %{customdata[2]:,}<br>"
                "Public Share: %{customdata[3]:.1f}%<extra></extra>"
            ),
            customdata=plot_df[
                ["store_count", "public_count", "private_count", "public_share_pct"]
            ].values,
        )
    )
    fig.update_layout(
        title=dict(text=title, font=dict(size=13, color="#E2E8F0"), x=0),
        height=250,
        margin=dict(l=6, r=36, t=34, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(
            showgrid=True,
            gridcolor="rgba(148, 163, 184, 0.12)",
            zeroline=False,
            tickfont=dict(color="#94A3B8", size=10),
        ),
        yaxis=dict(
            tickfont=dict(color="#CBD5E1", size=11),
            automargin=True,
        ),
    )
    return fig


def build_state_choropleth(
    state_df: pd.DataFrame,
    states_geojson: dict[str, Any],
    metric_col: str,
    metric_label: str,
) -> go.Figure:
    """Build a state-level Plotly choropleth using unified India GeoJSON boundaries."""
    if state_df is None or state_df.empty:
        fig = go.Figure()
        fig.update_layout(
            paper_bgcolor=DARK_CANVAS_BG,
            plot_bgcolor=DARK_CANVAS_BG,
            font=dict(color="#94A3B8"),
            height=580,
            annotations=[dict(text="No data available for current filters", showarrow=False)],
        )
        return fig

    color_scale = "Emrld" if metric_col in {"public_count", "public_share_pct"} else "Tealgrn"
    if metric_col == "private_count":
        color_scale = "Oranges"

    # Build a 1-row-per-feature table so both 36-feature state GeoJSONs and
    # 760-feature district-backed India GeoJSONs shade completely with no dropped polygons.
    features = states_geojson.get("features", [])
    poly_features = []
    poly_rows = []
    for idx, feat in enumerate(features):
        props = dict(feat.get("properties", {}))
        poly_id = str(idx)
        state_name = str(props.get("state_name", "")).strip()
        props["_poly_id"] = poly_id
        poly_features.append(
            {
                "type": feat.get("type", "Feature"),
                "geometry": feat.get("geometry"),
                "properties": props,
            }
        )
        poly_rows.append(
            {
                "_poly_id": poly_id,
                "state": state_name,
            }
        )

    choropleth_geojson = {"type": "FeatureCollection", "features": poly_features}
    full_df = pd.DataFrame(poly_rows)
    merged = full_df.merge(state_df, on="state", how="left")
    merged[metric_col] = merged[metric_col].fillna(0)
    merged["total_stores"] = merged["total_stores"].fillna(0).astype(int)
    merged["public_count"] = merged["public_count"].fillna(0).astype(int)
    merged["private_count"] = merged["private_count"].fillna(0).astype(int)
    merged["public_share_pct"] = merged["public_share_pct"].fillna(0.0)

    fig = px.choropleth(
        merged,
        geojson=choropleth_geojson,
        locations="_poly_id",
        featureidkey="properties._poly_id",
        color=metric_col,
        color_continuous_scale=color_scale,
        hover_name="state",
        hover_data={
            "_poly_id": False,
            "state": False,
            "total_stores": ":,",
            "public_count": ":,",
            "private_count": ":,",
            "public_share_pct": ":.1f",
        },
        labels={
            "total_stores": "Total Stores",
            "public_count": "Jan Aushadhi",
            "private_count": "Private Chains",
            "public_share_pct": "Public Share (%)",
            metric_col: metric_label,
        },
    )
    fig.update_geos(
        fitbounds="locations",
        visible=False,
        bgcolor=DARK_CANVAS_BG,
    )
    fig.update_traces(
        marker_line_color="#475569",
        marker_line_width=0.6,
    )
    fig.update_layout(
        height=600,
        margin=dict(l=0, r=0, t=12, b=0),
        paper_bgcolor=DARK_CANVAS_BG,
        plot_bgcolor=DARK_CANVAS_BG,
        coloraxis_colorbar=dict(
            title=dict(text=metric_label, font=dict(color="#E2E8F0", size=12)),
            tickfont=dict(color="#CBD5E1", size=11),
            bgcolor="rgba(15, 23, 42, 0.7)",
        ),
        font=dict(color="#F1F5F9"),
    )
    return fig
