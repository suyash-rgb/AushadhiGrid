"""PyDeck multi-layer map & 3D HexagonLayer builders."""

from __future__ import annotations

import base64
import json
from typing import Any

import pandas as pd
import pydeck as pdk

from src.config import DARK_CANVAS_BG, DEFAULT_VIEW, LIGHT_CANVAS_BG


def _blank_maplibre_style_uri(bg_hex: str) -> str:
    """Minimal inline MapLibre v8 style as a data URI string (zero external tiles/borders)."""
    style_obj = {
        "version": 8,
        "sources": {},
        "layers": [
            {
                "id": "ag-background",
                "type": "background",
                "paint": {"background-color": bg_hex},
            }
        ],
    }
    encoded = base64.b64encode(json.dumps(style_obj).encode("utf-8")).decode("ascii")
    return f"data:application/json;base64,{encoded}"

def _map_tooltip(dark_mode: bool = True) -> dict[str, Any]:
    if dark_mode:
        title_col, sub_col, meta_col = "#F8FAFC", "#CBD5E1", "#94A3B8"
        bg, border = "#0F172A", "#334155"
    else:
        title_col, sub_col, meta_col = "#0F172A", "#334155", "#64748B"
        bg, border = "#FFFFFF", "#CBD5E1"
    return {
        "html": (
            "<div style='font-family:sans-serif;line-height:1.35;'>"
            f"<div style='font-weight:700;font-size:13px;color:{title_col};'>{{tooltip_title}}</div>"
            f"<div style='font-size:12px;color:{sub_col};margin-top:2px;'>{{tooltip_subtitle}}</div>"
            f"<div style='font-size:11px;color:{meta_col};margin-top:3px;'>{{tooltip_meta}}</div>"
            "</div>"
        ),
        "style": {
            "backgroundColor": bg,
            "color": title_col,
            "border": f"1px solid {border}",
            "borderRadius": "6px",
            "padding": "8px 10px",
        },
    }


def _basemap_kwargs(use_carto_tiles: bool, dark_mode: bool = True) -> dict[str, Any]:
    if use_carto_tiles:
        return {"map_provider": "carto", "map_style": "dark" if dark_mode else "light"}
    bg_hex = DARK_CANVAS_BG if dark_mode else LIGHT_CANVAS_BG
    return {"map_provider": None, "map_style": _blank_maplibre_style_uri(bg_hex)}


def build_multi_layer_deck(
    stores_df: pd.DataFrame,
    states_geojson: dict[str, Any] | None,
    districts_geojson: dict[str, Any] | None,
    rwi_df: pd.DataFrame | dict[str, Any] | None,
    degurba_geojson: dict[str, Any] | None,
    slum_geojson: dict[str, Any] | None,
    visible_layers: set[str],
    nin_df: pd.DataFrame | None = None,
    show_nin: bool = False,
    view_state_dict: dict[str, float] | None = None,
    use_carto_tiles: bool = False,
    dark_mode: bool = True,
) -> pdk.Deck:
    """Build the bottom-to-top PyDeck layer stack for Tab 1."""
    layers: list[pdk.Layer] = []
    vs = view_state_dict or DEFAULT_VIEW

    has_rwi_polys = (
        "Relative Wealth Index (RWI)" in visible_layers
        and isinstance(rwi_df, dict)
        and bool(rwi_df.get("features"))
    )

    if dark_mode:
        state_fill = [30, 41, 59, 45 if not use_carto_tiles else 20]
        state_line = [148, 163, 184, 190]
        dist_line = [100, 116, 139, 175]
        pin_outline = [15, 23, 42, 160]
    else:
        state_fill = [226, 232, 240, 150 if not use_carto_tiles else 20]
        state_line = [71, 85, 105, 200]
        dist_line = [100, 116, 139, 145]
        pin_outline = [255, 255, 255, 200]

    # 1. Socio-Economic Layer — Meta RWI Polygons (rendered under borders for crisp outlines)
    if has_rwi_polys:
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                id="rwi_layer",
                data=rwi_df,
                stroked=False,
                filled=True,
                get_fill_color="properties.fill_color",
                pickable=True,
            )
        )
    elif "Relative Wealth Index (RWI)" in visible_layers and isinstance(rwi_df, pd.DataFrame) and not rwi_df.empty:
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

    # 2. Base Layer — India State Boundaries
    if "State Borders" in visible_layers and states_geojson is not None:
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                id="state_borders",
                data=states_geojson,
                stroked=True,
                filled=not has_rwi_polys,
                get_fill_color=state_fill,
                get_line_color=state_line,
                line_width_min_pixels=1,
                pickable=not has_rwi_polys,
                auto_highlight=False,
            )
        )

    # 3. District Boundary Overlay (when a single state is selected)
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
                get_line_color=dist_line,
                line_width_min_pixels=1,
                pickable=False,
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

    # 5b. Govt Health Facilities (NIN) — secondary layer controlled by toggle
    if show_nin and nin_df is not None and not nin_df.empty:
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                id="nin_facilities",
                data=nin_df,
                get_position="[lon, lat]",
                get_fill_color="color",
                get_radius=2500,
                radius_min_pixels=1.5,
                radius_max_pixels=5,
                pickable=True,
                stroked=False,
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
                get_line_color=pin_outline,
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
        tooltip=_map_tooltip(dark_mode),
        **_basemap_kwargs(use_carto_tiles, dark_mode),
    )


def build_hexagon_deck(
    stores_df: pd.DataFrame,
    states_geojson: dict[str, Any] | None,
    radius: int = 12000,
    elevation_scale: int = 120,
    view_state_dict: dict[str, float] | None = None,
    use_carto_tiles: bool = False,
    dark_mode: bool = True,
) -> pdk.Deck:
    """Build the 3D HexagonLayer density map for Tab 2."""
    layers: list[pdk.Layer] = []
    vs = view_state_dict or DEFAULT_VIEW

    if states_geojson is not None:
        hex_fill = (
            [30, 41, 59, 45 if not use_carto_tiles else 15]
            if dark_mode
            else [226, 232, 240, 150 if not use_carto_tiles else 15]
        )
        hex_line = [148, 163, 184, 150] if dark_mode else [71, 85, 105, 180]
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                id="hex_state_borders",
                data=states_geojson,
                stroked=True,
                filled=True,
                get_fill_color=hex_fill,
                get_line_color=hex_line,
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

    hex_tip_bg = "#0F172A" if dark_mode else "#FFFFFF"
    hex_tip_fg = "#F1F5F9" if dark_mode else "#0F172A"
    hex_tip_border = "#334155" if dark_mode else "#CBD5E1"

    return pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        tooltip={
            "html": "<b>Stores in Hexbin:</b> {elevationValue}",
            "style": {
                "backgroundColor": hex_tip_bg,
                "color": hex_tip_fg,
                "border": f"1px solid {hex_tip_border}",
                "borderRadius": "6px",
            },
        },
        **_basemap_kwargs(use_carto_tiles, dark_mode),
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

    # Prefer pharmacy_pins, then nin_facilities, over background polygons
    for layer_id in (
        "pharmacy_pins",
        "nin_facilities",
        "slum_layer",
        "degurba_layer",
        "rwi_layer",
        "state_borders",
    ):
        items = objects.get(layer_id)
        if items:
            first = items[0]
            if isinstance(first, dict):
                return {"layer_id": layer_id, "data": first}

    for layer_id, items in objects.items():
        if items and isinstance(items[0], dict):
            return {"layer_id": layer_id, "data": items[0]}
    return None
