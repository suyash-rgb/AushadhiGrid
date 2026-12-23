"""AushadhiGrid — Interactive Geospatial Analytics Dashboard (Phase 1 Baseline)."""

from __future__ import annotations

import streamlit as st

from src.analytics import (
    compute_kpis,
    get_filter_options,
    get_filtered_stores,
    get_state_choropleth_data,
    get_top_regions,
)
from src.charts import build_state_choropleth, build_top_regions_bar_chart
from src.config import (
    APP_SUBTITLE,
    APP_TITLE,
    CHAIN_COLORS,
    CITY_DEEP_DIVES,
    DARK_CANVAS_BG,
    DEFAULT_CHAIN_COLOR,
    DEFAULT_VIEW,
    LIGHT_CANVAS_BG,
    LOGO_PATH,
    SLUM_DISCLAIMER,
    WEALTH_BANDS,
    WEALTH_BAND_COLORS,
    rgba_to_hex,
)
from src.data_loader import get_optional_nin_parquet, resolve_store_source
from src.geo_layers import (
    compute_state_view,
    get_layer_availability,
    get_state_bbox,
    load_degurba_geojson,
    load_india_states_geojson,
    load_rwi_layer_data,
    load_slum_geojson,
    load_state_districts_geojson,
)
from src.map_builder import (
    build_hexagon_deck,
    build_multi_layer_deck,
    parse_pydeck_selection,
)

# ---------------------------------------------------------------------------
# Page Configuration & Minimal Dark Theme CSS
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="AushadhiGrid — India Pharmacy Access",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

if LOGO_PATH.exists():
    st.logo(str(LOGO_PATH), size="large")

