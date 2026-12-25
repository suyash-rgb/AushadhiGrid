"""AushadhiGrid — Interactive Geospatial Analytics Dashboard (Phase 1 Baseline)."""

from __future__ import annotations

import streamlit as st

from src.analytics import (
    compute_kpis,
    count_filtered_nin_facilities,
    get_filtered_nin_facilities,
    get_filtered_stores,
)
from src.config import CITY_DEEP_DIVES, DEFAULT_VIEW, LOGO_PATH
from src.data_loader import get_optional_nin_parquet, resolve_store_source
from src.geo_layers import (
    compute_state_view,
    get_layer_availability,
    load_degurba_geojson,
    load_india_states_geojson,
    load_rwi_zones_geojson,
    load_slum_geojson,
    load_state_districts_geojson,
)
from src.ui.components import render_header, render_loading_overlay, render_loading_shield
from src.ui.sidebar import render_sidebar
from src.ui.tabs import (
    render_choropleth_tab,
    render_density_tab,
    render_explorer_tab,
    render_roadmap_tab,
    render_state_deep_dive_tab,
)

st.set_page_config(
    page_title="AushadhiGrid — India Pharmacy Access",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main() -> None:
    shield_slot = st.empty()
    loader_slot = st.empty()
    is_initial_load = not st.session_state.get("ag_initialized", False)
    if is_initial_load:
        dark_pref = st.session_state.get("ag_dark_mode", False)
        render_loading_shield(shield_slot, dark_mode=dark_pref)
        render_loading_overlay(loader_slot, dark_mode=dark_pref)

    source = resolve_store_source()
    if source is None:
        loader_slot.empty()
        shield_slot.empty()
        st.error(
            "No real pharmacy dataset could be loaded (local `data/private/` is empty and "
            "Kaggle datasets could not be reached)."
        )
        st.stop()
    layer_status = get_layer_availability()
    states_geojson = load_india_states_geojson()

    sidebar = render_sidebar(source, layer_status)
    nin_path = sidebar.nin_parquet_path or get_optional_nin_parquet()
    render_header(source, layer_status, dark_mode=sidebar.dark_mode)

    # Resolve camera view, optional bbox, and lazy-loaded layers
    bbox = None
    view_state = dict(DEFAULT_VIEW)
    slum_geojson = None

    if sidebar.city_deep_dive != "All India":
        city_meta = CITY_DEEP_DIVES[sidebar.city_deep_dive]
        view_state = {
            "latitude": city_meta["lat"],
            "longitude": city_meta["lon"],
            "zoom": city_meta["zoom"],
        }
        bbox = city_meta["bbox"]
        if "Slum Boundaries (City Deep-Dive)" in sidebar.visible_layers:
            slum_geojson = load_slum_geojson(sidebar.city_deep_dive)
    elif sidebar.selected_state != "All":
        view_state = compute_state_view(sidebar.selected_state, states_geojson)

    filters = {
        "state": sidebar.selected_state if sidebar.city_deep_dive == "All India" else "All",
        "district": sidebar.selected_district if sidebar.city_deep_dive == "All India" else "All",
        "sector": sidebar.selected_sector,
        "chains": sidebar.selected_chains,
        "zone_classes": sidebar.selected_zones,
        "wealth_bands": sidebar.selected_wealth_bands,
        "bbox": bbox,
    }

    districts_geojson = (
        load_state_districts_geojson(sidebar.selected_state)
        if (
            sidebar.selected_state != "All"
            and sidebar.city_deep_dive == "All India"
            and "District Borders (when state selected)" in sidebar.visible_layers
        )
        else None
    )

    rwi_df = None
    if "Relative Wealth Index (RWI)" in sidebar.visible_layers and layer_status["rwi"]:
        state_filter = sidebar.selected_state if sidebar.city_deep_dive == "All India" else None
        rwi_df = load_rwi_zones_geojson(state_name=state_filter)

    degurba_geojson = (
        load_degurba_geojson()
        if "Settlement Zones (DEGURBA)" in sidebar.visible_layers and layer_status["degurba"]
        else None
    )

    nin_df = None
    nin_total_count = None
    if sidebar.show_nin and sidebar.nin_parquet_path:
        nin_max = 35000 if (sidebar.selected_state != "All" or bbox is not None) else 18000
        nin_total_count = count_filtered_nin_facilities(
            sidebar.nin_parquet_path,
            filters,
            facility_types=sidebar.selected_nin_types,
        )
        nin_df = get_filtered_nin_facilities(
            sidebar.nin_parquet_path,
            filters,
            facility_types=sidebar.selected_nin_types,
            max_points=nin_max,
        )

    kpis = compute_kpis(source.parquet_path, filters, source.columns)
    national_kpis = compute_kpis(
        source.parquet_path,
        {k: v for k, v in filters.items() if k not in {"state", "district", "bbox"}},
        source.columns,
    )
    stores_df = get_filtered_stores(source.parquet_path, filters, source.columns)

    tab_explorer, tab_state, tab_3d, tab_choropleth, tab_roadmap = st.tabs(
        [
            "🗺️ Multi-Layer Explorer",
            "📍 State Deep-Dive",
            "⬢ 3D Access Density",
            "🇮🇳 Regional Choropleth",
            "🧪 Analytical Modules (Roadmap)",
        ]
    )

    with tab_explorer:
        render_explorer_tab(
            source=source,
            sidebar=sidebar,
            filters=filters,
            kpis=kpis,
            stores_df=stores_df,
            states_geojson=states_geojson,
            districts_geojson=districts_geojson,
            rwi_df=rwi_df,
            degurba_geojson=degurba_geojson,
            slum_geojson=slum_geojson,
            view_state=view_state,
            nin_df=nin_df,
            nin_total_count=nin_total_count,
        )

    with tab_state:
        render_state_deep_dive_tab(
            source=source,
            sidebar=sidebar,
            base_filters=filters,
            national_total_stores=national_kpis["total_stores"],
            states_geojson=states_geojson,
        )

    with tab_3d:
        render_density_tab(
            stores_df=stores_df,
            states_geojson=states_geojson,
            kpis=kpis,
            view_state=view_state,
            use_carto_tiles=sidebar.use_carto_tiles,
            dark_mode=sidebar.dark_mode,
        )

    with tab_choropleth:
        render_choropleth_tab(
            source=source,
            filters=filters,
            states_geojson=states_geojson,
            dark_mode=sidebar.dark_mode,
        )

    with tab_roadmap:
        render_roadmap_tab(nin_path=nin_path)

    if is_initial_load:
        st.session_state["ag_initialized"] = True
        loader_slot.empty()
        shield_slot.empty()


if __name__ == "__main__":
    main()
