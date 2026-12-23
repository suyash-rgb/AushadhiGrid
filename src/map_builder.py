"""PyDeck multi-layer map & 3D HexagonLayer builders."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pydeck as pdk

from src.config import DEFAULT_VIEW

MAP_TOOLTIP = {
    "html": (
        "<div style='font-family:sans-serif;line-height:1.35;'>"
        "<div style='font-weight:700;font-size:13px;color:#F8FAFC;'>{tooltip_title}</div>"
        "<div style='font-size:12px;color:#CBD5E1;margin-top:2px;'>{tooltip_subtitle}</div>"
        "<div style='font-size:11px;color:#94A3B8;margin-top:3px;'>{tooltip_meta}</div>"
        "</div>"
    ),
    "style": {
        "backgroundColor": "#0F172A",
        "color": "#F1F5F9",
        "border": "1px solid #334155",
        "borderRadius": "6px",
        "padding": "8px 10px",
    },
}


def _basemap_kwargs(use_carto_dark: bool) -> dict[str, Any]:
    if use_carto_dark:
        return {"map_provider": "carto", "map_style": "dark"}
    return {"map_provider": None, "map_style": None}


def build_multi_layer_deck(
    stores_df: pd.DataFrame,
    states_geojson: dict[str, Any] | None,
    districts_geojson: dict[str, Any] | None,
    rwi_df: pd.DataFrame | None,
    degurba_geojson: dict[str, Any] | None,
    slum_geojson: dict[str, Any] | None,
    visible_layers: set[str],
    view_state_dict: dict[str, float] | None = None,
    use_carto_dark: bool = False,
) -> pdk.Deck:
    """Build the bottom-to-top PyDeck layer stack for Tab 1."""
    layers: list[pdk.Layer] = []
    vs = view_state_dict or DEFAULT_VIEW

    # 1. Base Layer — India State Boundaries
    if "State Borders" in visible_layers and states_geojson is not None:
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                id="state_borders",
                data=states_geojson,
                stroked=True,
                filled=True,
                get_fill_color=[30, 41, 59, 45 if not use_carto_dark else 20],
                get_line_color=[148, 163, 184, 190],
                line_width_min_pixels=1,
                pickable=True,
                auto_highlight=True,
                highlight_color=[16, 185, 129, 40],
            )
        )

    # 2. District Boundary Overlay (when a single state is selected)
    if (
        "District Borders (when state selected)" in visible_layers
        and districts_geojson is not None
    ):
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                id="district_borders",
                data=districts_geojson,
                stroked=True,
                filled=False,
                get_line_color=[100, 116, 139, 175],
                line_width_min_pixels=1,
                pickable=False,
            )
        )

    # 3. Middle Layer A — Meta Relative Wealth Index (RWI)
    if "Relative Wealth Index (RWI)" in visible_layers and rwi_df is not None and not rwi_df.empty:
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                id="rwi_layer",
                data=rwi_df,
                get_position="[longitude, latitude]",
                get_fill_color="color",
                get_radius=4500,
                radius_min_pixels=2,
                radius_max_pixels=6,
                pickable=True,
                stroked=False,
            )
        )

    # 4. Middle Layer B — Copernicus GHSL / DEGURBA Settlement Zones
    if "Settlement Zones (DEGURBA)" in visible_layers and degurba_geojson is not None:
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                id="degurba_layer",
                data=degurba_geojson,
                stroked=False,
                filled=True,
                get_fill_color="properties.fill_color",
                pickable=True,
            )
        )

    # 5. Middle Layer C — City Deep-Dive Slum Boundaries
    if "Slum Boundaries (City Deep-Dive)" in visible_layers and slum_geojson is not None:
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                id="slum_layer",
                data=slum_geojson,
                stroked=True,
                filled=True,
                get_fill_color=[225, 29, 72, 65],
                get_line_color=[244, 63, 94, 210],
                line_width_min_pixels=1.5,
                pickable=True,
            )
        )

    # 6. Top Layer — Pharmacy Stores
    if "Pharmacy Pins" in visible_layers and stores_df is not None and not stores_df.empty:
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                id="pharmacy_pins",
                data=stores_df,
                get_position="[lon, lat]",
                get_fill_color="color",
                get_radius=3500,
                radius_min_pixels=2,
                radius_max_pixels=7,
                pickable=True,
                auto_highlight=True,
                stroked=True,
                get_line_color=[15, 23, 42, 160],
                line_width_min_pixels=0.5,
            )
        )

    view_state = pdk.ViewState(
        latitude=float(vs["latitude"]),
        longitude=float(vs["longitude"]),
        zoom=float(vs["zoom"]),
        pitch=0,
        bearing=0,
    )

    return pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        tooltip=MAP_TOOLTIP,
        **_basemap_kwargs(use_carto_dark),
    )


def build_hexagon_deck(
    stores_df: pd.DataFrame,
    states_geojson: dict[str, Any] | None,
    radius: int = 12000,
    elevation_scale: int = 120,
    view_state_dict: dict[str, float] | None = None,
    use_carto_dark: bool = False,
) -> pdk.Deck:
    """Build the 3D HexagonLayer density map for Tab 2."""
    layers: list[pdk.Layer] = []
    vs = view_state_dict or DEFAULT_VIEW

    if states_geojson is not None:
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                id="hex_state_borders",
                data=states_geojson,
                stroked=True,
                filled=True,
                get_fill_color=[30, 41, 59, 45 if not use_carto_dark else 15],
                get_line_color=[148, 163, 184, 150],
                line_width_min_pixels=1,
                pickable=False,
            )
        )

    if stores_df is not None and not stores_df.empty:
        layers.append(
            pdk.Layer(
                "HexagonLayer",
                id="density_hex",
                data=stores_df[["lon", "lat"]],
                get_position="[lon, lat]",
                radius=int(radius),
                elevation_scale=int(elevation_scale),
                elevation_range=[0, 2500],
                extruded=True,
                pickable=True,
                auto_highlight=True,
                coverage=0.88,
                color_range=[
                    [15, 118, 110],
                    [16, 185, 129],
                    [250, 204, 21],
                    [249, 115, 22],
                    [239, 68, 68],
                ],
            )
        )

    view_state = pdk.ViewState(
        latitude=float(vs["latitude"]),
        longitude=float(vs["longitude"]),
        zoom=float(vs["zoom"]),
        pitch=45,
        bearing=12,
    )

    return pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        tooltip={
            "html": "<b>Stores in Hexbin:</b> {elevationValue}",
            "style": {
                "backgroundColor": "#0F172A",
                "color": "#F1F5F9",
                "border": "1px solid #334155",
                "borderRadius": "6px",
            },
        },
        **_basemap_kwargs(use_carto_dark),
    )


def parse_pydeck_selection(event: Any) -> dict[str, Any] | None:
    """Safely extract the first selected object from Streamlit's pydeck selection event."""
    if event is None:
        return None

    selection = getattr(event, "selection", None)
    if selection is None and isinstance(event, dict):
        selection = event.get("selection")
    if not selection:
        return None

    objects = getattr(selection, "objects", None)
    if objects is None and isinstance(selection, dict):
        objects = selection.get("objects")
    if not objects:
        return None

    # Prefer pharmacy_pins over background polygons if multiple layers returned
    for layer_id in ("pharmacy_pins", "slum_layer", "degurba_layer", "rwi_layer", "state_borders"):
        items = objects.get(layer_id)
        if items:
            first = items[0]
            if isinstance(first, dict):
                return {"layer_id": layer_id, "data": first}

    for layer_id, items in objects.items():
        if items and isinstance(items[0], dict):
            return {"layer_id": layer_id, "data": items[0]}
    return None