def _inject_theme_css(dark_mode: bool) -> None:
    if dark_mode:
        app_bg = DARK_CANVAS_BG
        card_bg = "#111827"
        border_col = "#1E293B"
        legend_col = "#CBD5E1"
        detail_col = "#E2E8F0"
        light_overrides = ""
    else:
        app_bg = LIGHT_CANVAS_BG
        card_bg = "#FFFFFF"
        border_col = "#E2E8F0"
        legend_col = "#334155"
        detail_col = "#0F172A"
        light_overrides = f"""
        :root,
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stSidebar"] {{
            --background-color: {app_bg};
            --secondary-background-color: #FFFFFF;
            --text-color: #0F172A;
            --st-background-color: {app_bg};
            --st-secondary-background-color: #FFFFFF;
            --st-text-color: #0F172A;
        }}
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stHeader"] {{
            background-color: {app_bg};
            color: #0F172A;
        }}
        [data-testid="stSidebar"],
        [data-testid="stSidebarContent"] {{
            background-color: #FFFFFF;
            border-right: 1px solid #E2E8F0;
            color: #0F172A;
        }}
        h1, h2, h3, h4, h5, p, label,
        [data-testid="stMarkdownContainer"],
        [data-testid="stWidgetLabel"],
        [data-testid="stMetricLabel"],
        [data-testid="stMetricValue"] {{
            color: #0F172A !important;
        }}
        [data-testid="stCaptionContainer"] {{
            color: #475569 !important;
        }}
        /* Alert / Info banners (Streamlit 1.45+ uses stAlertContainer / role="alert") */
        div[data-testid="stAlert"],
        div[data-testid="stAlertContainer"],
        div[role="alert"] {{
            background-color: #EFF6FF !important;
            border: 1px solid #BFDBFE !important;
            color: #1E293B !important;
        }}
        div[data-testid="stAlert"] *,
        div[data-testid="stAlertContainer"] *,
        div[role="alert"] * {{
            color: #1E293B !important;
        }}
        /* Metric delta pills */
        div[data-testid="stMetricDelta"] {{
            background-color: #F1F5F9 !important;
            color: #334155 !important;
            border-radius: 999px;
            padding: 2px 8px;
        }}
        div[data-testid="stMetricDelta"] * {{
            color: #334155 !important;
        }}
        /* Selectboxes, multiselects, inputs & popovers */
        div[data-baseweb="select"],
        div[data-baseweb="select"] > div,
        div[data-baseweb="select"] > div > div,
        div[data-baseweb="base-input"],
        div[data-baseweb="base-input"] > div {{
            background-color: #FFFFFF !important;
            color: #0F172A !important;
        }}
        div[data-baseweb="select"] > div,
        div[data-baseweb="base-input"] > div {{
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
        }}
        div[data-baseweb="select"][aria-disabled="true"] > div,
        div[data-baseweb="select"] > div[aria-disabled="true"],
        div[data-baseweb="select"] > div[aria-disabled="true"] > div {{
            background-color: #F1F5F9 !important;
            color: #64748B !important;
        }}
        div[data-baseweb="select"] span:not([data-baseweb="tag"]):not([data-baseweb="tag"] *),
        div[data-baseweb="select"] input,
        div[data-baseweb="base-input"] input {{
            color: #0F172A !important;
            -webkit-text-fill-color: #0F172A !important;
        }}
        div[data-baseweb="select"] svg {{
            fill: #475569 !important;
            color: #475569 !important;
        }}
        span[data-baseweb="tag"] {{
            background-color: #10B981 !important;
            color: #FFFFFF !important;
        }}
        span[data-baseweb="tag"] span,
        span[data-baseweb="tag"] svg {{
            color: #FFFFFF !important;
            fill: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
        }}
        ul[data-baseweb="menu"],
        div[data-baseweb="popover"] > div {{
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            border: 1px solid #CBD5E1 !important;
        }}
        li[role="option"] {{
            background-color: #FFFFFF !important;
            color: #0F172A !important;
        }}
        li[role="option"]:hover {{
            background-color: #F1F5F9 !important;
        }}
        /* Secondary buttons (e.g., Reset Filters) */
        button[data-testid="stBaseButton-secondary"] {{
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            border: 1px solid #CBD5E1 !important;
        }}
        button[data-testid="stBaseButton-secondary"]:hover {{
            background-color: #F1F5F9 !important;
            border-color: #94A3B8 !important;
        }}
        /* Tabs */
        button[data-baseweb="tab"] {{
            color: #475569 !important;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: #059669 !important;
        }}
        """

    st.markdown(
        f"""
        <style>
            {light_overrides}
            .block-container {{
                padding-top: 3.25rem;
                padding-bottom: 1.5rem;
            }}
            div[data-testid="stDeckGlJsonChart"],
            div[data-testid="stPydeckChart"] {{
                background-color: {app_bg};
                border: 1px solid {border_col};
                border-radius: 10px;
                overflow: hidden;
            }}
            div[data-testid="stMetric"] {{
                background-color: {card_bg};
                border: 1px solid {border_col};
                border-radius: 8px;
                padding: 10px 14px;
            }}
            .ag-legend-row {{
                display: flex;
                align-items: center;
                gap: 8px;
                font-size: 0.82rem;
                color: {legend_col};
                margin-bottom: 3px;
            }}
            .ag-swatch {{
                display: inline-block;
                width: 10px;
                height: 10px;
                border-radius: 50%;
                flex-shrink: 0;
            }}
            .ag-detail-card {{
                background-color: {card_bg};
                border: 1px solid {border_col};
                border-left: 3px solid #10B981;
                border-radius: 8px;
                padding: 12px 14px;
                font-size: 0.88rem;
                color: {detail_col};
            }}
            .ag-roadmap-card {{
                background-color: {card_bg};
                border: 1px solid {border_col};
                border-radius: 10px;
                padding: 16px 18px;
                height: 100%;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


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
    "Pharmacy Pins",
]


def _reset_filters(default_chains: list[str], default_zones: list[str], default_bands: list[str]) -> None:
    st.session_state["ag_city_deep_dive"] = "All India"
    st.session_state["ag_state"] = "All"
    st.session_state["ag_district"] = "All"
    st.session_state["ag_sector"] = "All"
    st.session_state["ag_chains"] = default_chains
    if default_zones:
        st.session_state["ag_zones"] = default_zones
    if default_bands:
        st.session_state["ag_wealth_bands"] = default_bands


def _render_selection_card(parsed: dict | None, dark_mode: bool = True) -> None:
    title_col = "#F8FAFC" if dark_mode else "#0F172A"
    sub_col = "#CBD5E1" if dark_mode else "#334155"
    muted_col = "#94A3B8" if dark_mode else "#64748B"

    st.markdown("#### Selected Feature")
    if not parsed:
        st.markdown(
            f"<div class='ag-detail-card'>"
            f"<span style='color:{muted_col};'>Click a pharmacy pin or state boundary on the map to inspect details here.</span>"
            f"</div>",
            unsafe_allow_html=True,
        )
        return

    layer_id = parsed["layer_id"]
    data = parsed["data"]

    if layer_id == "pharmacy_pins":
        sector_color = "#10B981" if data.get("sector") == "Public" else "#F97316"
        lines = [
            f"<div style='font-weight:700;font-size:0.98rem;color:{title_col};'>{data.get('store_name', 'Unknown Store')}</div>",
            f"<div style='margin-top:4px;'><b>Chain:</b> {data.get('chain', 'N/A')} &nbsp;|&nbsp; "
            f"<b style='color:{sector_color};'>{data.get('sector', 'N/A')}</b></div>",
            f"<div><b>Location:</b> {data.get('city', 'N/A')}, {data.get('district', 'N/A')}, {data.get('state', 'N/A')}</div>",
            f"<div><b>Pincode:</b> <code>{data.get('pincode', 'N/A')}</code> &nbsp;|&nbsp; "
            f"<b>ID:</b> <code>{data.get('store_id', 'N/A')}</code></div>",
        ]
        extras = []
        if data.get("zone_class"):
            extras.append(f"<b>Zone:</b> {data['zone_class']}")
        if data.get("wealth_band"):
            rwi_val = data.get("rwi_score")
            rwi_txt = f" ({rwi_val:.2f})" if isinstance(rwi_val, (int, float)) else ""
            extras.append(f"<b>Wealth:</b> {data['wealth_band']}{rwi_txt}")
        if data.get("city_tier"):
            extras.append(f"<b>Tier:</b> {data['city_tier']}")
        if extras:
            lines.append("<div style='margin-top:4px;'>" + " &nbsp;|&nbsp; ".join(extras) + "</div>")
        if data.get("within_500m_slum") is True:
            slum_hi = "#FDA4AF" if dark_mode else "#BE123C"
            lines.append(f"<div style='margin-top:4px;color:{slum_hi};'>Within 500 m of mapped slum polygon</div>")
        elif data.get("within_500m_slum") is False:
            lines.append(f"<div style='margin-top:4px;color:{muted_col};'>Outside 500 m of mapped slum polygons</div>")

        st.markdown("<div class='ag-detail-card'>" + "".join(lines) + "</div>", unsafe_allow_html=True)
        return

    title = data.get("tooltip_title") or data.get("state_name") or data.get("properties", {}).get("state_name") or "Selected Area"
    subtitle = data.get("tooltip_subtitle") or layer_id.replace("_", " ").title()
    meta = data.get("tooltip_meta") or ""
    st.markdown(
        f"<div class='ag-detail-card'>"
        f"<div style='font-weight:700;color:{title_col};'>{title}</div>"
        f"<div style='color:{sub_col};margin-top:3px;'>{subtitle}</div>"
        f"<div style='color:{muted_col};font-size:0.8rem;margin-top:3px;'>{meta}</div>"
        f"</div>",
        unsafe_allow_html=True,
    )


def main() -> None:
    # -----------------------------------------------------------------------
    # Load Dataset Source & Geo Availability
    # -----------------------------------------------------------------------
    source = resolve_store_source()
    layer_status = get_layer_availability()
    states_geojson = load_india_states_geojson()
    nin_path = get_optional_nin_parquet()

    # -----------------------------------------------------------------------
    # Sidebar Controls (Theme & Basemap first so CSS applies cleanly)
    # -----------------------------------------------------------------------
    with st.sidebar:
        st.markdown(f"### {APP_TITLE} Controls")

        theme_choice = st.radio(
            "Appearance",
            options=["Dark", "Light"],
            horizontal=True,
            key="ag_theme",
        )
        dark_mode = theme_choice == "Dark"
        _inject_theme_css(dark_mode)

        basemap_mode = st.radio(
            "Basemap Mode",
            options=["Unified India Borders (Offline)", "Carto Basemap Tiles"],
            index=0,
            help="Offline GeoJSON canvas keeps unified Indian borders consistent without external tile conflicts.",
        )
        use_carto_tiles = basemap_mode == "Carto Basemap Tiles"
    header_col, badge_col = st.columns([3.5, 1.5])
    with header_col:
        if LOGO_PATH.exists():
            logo_c, title_c = st.columns([0.08, 0.92], vertical_alignment="center")
            with logo_c:
                st.image(str(LOGO_PATH), width=56)
            with title_c:
                st.markdown(f"## {APP_TITLE}")
                st.caption(APP_SUBTITLE)
        else:
            st.markdown(f"## {APP_TITLE}")
            st.caption(APP_SUBTITLE)
    with badge_col:
        mode_labels = {
            "LOCAL_ENRICHED": "🟢 Local Enriched Parquet",
            "LOCAL_CORE": "🟢 Local Core Parquet",
            "KAGGLE": "🔵 Kaggle Private Dataset",
            "DEMO": "🟡 Synthetic Demo Mode",
        }
        badge_text_col = "#CBD5E1" if dark_mode else "#334155"
        st.markdown(
            f"<div style='text-align:right;padding-top:12px;font-size:0.85rem;color:{badge_text_col};'>"
            f"<b>Data Source:</b> {mode_labels.get(source.mode, source.mode)}</div>",
            unsafe_allow_html=True,
        )

    for warn_msg in source.warnings:
        st.warning(warn_msg)

    if source.mode == "DEMO":
        st.info(
            "**Demo Mode Active** — Displaying 2,500 deterministic synthetic stores matching the exact "
            "production schema. To load real data, place `unified_pharmacies_enriched.parquet` (or "
            "`unified_pharmacies.parquet`) in `data/private/`, or configure `KAGGLE_API_TOKEN` and "
            "`KAGGLE_DATASET_HANDLE` in `.streamlit/secrets.toml`."
        )

    if not layer_status["states"]:
        st.warning(
            "India state boundary GeoJSON not found at `data/geo/india_states.geojson`. "
            "Run `python scripts/fetch_geo_layers.py --skip-rwi` to download verified state polygons."
        )

    # -----------------------------------------------------------------------
    # Sidebar Layers & Filters
    # -----------------------------------------------------------------------
    with st.sidebar:
        visible_layers_list = st.multiselect(
            "Visible Layers",
            options=ALL_LAYER_OPTIONS,
            default=DEFAULT_LAYERS,
        )
        visible_layers = set(visible_layers_list)

        city_deep_dive = st.selectbox(
            "City Deep-Dive",
            options=["All India"] + list(CITY_DEEP_DIVES.keys()),
            key="ag_city_deep_dive",
            help="Zoom directly into supported metros and enable optional municipal slum polygons.",
        )

        st.divider()
        st.markdown("#### Global Filters")

        opts_base = get_filter_options(source.parquet_path, source.columns, selected_state="All")
        selected_state = st.selectbox(
            "State",
            options=["All"] + opts_base["states"],
            key="ag_state",
        )

        opts_state = get_filter_options(
            source.parquet_path, source.columns, selected_state=selected_state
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
        if opts_base["wealth_bands"]:
            if "ag_wealth_bands" not in st.session_state:
                st.session_state["ag_wealth_bands"] = [
                    b for b in WEALTH_BANDS if b in opts_base["wealth_bands"]
                ]
            selected_wealth_bands = st.multiselect(
                "Wealth Band (RWI)",
                options=[b for b in WEALTH_BANDS if b in opts_base["wealth_bands"]],
                key="ag_wealth_bands",
            )

        st.button(
            "Reset Filters",
            width="stretch",
            on_click=_reset_filters,
            args=(
                available_chains,
                opts_base["zone_classes"],
                [b for b in WEALTH_BANDS if b in opts_base["wealth_bands"]],
            ),
        )

        # Layer Availability Hints (non-blocking)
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
                    f"ℹ️ Place slum GeoJSON at `data/geo/slums/{slug}.geojson` to display {city_deep_dive} polygons."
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

    # -----------------------------------------------------------------------
    # Determine Active Filters & Camera View
    # -----------------------------------------------------------------------
    bbox = None
    view_state = dict(DEFAULT_VIEW)
    slum_geojson = None

    if city_deep_dive != "All India":
        city_meta = CITY_DEEP_DIVES[city_deep_dive]
        view_state = {
            "latitude": city_meta["lat"],
            "longitude": city_meta["lon"],
            "zoom": city_meta["zoom"],
        }
        bbox = city_meta["bbox"]
        if "Slum Boundaries (City Deep-Dive)" in visible_layers:
            slum_geojson = load_slum_geojson(city_deep_dive)
    elif selected_state != "All":
        view_state = compute_state_view(selected_state, states_geojson)
        bbox = None

    filters = {
        "state": selected_state if city_deep_dive == "All India" else "All",
        "district": selected_district if city_deep_dive == "All India" else "All",
        "sector": selected_sector,
        "chains": selected_chains,
        "zone_classes": selected_zones,
        "wealth_bands": selected_wealth_bands,
        "bbox": bbox,
    }

    districts_geojson = None
    if (
        selected_state != "All"
        and city_deep_dive == "All India"
        and "District Borders (when state selected)" in visible_layers
    ):
        districts_geojson = load_state_districts_geojson(selected_state)

    rwi_df = None
    if "Relative Wealth Index (RWI)" in visible_layers and layer_status["rwi"]:
        rwi_bbox = bbox or (
            get_state_bbox(selected_state, states_geojson)
            if selected_state != "All"
            else None
        )
        max_pts = 25000 if (rwi_bbox is not None or view_state["zoom"] >= 6.0) else 12000
        rwi_df = load_rwi_layer_data(max_points=max_pts, bbox=rwi_bbox)

    degurba_geojson = (
        load_degurba_geojson()
        if "Settlement Zones (DEGURBA)" in visible_layers and layer_status["degurba"]
        else None
    )

    # -----------------------------------------------------------------------
    # DuckDB Queries
    # -----------------------------------------------------------------------
    kpis = compute_kpis(source.parquet_path, filters, source.columns)
    stores_df = get_filtered_stores(source.parquet_path, filters, source.columns)

    # -----------------------------------------------------------------------
    # Main Tabs
    # -----------------------------------------------------------------------
    tab_explorer, tab_3d, tab_choropleth, tab_roadmap = st.tabs(
        [
            "🗺️ Multi-Layer Explorer",
            "⬢ 3D Access Density",
            "🇮🇳 Regional Choropleth",
            "🧪 Analytical Modules (Roadmap)",
        ]
    )

    # === Tab 1: Multi-Layer Explorer ===
    with tab_explorer:
        map_col, panel_col = st.columns([2.2, 1])

        with map_col:
            deck = build_multi_layer_deck(
                stores_df=stores_df,
                states_geojson=states_geojson,
                districts_geojson=districts_geojson,
                rwi_df=rwi_df,
                degurba_geojson=degurba_geojson,
                slum_geojson=slum_geojson,
                visible_layers=visible_layers,
                view_state_dict=view_state,
                use_carto_tiles=use_carto_tiles,
                dark_mode=dark_mode,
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
                ("Carto Dark" if dark_mode else "Carto Light")
                if use_carto_tiles
                else "Offline Unified Borders"
            )
            active_tags = [
                f"Stores shown: {len(stores_df):,}",
                f"Basemap: {basemap_label}",
            ]
            if districts_geojson is not None:
                active_tags.append(f"Districts: {selected_state}")
            if rwi_df is not None:
                active_tags.append(f"RWI cells: {len(rwi_df):,}")
            if degurba_geojson is not None:
                active_tags.append("DEGURBA active")
            if slum_geojson is not None:
                active_tags.append(f"Slum GIS: {city_deep_dive}")
            st.caption(" · ".join(active_tags))

            if "Slum Boundaries (City Deep-Dive)" in visible_layers and city_deep_dive != "All India":
                st.caption(f"⚠️ {SLUM_DISCLAIMER}")

        with panel_col:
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
            group_by = "district" if (selected_state != "All" or city_deep_dive != "All India") else "state"
            metric_key = "lowest_public_share" if rank_mode == "Lowest Public Share %" else "store_count"
            top_df = get_top_regions(
                source.parquet_path,
                filters,
                source.columns,
                group_by=group_by,
                metric=metric_key,
                limit=5,
            )
            chart_title = (
                f"Top 5 {group_by.title()}s — {rank_mode}"
            )
            st.plotly_chart(
                build_top_regions_bar_chart(
                    top_df,
                    metric=metric_key,
                    title=chart_title,
                    dark_mode=dark_mode,
                ),
                width="stretch",
            )

            parsed_selection = parse_pydeck_selection(event)
            _render_selection_card(parsed_selection, dark_mode=dark_mode)

    # === Tab 2: 3D Access Density ===
    with tab_3d:
        hex_col, ctrl_col = st.columns([2.2, 1])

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
            st.caption(
                "Hold `Shift + Drag` (or right-drag) to orbit and adjust camera pitch."
            )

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

    # === Tab 3: Regional Choropleth ===
    with tab_choropleth:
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
                source.parquet_path, filters, source.columns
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

    # === Tab 4: Analytical Modules (Roadmap Scaffolds) ===
    with tab_roadmap:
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
            nin_status = "Detected locally" if nin_path else "Not yet added (`data/private/nin_facilities.parquet`)"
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


if __name__ == "__main__":
    main()
