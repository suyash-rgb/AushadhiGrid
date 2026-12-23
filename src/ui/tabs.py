"""Main dashboard tab views with isolated @st.fragment interactions."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from src.analytics import (
    compute_kpis,
    get_district_breakdown,
    get_filter_options,
    get_filtered_nin_facilities,
    get_filtered_stores,
    get_state_choropleth_data,
    get_top_regions,
)
from src.charts import (
    build_district_choropleth,
    build_state_choropleth,
    build_top_regions_bar_chart,
)
from src.config import SLUM_DISCLAIMER
from src.data_loader import DataSource
from src.geo_layers import (
    compute_state_view,
    filter_state_geojson,
    get_geojson_districts_for_state,
    load_rwi_zones_geojson,
    normalize_district_key,
)
from src.map_builder import (
    build_hexagon_deck,
    build_multi_layer_deck,
    parse_pydeck_selection,
)
from src.ui.components import render_atlas_legend, render_selection_card
from src.ui.sidebar import SidebarState


def render_explorer_tab(
    source: DataSource,
    sidebar: SidebarState,
    filters: dict[str, Any],
    kpis: dict[str, Any],
    stores_df: pd.DataFrame,
    states_geojson: dict[str, Any] | None,
    districts_geojson: dict[str, Any] | None,
    rwi_df: pd.DataFrame | dict[str, Any] | None,
    degurba_geojson: dict[str, Any] | None,
    slum_geojson: dict[str, Any] | None,
    view_state: dict[str, float],
    nin_df: pd.DataFrame | None = None,
    nin_total_count: int | None = None,
) -> None:
    """Tab 1: Multi-Layer Explorer (3:1 map + KPIs/chart/selection card)."""
    map_col, panel_col = st.columns([3.0, 1])

    with map_col:
        deck = build_multi_layer_deck(
            stores_df=stores_df,
            states_geojson=states_geojson,
            districts_geojson=districts_geojson,
            rwi_df=rwi_df,
            degurba_geojson=degurba_geojson,
            slum_geojson=slum_geojson,
            visible_layers=sidebar.visible_layers,
            nin_df=nin_df,
            show_nin=sidebar.show_nin,
            view_state_dict=view_state,
            use_carto_tiles=sidebar.use_carto_tiles,
            dark_mode=sidebar.dark_mode,
        )
        event = st.pydeck_chart(
            deck,
            width="stretch",
            height=650,
            on_select="rerun",
            selection_mode="single-object",
            key="explorer_map",
        )

        basemap_label = (
            ("Carto Dark" if sidebar.dark_mode else "Carto Light")
            if sidebar.use_carto_tiles
            else "Offline Unified Borders"
        )
        active_tags = [
            f"Stores shown: {len(stores_df):,}",
            f"Basemap: {basemap_label}",
        ]
        if districts_geojson is not None:
            active_tags.append(f"Districts: {sidebar.selected_state}")
        if nin_df is not None and not nin_df.empty:
            active_tags.append(f"Govt facilities shown: {len(nin_df):,}")
        if isinstance(rwi_df, dict) and rwi_df.get("features"):
            active_tags.append(f"RWI zones: {len(rwi_df['features']):,} districts")
        elif isinstance(rwi_df, pd.DataFrame) and not rwi_df.empty:
            active_tags.append(f"RWI cells: {len(rwi_df):,}")
        if degurba_geojson is not None:
            active_tags.append("DEGURBA active")
        if slum_geojson is not None:
            active_tags.append(f"Slum GIS: {sidebar.city_deep_dive}")
        st.caption(" · ".join(active_tags))

        if (
            "Slum Boundaries (City Deep-Dive)" in sidebar.visible_layers
            and sidebar.city_deep_dive != "All India"
        ):
            st.caption(f"⚠️ {SLUM_DISCLAIMER}")

        render_atlas_legend(
            dark_mode=sidebar.dark_mode,
            show_rwi=("Relative Wealth Index (RWI)" in sidebar.visible_layers and rwi_df is not None),
            show_nin=sidebar.show_nin,
            active_chains=sidebar.selected_chains,
        )

    with panel_col:
        if nin_total_count is not None:
            st.metric("Govt Health Facilities (NIN)", f"{nin_total_count:,}")
        st.metric("Total Stores", f"{kpis['total_stores']:,}")
        st.metric(
            "Public : Private Ratio",
            kpis["ratio_str"],
            delta=f"{kpis['public_count']:,} Public · {kpis['private_count']:,} Private",
            delta_color="off",
        )
        st.metric("Private Share %", f"{kpis['private_share_pct']:.1f}%")
        if kpis["low_wealth_share_pct"] is not None:
            rural_note = (
                f"Rural: {kpis['rural_share_pct']:.1f}%"
                if kpis["rural_share_pct"] is not None
                else f"Districts: {kpis['covered_districts']}"
            )
            st.metric(
                "Low-Wealth Share % (RWI)",
                f"{kpis['low_wealth_share_pct']:.1f}%",
                delta=rural_note,
                delta_color="off",
            )
        else:
            st.metric("Covered Districts", f"{kpis['covered_districts']:,}")

        rank_mode = st.radio(
            "Top 5 Ranking",
            options=["Highest Store Count", "Lowest Public Share %"],
            horizontal=True,
            label_visibility="collapsed",
        )
        group_by = (
            "district"
            if (sidebar.selected_state != "All" or sidebar.city_deep_dive != "All India")
            else "state"
        )
        metric_key = (
            "lowest_public_share"
            if rank_mode == "Lowest Public Share %"
            else "store_count"
        )
        top_df = get_top_regions(
            source.parquet_path,
            filters,
            tuple(source.columns),
            group_by=group_by,
            metric=metric_key,
            limit=5,
        )
        chart_title = f"Top 5 {group_by.title()}s — {rank_mode}"
        st.plotly_chart(
            build_top_regions_bar_chart(
                top_df,
                metric=metric_key,
                title=chart_title,
                dark_mode=sidebar.dark_mode,
            ),
            width="stretch",
        )

        parsed_selection = parse_pydeck_selection(event)
        render_selection_card(parsed_selection, dark_mode=sidebar.dark_mode)


@st.fragment
def render_state_deep_dive_tab(
    source: DataSource,
    sidebar: SidebarState,
    base_filters: dict[str, Any],
    national_total_stores: int,
    states_geojson: dict[str, Any] | None,
) -> None:
    """Tab: Dedicated State-Wise Map & District Statistics (isolated fragment)."""
    opts = get_filter_options(source.parquet_path, tuple(source.columns), selected_state="All")
    available_states = opts["states"]
    if not available_states:
        st.info("No states available under the current dataset.")
        return

    default_state = (
        sidebar.selected_state
        if sidebar.selected_state != "All" and sidebar.selected_state in available_states
        else available_states[0]
    )

    ctrl_c1, ctrl_c2, ctrl_c3 = st.columns([1.4, 1.3, 1.3])
    with ctrl_c1:
        chosen_state = st.selectbox(
            "Select State / UT",
            options=available_states,
            index=available_states.index(default_state),
            key="ag_state_tab_select",
        )
    with ctrl_c2:
        view_mode = st.radio(
            "State Map Mode",
            options=["Pin Map (PyDeck)", "District Choropleth (Plotly)"],
            horizontal=True,
            key="ag_state_tab_view",
        )
    with ctrl_c3:
        metric_options = {
            "Total Stores": "total_stores",
            "Jan Aushadhi Count": "public_count",
            "Private Chains Count": "private_count",
            "Public Share %": "public_share_pct",
        }
        chosen_metric_label = st.selectbox(
            "Choropleth Metric",
            options=list(metric_options.keys()),
            disabled=(view_mode == "Pin Map (PyDeck)"),
            key="ag_state_tab_metric",
        )
        chosen_metric_col = metric_options[chosen_metric_label]

    state_filters = {
        k: v for k, v in base_filters.items() if k not in {"district", "bbox"}
    }
    state_filters["state"] = chosen_state

    state_kpis = compute_kpis(source.parquet_path, state_filters, tuple(source.columns))
    state_geo = filter_state_geojson(states_geojson, chosen_state)
    geo_districts = get_geojson_districts_for_state(states_geojson, chosen_state)
    dist_df = get_district_breakdown(
        source.parquet_path, chosen_state, state_filters, tuple(source.columns)
    )

    map_col, panel_col = st.columns([3.0, 1])

    with map_col:
        if view_mode == "Pin Map (PyDeck)":
            state_stores = get_filtered_stores(
                source.parquet_path, state_filters, tuple(source.columns)
            )
            state_nin_df = (
                get_filtered_nin_facilities(
                    sidebar.nin_parquet_path,
                    state_filters,
                    facility_types=sidebar.selected_nin_types,
                    max_points=35000,
                )
                if sidebar.show_nin and sidebar.nin_parquet_path
                else None
            )
            state_view = compute_state_view(chosen_state, states_geojson)
            state_rwi = (
                load_rwi_zones_geojson(state_name=chosen_state)
                if "Relative Wealth Index (RWI)" in sidebar.visible_layers
                else None
            )
            state_deck = build_multi_layer_deck(
                stores_df=state_stores,
                states_geojson=state_geo,
                districts_geojson=state_geo,
                rwi_df=state_rwi,
                degurba_geojson=None,
                slum_geojson=None,
                visible_layers=sidebar.visible_layers,
                nin_df=state_nin_df,
                show_nin=sidebar.show_nin,
                view_state_dict=state_view,
                use_carto_tiles=sidebar.use_carto_tiles,
                dark_mode=sidebar.dark_mode,
            )
            st.pydeck_chart(
                state_deck,
                width="stretch",
                height=620,
                key="state_deep_dive_map",
            )
            st.caption(
                f"{chosen_state}: {len(state_stores):,} stores across {len(geo_districts)} mapped districts"
            )
            render_atlas_legend(
                dark_mode=sidebar.dark_mode,
                show_rwi=("Relative Wealth Index (RWI)" in sidebar.visible_layers and state_rwi is not None),
                show_nin=sidebar.show_nin,
                active_chains=sidebar.selected_chains,
            )
        else:
            if state_geo is None:
                st.warning("India GeoJSON not found. Run `python scripts/fetch_geo_layers.py --skip-rwi`.")
            else:
                fig_dist = build_district_choropleth(
                    district_df=dist_df,
                    state_geojson=state_geo,
                    metric_col=chosen_metric_col,
                    metric_label=chosen_metric_label,
                    dark_mode=sidebar.dark_mode,
                )
                st.plotly_chart(fig_dist, width="stretch")

    with panel_col:
        st.metric(f"{chosen_state} Stores", f"{state_kpis['total_stores']:,}")
        share_pct = (
            (state_kpis["total_stores"] / national_total_stores) * 100.0
            if national_total_stores > 0
            else 0.0
        )
        st.metric("Share of India Stores", f"{share_pct:.1f}%")
        total_geo_dist = len(geo_districts) if geo_districts else state_kpis["covered_districts"]
        geo_key_set = {normalize_district_key(d) for d in geo_districts}
        data_key_set = (
            {normalize_district_key(d) for d in dist_df["district"].tolist()}
            if not dist_df.empty
            else set()
        )
        matched_geo_count = len(geo_key_set & data_key_set) if geo_districts else state_kpis["covered_districts"]
        extra_new_count = len(data_key_set - geo_key_set) if geo_districts else 0
        dist_delta = (
            f"{state_kpis['covered_districts']} in data (+{extra_new_count} newer)"
            if extra_new_count > 0
            else None
        )
        st.metric(
            "Districts Covered (Mapped)",
            f"{matched_geo_count} / {total_geo_dist}",
            delta=dist_delta,
            delta_color="off",
        )
        st.metric(
            "Public : Private Ratio",
            state_kpis["ratio_str"],
            delta=f"{state_kpis['public_count']:,} Public · {state_kpis['private_count']:,} Private",
            delta_color="off",
        )
        top_dist_df = get_top_regions(
            source.parquet_path,
            state_filters,
            tuple(source.columns),
            group_by="district",
            metric="store_count",
            limit=5,
        )
        st.plotly_chart(
            build_top_regions_bar_chart(
                top_dist_df,
                metric="store_count",
                title=f"Top 5 Districts — {chosen_state}",
                dark_mode=sidebar.dark_mode,
            ),
            width="stretch",
        )

    # Full District Breakdown Table (including 0-store districts)
    st.markdown(f"#### District-Wise Breakdown — {chosen_state}")
    if geo_districts:
        base_dist = pd.DataFrame({"district": geo_districts})
        base_dist["_key"] = base_dist["district"].map(normalize_district_key)
        if not dist_df.empty:
            dist_df_norm = dist_df.copy()
            dist_df_norm["_key"] = dist_df_norm["district"].map(normalize_district_key)
            dist_agg = (
                dist_df_norm.groupby("_key", as_index=False)
                .agg(
                    total_stores=("total_stores", "sum"),
                    public_count=("public_count", "sum"),
                    private_count=("private_count", "sum"),
                    unique_pincodes=("unique_pincodes", "sum"),
                )
            )
            dist_agg["public_share_pct"] = (
                100.0 * dist_agg["public_count"] / dist_agg["total_stores"].replace(0, pd.NA)
            ).fillna(0.0).round(1)

            table_df = base_dist.merge(dist_agg, on="_key", how="left")
            # Append any newer districts present in data that aren't in the GeoJSON
            unmatched = dist_df_norm.loc[~dist_df_norm["_key"].isin(set(base_dist["_key"]))].copy()
            if not unmatched.empty:
                unmatched["district"] = unmatched["district"].astype(str) + " (new)"
                table_df = pd.concat(
                    [table_df.drop(columns=["_key"]), unmatched.drop(columns=["_key"])],
                    ignore_index=True,
                )
            else:
                table_df = table_df.drop(columns=["_key"])
        else:
            table_df = base_dist.drop(columns=["_key"]).copy()
            for col in ("total_stores", "public_count", "private_count", "public_share_pct", "unique_pincodes"):
                table_df[col] = 0
        for col in ("total_stores", "public_count", "private_count", "unique_pincodes"):
            table_df[col] = table_df[col].fillna(0).astype(int)
        table_df["public_share_pct"] = table_df["public_share_pct"].fillna(0.0)
        table_df = table_df.sort_values(
            by=["total_stores", "district"], ascending=[False, True]
        ).reset_index(drop=True)
    else:
        table_df = dist_df

    st.dataframe(
        table_df,
        width="stretch",
        hide_index=True,
        column_config={
            "district": "District",
            "total_stores": st.column_config.NumberColumn("Total Stores", format="%d"),
            "public_count": st.column_config.NumberColumn("Jan Aushadhi", format="%d"),
            "private_count": st.column_config.NumberColumn("Private Chains", format="%d"),
            "public_share_pct": st.column_config.NumberColumn("Public Share %", format="%.1f%%"),
            "unique_pincodes": st.column_config.NumberColumn("Pincodes", format="%d"),
        },
    )
    st.download_button(
        label=f"Download {chosen_state} District Stats (CSV)",
        data=table_df.to_csv(index=False).encode("utf-8"),
        file_name=f"aushadhigrid_{chosen_state.lower().replace(' ', '_')}_districts.csv",
        mime="text/csv",
    )


@st.fragment
def render_density_tab(
    stores_df: pd.DataFrame,
    states_geojson: dict[str, Any] | None,
    kpis: dict[str, Any],
    view_state: dict[str, float],
    use_carto_tiles: bool,
    dark_mode: bool,
) -> None:
    """Tab 2: 3D Access Density (isolated fragment so slider drags don't rerun Tab 1/3)."""
    hex_col, ctrl_col = st.columns([3.0, 1])

    with ctrl_col:
        st.markdown("#### 3D Hexbin Controls")
        hex_radius = st.slider(
            "Hexbin Radius (meters)",
            min_value=1000,
            max_value=25000,
            value=12000,
            step=1000,
        )
        hex_elevation = st.slider(
            "Elevation Scale",
            min_value=10,
            max_value=500,
            value=120,
            step=10,
        )
        st.divider()
        st.metric("Stores in View", f"{len(stores_df):,}")
        st.metric("Public (Jan Aushadhi)", f"{kpis['public_count']:,}")
        st.metric("Private Chains", f"{kpis['private_count']:,}")
        st.metric("Covered Districts", f"{kpis['covered_districts']:,}")
        st.caption("Hold `Shift + Drag` (or right-drag) to orbit and adjust camera pitch.")

    with hex_col:
        hex_deck = build_hexagon_deck(
            stores_df=stores_df,
            states_geojson=states_geojson,
            radius=hex_radius,
            elevation_scale=hex_elevation,
            view_state_dict=view_state,
            use_carto_tiles=use_carto_tiles,
            dark_mode=dark_mode,
        )
        st.pydeck_chart(
            hex_deck,
            width="stretch",
            height=650,
            key="density_hex_map",
        )


@st.fragment
def render_choropleth_tab(
    source: DataSource,
    filters: dict[str, Any],
    states_geojson: dict[str, Any] | None,
    dark_mode: bool,
) -> None:
    """Tab 3: Regional Choropleth (isolated fragment for fast metric switching)."""
    metric_options = {
        "Total Stores": "total_stores",
        "Jan Aushadhi Count": "public_count",
        "Private Chains Count": "private_count",
        "Public Share %": "public_share_pct",
    }
    chosen_label = st.selectbox("Choropleth Metric", options=list(metric_options.keys()))
    chosen_col = metric_options[chosen_label]

    if states_geojson is None:
        st.warning(
            "State boundaries are required for the choropleth. "
            "Run `python scripts/fetch_geo_layers.py --skip-rwi` first."
        )
    else:
        state_agg_df = get_state_choropleth_data(
            source.parquet_path, filters, tuple(source.columns)
        )
        fig_choro = build_state_choropleth(
            state_df=state_agg_df,
            states_geojson=states_geojson,
            metric_col=chosen_col,
            metric_label=chosen_label,
            dark_mode=dark_mode,
        )
        st.plotly_chart(fig_choro, width="stretch")

    st.info(
        "Per-100,000 population normalization will plug into this choropleth once Census / WorldPop "
        "district population tables are integrated in Phase 2."
    )


def render_roadmap_tab(nin_path: Path | str | None) -> None:
    """Tab 4: Phase 2 Analytical Modules roadmap scaffolds."""
    st.markdown("#### Phase 2 Analytical Modules")
    st.caption(
        "Planned extensions designed directly around AushadhiGrid's 10-column core schema "
        "and enriched socio-economic attributes."
    )

    mod1, mod2, mod3, mod4 = st.tabs(
        [
            "Pharmacy Desert Classifier",
            "Road to 25,000 Recommender",
            "Hospital Proximity & Leakage",
            "What-If Radius Explorer",
        ]
    )

    with mod1:
        st.markdown(
            "<div class='ag-roadmap-card'>"
            "<h5>1. Pharmacy Desert & Pincode Classifier</h5>"
            "<p>Classifies every Indian pincode into four mutually exclusive access buckets:</p>"
            "<ul>"
            "<li><b>Dual-Covered:</b> At least 1 Jan Aushadhi + at least 1 private chain</li>"
            "<li><b>Public-Only:</b> Jan Aushadhi present, zero private chains</li>"
            "<li><b>Private-Only:</b> Private chain(s) present, zero Jan Aushadhi</li>"
            "<li><b>Pharmacy Desert:</b> Zero mapped stores in pincode</li>"
            "</ul>"
            "<p><b>Planned Inputs:</b> India Post pincode directory, core store Parquet, "
            "plus optional online vs. offline delivery flags.</p>"
            "</div>",
            unsafe_allow_html=True,
        )

    with mod2:
        st.markdown(
            "<div class='ag-roadmap-card'>"
            "<h5>2. Road to 25,000 Recommender (PMBJP Target)</h5>"
            "<p>Ranks underserved pincodes to prioritize new Jan Aushadhi Kendra expansion "
            "toward the March 2027 national target using a weighted composite score:</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        w_col1, w_col2, w_col3 = st.columns(3)
        with w_col1:
            st.slider("Low-RWI / Deprivation Weight", 0.0, 1.0, 0.40, 0.05, disabled=True)
        with w_col2:
            st.slider("Public Access Gap Weight", 0.0, 1.0, 0.35, 0.05, disabled=True)
        with w_col3:
            st.slider("Rural / Population Weight", 0.0, 1.0, 0.25, 0.05, disabled=True)
        st.caption("Phase 2 will enable live ranking and CSV export of top recommended pincodes.")

    with mod3:
        nin_status = (
            "Detected locally"
            if nin_path
            else "Not yet added (`data/private/nin_facilities.parquet`)"
        )
        st.markdown(
            f"<div class='ag-roadmap-card'>"
            f"<h5>3. Hospital Proximity & Leakage Analysis</h5>"
            f"<p>Computes Haversine nearest-neighbor distances via <code>scipy.spatial.cKDTree</code> "
            f"between National Identification Number (NIN) public health facilities "
            f"(<code>PHC</code> / <code>CHC</code> / <code>District Hospital</code>) and pharmacy stores "
            f"at <b>1 km, 3 km, and 5 km</b> bands to highlight facilities where patients may leak to "
            f"distant private outlets due to absent nearby Jan Aushadhi Kendras.</p>"
            f"<p><b>NIN Dataset Status:</b> {nin_status}</p>"
            f"</div>",
            unsafe_allow_html=True,
        )

    with mod4:
        st.markdown(
            "<div class='ag-roadmap-card'>"
            "<h5>4. What-If Radius Explorer</h5>"
            "<p>Drop a hypothetical new Jan Aushadhi Kendra pin anywhere in India and adjust "
            "a catchment radius slider to inspect nearby competitors, estimated cannibalization "
            "of existing Kendras, and local RWI / settlement context.</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        st.slider("Hypothetical Catchment Radius (km)", 1, 25, 5, disabled=True)
