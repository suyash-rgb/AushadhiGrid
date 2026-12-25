"""Reusable header, status banners, and map selection detail card."""

from __future__ import annotations

import base64
from typing import Any

import streamlit as st

from src.config import (
    APP_SUBTITLE,
    APP_TITLE,
    CHAIN_COLORS,
    DEFAULT_CHAIN_COLOR,
    LOGO_PATH,
    LOGO_VIDEO_PATH,
    NIN_FACILITY_COLORS,
    WEALTH_BANDS,
    WEALTH_BAND_COLORS,
    WEALTH_BAND_DESCRIPTIONS,
    rgba_to_hex,
)
from src.data_loader import DataSource


@st.cache_resource(show_spinner=False)
def _load_video_data_uri() -> str | None:
    """Cache base64 data URI for the motion-graphic logo video."""
    if not LOGO_VIDEO_PATH.exists():
        return None
    raw = LOGO_VIDEO_PATH.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:video/mp4;base64,{b64}"


def render_loading_shield(slot: Any, dark_mode: bool = False) -> None:
    """Immediately shield the sidebar/header/body before the 4.6 MB video finishes decoding."""
    bg = "#0B1120" if dark_mode else "#F8FAFC"
    slot.markdown(
        f"""
        <style>
            section[data-testid="stSidebar"],
            header[data-testid="stHeader"],
            div[data-testid="stToolbar"] {{
                opacity: 0 !important;
                pointer-events: none !important;
            }}
            .stApp {{
                background-color: {bg} !important;
            }}
        </style>
        <div style="position:fixed;inset:0;z-index:999998;background:{bg};"></div>
        """,
        unsafe_allow_html=True,
    )


def render_loading_overlay(slot: Any, dark_mode: bool = False) -> None:
    """Render a full-screen blurred backdrop with the autoplaying logo motion graphic."""
    video_uri = _load_video_data_uri()
    backdrop_bg = "rgba(11, 17, 32, 0.92)" if dark_mode else "rgba(248, 250, 252, 0.94)"
    card_bg = "rgba(17, 24, 39, 0.96)" if dark_mode else "rgba(255, 255, 255, 0.98)"
    border = "#1E293B" if dark_mode else "#E2E8F0"
    fg = "#F8FAFC" if dark_mode else "#0F172A"

    media_html = (
        f"<video autoplay loop muted playsinline preload='auto' "
        f"style='width:460px;max-width:82vw;border-radius:16px;display:block;margin:0 auto;background:{card_bg};'>"
        f"<source src='{video_uri}' type='video/mp4' />"
        f"</video>"
        if video_uri
        else "<div style='font-size:2.5rem;'>🩺</div>"
    )

    slot.markdown(
        f"""
        <div style="
            position: fixed;
            inset: 0;
            z-index: 999999;
            display: flex;
            align-items: center;
            justify-content: center;
            background: {backdrop_bg};
            backdrop-filter: blur(18px);
            -webkit-backdrop-filter: blur(18px);
        ">
          <div style="
              background: {card_bg};
              border: 1px solid {border};
              border-radius: 22px;
              padding: 32px 44px;
              min-width: min(520px, 88vw);
              text-align: center;
              box-shadow: 0 24px 60px rgba(15, 23, 42, 0.18);
          ">
            {media_html}
            <div style="margin-top:18px;font-weight:700;font-size:1.25rem;color:{fg};">
              Loading {APP_TITLE} ...
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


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
            "KAGGLE_PUBLIC": "🟢 Kaggle Public (Jan Aushadhi + 10 Private Chains)",
        }
        badge_text_col = "#CBD5E1" if dark_mode else "#334155"
        st.markdown(
            f"<div style='text-align:right;padding-top:12px;font-size:0.85rem;color:{badge_text_col};'>"
            f"<b>Data Source:</b> {mode_labels.get(source.mode, source.mode)}</div>",
            unsafe_allow_html=True,
        )

    for warn_msg in source.warnings:
        st.warning(warn_msg)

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


def render_atlas_legend(
    dark_mode: bool,
    show_rwi: bool,
    show_nin: bool,
    active_chains: list[str],
) -> None:
    """Render an atlas-style reference table explaining map shades and pin colors."""
    rows_html: list[str] = []

    if show_rwi:
        for band in WEALTH_BANDS:
            hex_col = rgba_to_hex(WEALTH_BAND_COLORS[band])
            pct_label, desc = WEALTH_BAND_DESCRIPTIONS[band]
            rows_html.append(
                f"<tr>"
                f"<td><span style='display:inline-block;width:18px;height:12px;border-radius:3px;"
                f"background:{hex_col};border:1px solid rgba(148,163,184,0.35);vertical-align:middle;'></span></td>"
                f"<td style='font-weight:600;'>RWI Polygon · {band}</td>"
                f"<td>{pct_label}</td>"
                f"<td class='ag-atlas-sub'>{desc}</td>"
                f"</tr>"
            )

    chains_to_show = active_chains if active_chains else ["Jan Aushadhi"]
    for ch in chains_to_show:
        hex_col = rgba_to_hex(CHAIN_COLORS.get(ch, DEFAULT_CHAIN_COLOR))
        sector = "Public (Govt Generic)" if ch == "Jan Aushadhi" else "Private Pharmacy Chain"
        rows_html.append(
            f"<tr>"
            f"<td><span style='display:inline-block;width:11px;height:11px;border-radius:50%;"
            f"background:{hex_col};vertical-align:middle;'></span></td>"
            f"<td style='font-weight:600;'>Pin · {ch}</td>"
            f"<td>{sector}</td>"
            f"<td class='ag-atlas-sub'>Store location</td>"
            f"</tr>"
        )

    if show_nin:
        for label, key in [
            ("District / Major Hospital", "District Hospital"),
            ("Community Health Center", "Community Health Center"),
            ("Primary / Urban Health Centre", "Primary Health Centre"),
            ("SubCentre", "SubCentre"),
        ]:
            hex_col = rgba_to_hex(NIN_FACILITY_COLORS[key])
            rows_html.append(
                f"<tr>"
                f"<td><span style='display:inline-block;width:10px;height:10px;border-radius:50%;"
                f"background:{hex_col};vertical-align:middle;'></span></td>"
                f"<td style='font-weight:600;'>NIN · {label}</td>"
                f"<td>Govt Health Facility</td>"
                f"<td class='ag-atlas-sub'>Secondary reference layer</td>"
                f"</tr>"
            )

    if not rows_html:
        return

    st.markdown(
        f"""
        <div class="ag-atlas-card">
          <div class="ag-atlas-header">Map Key &amp; Color Reference</div>
          <table class="ag-atlas-table">
            <thead>
              <tr class="ag-atlas-sub">
                <th style="width:44px;">Key</th>
                <th>Layer / Category</th>
                <th>Classification</th>
                <th>What It Denotes</th>
              </tr>
            </thead>
            <tbody>
              {''.join(rows_html)}
            </tbody>
          </table>
        </div>
        """,
        unsafe_allow_html=True,
    )
