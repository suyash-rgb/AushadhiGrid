"""Plotly chart builders for AushadhiGrid (dark-slate theme)."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.config import DARK_CANVAS_BG, LIGHT_CANVAS_BG
from src.geo_layers import normalize_district_key


def build_top_regions_bar_chart(
    df: pd.DataFrame,
    metric: str = "store_count",
    title: str = "Top 5 Regions by Store Count",
    dark_mode: bool = True,
) -> go.Figure:
    """Build a compact horizontal bar chart for the right-hand KPI panel."""
    title_col = "#E2E8F0" if dark_mode else "#0F172A"
    tick_col = "#94A3B8" if dark_mode else "#475569"
    yaxis_col = "#CBD5E1" if dark_mode else "#1E293B"
    grid_col = "rgba(148, 163, 184, 0.12)" if dark_mode else "rgba(100, 116, 139, 0.18)"

    if df is None or df.empty:
        fig = go.Figure()
        fig.update_layout(
            title=dict(text=title, font=dict(size=13, color=title_col), x=0),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color=tick_col),
            height=240,
            annotations=[
                dict(
                    text="No stores match current filters",
                    showarrow=False,
                    font=dict(color=tick_col, size=12),
                )
            ],
        )
        return fig

    y_col = "public_share_pct" if metric == "lowest_public_share" else "store_count"
    bar_color = "#F97316" if metric == "lowest_public_share" else "#10B981"
    label_suffix = "%" if metric == "lowest_public_share" else ""

    plot_df = df.iloc[::-1].copy()
    max_val = float(plot_df[y_col].max()) if not plot_df.empty else 1.0
    fig = go.Figure(
        go.Bar(
            x=plot_df[y_col],
            y=plot_df["region"],
            orientation="h",
            marker=dict(color=bar_color, line=dict(width=0)),
            text=[f"{v:.1f}{label_suffix}" if label_suffix else f"{int(v):,}" for v in plot_df[y_col]],
            textposition="outside",
            cliponaxis=False,
            textfont=dict(color=title_col, size=11),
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
        title=dict(text=title, font=dict(size=13, color=title_col), x=0),
        height=250,
        margin=dict(l=6, r=48, t=34, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(
            range=[0, max_val * 1.22],
            showgrid=True,
            gridcolor=grid_col,
            zeroline=False,
            tickfont=dict(color=tick_col, size=10),
        ),
        yaxis=dict(
            tickfont=dict(color=yaxis_col, size=11),
            automargin=True,
        ),
    )
    return fig


def build_state_choropleth(
    state_df: pd.DataFrame,
    states_geojson: dict[str, Any],
    metric_col: str,
    metric_label: str,
    dark_mode: bool = True,
) -> go.Figure:
    """Build a state-level Plotly choropleth using unified India GeoJSON boundaries."""
    canvas_bg = DARK_CANVAS_BG if dark_mode else LIGHT_CANVAS_BG
    font_col = "#F1F5F9" if dark_mode else "#0F172A"
    sub_col = "#CBD5E1" if dark_mode else "#334155"
    line_col = "#475569" if dark_mode else "#94A3B8"
    cb_bg = "rgba(15, 23, 42, 0.7)" if dark_mode else "rgba(255, 255, 255, 0.85)"

    if state_df is None or state_df.empty:
        fig = go.Figure()
        fig.update_layout(
            paper_bgcolor=canvas_bg,
            plot_bgcolor=canvas_bg,
            font=dict(color=sub_col),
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
        bgcolor=canvas_bg,
    )
    fig.update_traces(
        marker_line_color=line_col,
        marker_line_width=0.6,
    )
    fig.update_layout(
        height=600,
        margin=dict(l=0, r=0, t=12, b=0),
        paper_bgcolor=canvas_bg,
        plot_bgcolor=canvas_bg,
        coloraxis_colorbar=dict(
            title=dict(text=metric_label, font=dict(color=font_col, size=12)),
            tickfont=dict(color=sub_col, size=11),
            bgcolor=cb_bg,
        ),
        font=dict(color=font_col),
    )
    return fig


def build_district_choropleth(
    district_df: pd.DataFrame,
    state_geojson: dict[str, Any],
    metric_col: str,
    metric_label: str,
    dark_mode: bool = True,
) -> go.Figure:
    """Build a district-level Plotly choropleth for a single state."""
    canvas_bg = DARK_CANVAS_BG if dark_mode else LIGHT_CANVAS_BG
    font_col = "#F1F5F9" if dark_mode else "#0F172A"
    sub_col = "#CBD5E1" if dark_mode else "#334155"
    line_col = "#475569" if dark_mode else "#94A3B8"
    cb_bg = "rgba(15, 23, 42, 0.7)" if dark_mode else "rgba(255, 255, 255, 0.85)"

    features = state_geojson.get("features", []) if state_geojson else []
    if not features:
        fig = go.Figure()
        fig.update_layout(
            paper_bgcolor=canvas_bg,
            plot_bgcolor=canvas_bg,
            font=dict(color=sub_col),
            height=580,
            annotations=[dict(text="No district polygons found for this state", showarrow=False)],
        )
        return fig

    color_scale = "Emrld" if metric_col in {"public_count", "public_share_pct"} else "Tealgrn"
    if metric_col == "private_count":
        color_scale = "Oranges"

    poly_features = []
    poly_rows = []
    for idx, feat in enumerate(features):
        props = dict(feat.get("properties", {}))
        poly_id = str(idx)
        dist_name = str(props.get("district_name") or props.get("district") or "Unknown").strip()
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
                "district": dist_name,
                "_key": normalize_district_key(dist_name),
            }
        )

    choro_geo = {"type": "FeatureCollection", "features": poly_features}
    full_df = pd.DataFrame(poly_rows)
    if district_df is not None and not district_df.empty:
        agg = district_df.copy()
        agg["_key"] = agg["district"].map(normalize_district_key)
        agg = (
            agg.groupby("_key", as_index=False)
            .agg(
                total_stores=("total_stores", "sum"),
                public_count=("public_count", "sum"),
                private_count=("private_count", "sum"),
            )
        )
        agg["public_share_pct"] = (
            100.0 * agg["public_count"] / agg["total_stores"].replace(0, pd.NA)
        ).fillna(0.0).round(1)
        merged = full_df.merge(
            agg[["_key", "total_stores", "public_count", "private_count", "public_share_pct"]],
            on="_key",
            how="left",
        )
    else:
        merged = full_df.copy()
        for c in ("total_stores", "public_count", "private_count", "public_share_pct"):
            merged[c] = 0

    merged[metric_col] = merged[metric_col].fillna(0)
    merged["total_stores"] = merged["total_stores"].fillna(0).astype(int)
    merged["public_count"] = merged["public_count"].fillna(0).astype(int)
    merged["private_count"] = merged["private_count"].fillna(0).astype(int)
    merged["public_share_pct"] = merged["public_share_pct"].fillna(0.0)

    fig = px.choropleth(
        merged,
        geojson=choro_geo,
        locations="_poly_id",
        featureidkey="properties._poly_id",
        color=metric_col,
        color_continuous_scale=color_scale,
        hover_name="district",
        hover_data={
            "_poly_id": False,
            "_key": False,
            "district": False,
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
    fig.update_geos(fitbounds="locations", visible=False, bgcolor=canvas_bg)
    fig.update_traces(marker_line_color=line_col, marker_line_width=0.8)
    fig.update_layout(
        height=600,
        margin=dict(l=0, r=0, t=12, b=0),
        paper_bgcolor=canvas_bg,
        plot_bgcolor=canvas_bg,
        coloraxis_colorbar=dict(
            title=dict(text=metric_label, font=dict(color=font_col, size=12)),
            tickfont=dict(color=sub_col, size=11),
            bgcolor=cb_bg,
        ),
        font=dict(color=font_col),
    )
    return fig
