"""Reusable header, status banners, and map selection detail card."""

from __future__ import annotations

from typing import Any

import streamlit as st

from src.config import APP_SUBTITLE, APP_TITLE, LOGO_PATH
from src.data_loader import DataSource


def render_header(source: DataSource, layer_status: dict[str, Any], dark_mode: bool) -> None:
    """Render the page header, data-source badge, and startup notices."""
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
            "KAGGLE_PUBLIC": "🟢 Kaggle Public (Jan Aushadhi Kendras)",
        }
        badge_text_col = "#CBD5E1" if dark_mode else "#334155"
        st.markdown(
            f"<div style='text-align:right;padding-top:12px;font-size:0.85rem;color:{badge_text_col};'>"
            f"<b>Data Source:</b> {mode_labels.get(source.mode, source.mode)}</div>",
            unsafe_allow_html=True,
        )

    for warn_msg in source.warnings:
        st.warning(warn_msg)

    if source.mode == "KAGGLE_PUBLIC":
        st.info(
            "**Jan Aushadhi Kendras Live (Public Kaggle Dataset)** — Showing verified Pradhan Mantri "
            "Bhartiya Janaushadhi Kendras across India. Add `unified_pharmacies*.parquet` to `data/private/` "
            "or configure `KAGGLE_DATASET_HANDLE` in `.streamlit/secrets.toml` to overlay private chains."
        )
    elif source.mode == "DEMO":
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


def render_selection_card(parsed: dict[str, Any] | None, dark_mode: bool = True) -> None:
    """Render the Selected Feature inspection card in the right KPI panel."""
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
            lines.append(
                f"<div style='margin-top:4px;color:{slum_hi};'>Within 500 m of mapped slum polygon</div>"
            )
        elif data.get("within_500m_slum") is False:
            lines.append(
                f"<div style='margin-top:4px;color:{muted_col};'>Outside 500 m of mapped slum polygons</div>"
            )

        st.markdown("<div class='ag-detail-card'>" + "".join(lines) + "</div>", unsafe_allow_html=True)
        return

    if layer_id == "nin_facilities":
        lines = [
            f"<div style='font-weight:700;font-size:0.98rem;color:{title_col};'>{data.get('facility_name', 'Govt Health Facility')}</div>",
            f"<div style='margin-top:4px;'><b>Type:</b> {data.get('facility_type', 'N/A')} &nbsp;|&nbsp; "
            f"<b style='color:#06B6D4;'>Government (NIN)</b></div>",
            f"<div><b>Location:</b> {data.get('district', 'N/A')}, {data.get('state', 'N/A')}</div>",
            f"<div><b>Pincode:</b> <code>{data.get('pincode', 'N/A')}</code></div>",
        ]
        st.markdown("<div class='ag-detail-card'>" + "".join(lines) + "</div>", unsafe_allow_html=True)
        return

    title = (
        data.get("tooltip_title")
        or data.get("state_name")
        or data.get("properties", {}).get("state_name")
        or "Selected Area"
    )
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
