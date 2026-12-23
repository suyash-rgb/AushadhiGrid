"""Sidebar controls, cascading filters, layer hints, and legends."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import streamlit as st

from src.analytics import get_filter_options, get_nin_facility_types
from src.config import (
    APP_TITLE,
    CHAIN_COLORS,
    CITY_DEEP_DIVES,
    DEFAULT_CHAIN_COLOR,
    NIN_FACILITY_COLORS,
    WEALTH_BANDS,
    WEALTH_BAND_COLORS,
    rgba_to_hex,
)
from src.data_loader import DataSource, resolve_nin_parquet
from src.ui.theme import inject_theme_css

ALL_LAYER_OPTIONS = [
    "State Borders",
    "District Borders (when state selected)",
    "Pharmacy Pins",
    "Relative Wealth Index (RWI)",
    "Settlement Zones (DEGURBA)",
    "Slum Boundaries (City Deep-Dive)",
]
DEFAULT_LAYERS = [
    "State Borders",
    "District Borders (when state selected)",
    "Relative Wealth Index (RWI)",
    "Pharmacy Pins",
]


@dataclass
class SidebarState:
    dark_mode: bool
    use_carto_tiles: bool
    visible_layers: set[str]
    show_nin: bool
    nin_parquet_path: str | None
    city_deep_dive: str
    selected_state: str
    selected_district: str
    selected_sector: str
    selected_chains: list[str]
    selected_zones: list[str] | None
    selected_wealth_bands: list[str] | None
    selected_nin_types: list[str] | None


def _reset_filters(
    default_chains: list[str],
    default_zones: list[str],
    default_bands: list[str],
) -> None:
    st.session_state["ag_city_deep_dive"] = "All India"
    st.session_state["ag_state"] = "All"
    st.session_state["ag_district"] = "All"
    st.session_state["ag_sector"] = "All"
    st.session_state["ag_chains"] = default_chains
    if default_zones:
        st.session_state["ag_zones"] = default_zones
    if default_bands:
        st.session_state["ag_wealth_bands"] = default_bands
    if "ag_nin_types" in st.session_state:
        st.session_state["ag_nin_types"] = []


def render_sidebar(
    source: DataSource,
    layer_status: dict[str, Any],
) -> SidebarState:
    """Render sidebar controls and return the active filter/layer state."""
    with st.sidebar:
        st.markdown(f"### {APP_TITLE} Controls")

        theme_choice = st.radio(
            "Appearance",
            options=["Dark", "Light"],
            horizontal=True,
            key="ag_theme",
        )
        dark_mode = theme_choice == "Dark"
        inject_theme_css(dark_mode)

        basemap_mode = st.radio(
            "Basemap Mode",
            options=["Unified India Borders (Offline)", "Carto Basemap Tiles"],
            index=0,
            help=(
                "Offline GeoJSON canvas keeps unified Indian borders consistent "
                "without external tile conflicts."
            ),
        )
        use_carto_tiles = basemap_mode == "Carto Basemap Tiles"

        visible_layers_list = st.multiselect(
            "Visible Layers",
            options=ALL_LAYER_OPTIONS,
            default=DEFAULT_LAYERS,
        )
        visible_layers = set(visible_layers_list)

        show_nin = st.toggle(
            "Show Govt Health Facilities (NIN)",
            value=False,
            key="ag_show_nin",
            help="Secondary reference layer: 165k+ government health facilities from NIN.",
        )
        nin_parquet_path = resolve_nin_parquet() if show_nin else None

        city_deep_dive = st.selectbox(
            "City Deep-Dive",
            options=["All India"] + list(CITY_DEEP_DIVES.keys()),
            key="ag_city_deep_dive",
            help="Zoom directly into supported metros and enable optional municipal slum polygons.",
        )

        st.divider()
        st.markdown("#### Global Filters")

        opts_base = get_filter_options(source.parquet_path, tuple(source.columns), selected_state="All")
        selected_state = st.selectbox(
            "State",
            options=["All"] + opts_base["states"],
            key="ag_state",
        )

        opts_state = get_filter_options(
            source.parquet_path, tuple(source.columns), selected_state=selected_state
        )
        district_options = ["All"] + opts_state["districts"]
        if st.session_state.get("ag_district") not in district_options:
            st.session_state["ag_district"] = "All"
        selected_district = st.selectbox(
            "District",
            options=district_options,
            key="ag_district",
            disabled=(selected_state == "All"),
        )

        selected_sector = st.selectbox(
            "Sector",
            options=["All", "Public", "Private"],
            key="ag_sector",
        )

        available_chains = opts_base["chains"]
        if "ag_chains" not in st.session_state:
            st.session_state["ag_chains"] = available_chains
        selected_chains = st.multiselect(
            "Chain",
            options=available_chains,
            key="ag_chains",
        )

        selected_zones: list[str] | None = None
        if opts_base["zone_classes"]:
            if "ag_zones" not in st.session_state:
                st.session_state["ag_zones"] = opts_base["zone_classes"]
            selected_zones = st.multiselect(
                "Settlement Zone",
                options=opts_base["zone_classes"],
                key="ag_zones",
            )

        selected_wealth_bands: list[str] | None = None
        ordered_bands = [b for b in WEALTH_BANDS if b in opts_base["wealth_bands"]]
        if ordered_bands:
            if "ag_wealth_bands" not in st.session_state:
                st.session_state["ag_wealth_bands"] = ordered_bands
            selected_wealth_bands = st.multiselect(
                "Wealth Band (RWI)",
                options=ordered_bands,
                key="ag_wealth_bands",
            )

        selected_nin_types: list[str] | None = None
        if show_nin and nin_parquet_path:
            nin_types = get_nin_facility_types(nin_parquet_path)
            chosen_nin = st.multiselect(
                "Govt Facility Type (blank = all)",
                options=nin_types,
                default=[],
                key="ag_nin_types",
            )
            selected_nin_types = chosen_nin if chosen_nin else None

        st.button(
            "Reset Filters",
            width="stretch",
            on_click=_reset_filters,
            args=(available_chains, opts_base["zone_classes"], ordered_bands),
        )

        # Non-blocking layer availability hints
        if "Relative Wealth Index (RWI)" in visible_layers and not layer_status["rwi"]:
            st.caption(
                "ℹ️ RWI layer not downloaded yet. Run `python scripts/fetch_geo_layers.py` "
                "to create `data/geo/india_rwi.parquet`."
            )
        if "Settlement Zones (DEGURBA)" in visible_layers and not layer_status["degurba"]:
            st.caption(
                "ℹ️ Place simplified Copernicus GHSL polygons at "
                "`data/geo/india_degurba_zones.geojson` to enable DEGURBA shading."
            )
        if "Slum Boundaries (City Deep-Dive)" in visible_layers:
            if city_deep_dive == "All India":
                st.caption("ℹ️ Choose a City Deep-Dive metro to inspect municipal slum polygons.")
            elif not layer_status["slums"].get(city_deep_dive, False):
                slug = CITY_DEEP_DIVES[city_deep_dive]["slug"]
                st.caption(
                    f"ℹ️ Place slum GeoJSON at `data/geo/slums/{slug}.geojson` "
                    f"to display {city_deep_dive} polygons."
                )

        st.divider()
        st.markdown("#### Chain Legend")
        legend_items = selected_chains if selected_chains else available_chains
        for ch in legend_items:
            hex_col = rgba_to_hex(CHAIN_COLORS.get(ch, DEFAULT_CHAIN_COLOR))
            sector_tag = "Public" if ch == "Jan Aushadhi" else "Private"
            st.markdown(
                f"<div class='ag-legend-row'>"
                f"<span class='ag-swatch' style='background:{hex_col};'></span>"
                f"<span>{ch} <span style='color:#64748B;'>({sector_tag})</span></span>"
                f"</div>",
                unsafe_allow_html=True,
            )

        if show_nin and nin_parquet_path:
            st.markdown("#### Govt Facilities (NIN)")
            nin_legend = [
                ("District / Major Hospital", NIN_FACILITY_COLORS["District Hospital"]),
                ("Community Health Center", NIN_FACILITY_COLORS["Community Health Center"]),
                ("Primary / Urban Health Centre", NIN_FACILITY_COLORS["Primary Health Centre"]),
                ("SubCentre", NIN_FACILITY_COLORS["SubCentre"]),
            ]
            for label, rgba in nin_legend:
                st.markdown(
                    f"<div class='ag-legend-row'>"
                    f"<span class='ag-swatch' style='background:{rgba_to_hex(rgba)};'></span>"
                    f"<span>{label}</span>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

        if "Relative Wealth Index (RWI)" in visible_layers and layer_status["rwi"]:
            st.markdown("#### RWI Scale")
            for band in WEALTH_BANDS:
                hex_col = rgba_to_hex(WEALTH_BAND_COLORS[band])
                st.markdown(
                    f"<div class='ag-legend-row'>"
                    f"<span class='ag-swatch' style='background:{hex_col};'></span>"
                    f"<span>{band}</span>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    return SidebarState(
        dark_mode=dark_mode,
        use_carto_tiles=use_carto_tiles,
        visible_layers=visible_layers,
        show_nin=show_nin,
        nin_parquet_path=nin_parquet_path,
        city_deep_dive=city_deep_dive,
        selected_state=selected_state,
        selected_district=selected_district,
        selected_sector=selected_sector,
        selected_chains=selected_chains,
        selected_zones=selected_zones,
        selected_wealth_bands=selected_wealth_bands,
        selected_nin_types=selected_nin_types,
    )
