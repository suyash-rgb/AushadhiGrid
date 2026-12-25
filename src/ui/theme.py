"""Dark and Light theme CSS injection for AushadhiGrid."""

from __future__ import annotations

import streamlit as st

from src.config import DARK_CANVAS_BG, LIGHT_CANVAS_BG


def inject_theme_css(dark_mode: bool) -> None:
    """Inject theme-aware CSS for the main canvas, sidebar, cards, and inputs."""
    if dark_mode:
        app_bg = DARK_CANVAS_BG
        card_bg = "#111827"
        header_bg = "#1E293B"
        border_col = "#1E293B"
        legend_col = "#CBD5E1"
        detail_col = "#E2E8F0"
        fg_col = "#F1F5F9"
        sub_col = "#CBD5E1"
        grid_col = "rgba(148, 163, 184, 0.14)"
        light_overrides = f"""
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stHeader"] {{
            background-color: {app_bg};
            color: #F1F5F9;
        }}
        [data-testid="stSidebar"],
        [data-testid="stSidebarContent"] {{
            background-color: #111827;
            border-right: 1px solid #1E293B;
            color: #F1F5F9;
        }}
        h1, h2, h3, h4, h5, p, label,
        [data-testid="stMarkdownContainer"],
        [data-testid="stWidgetLabel"],
        [data-testid="stMetricLabel"],
        [data-testid="stMetricValue"] {{
            color: #F1F5F9 !important;
        }}
        [data-testid="stCaptionContainer"] {{
            color: #94A3B8 !important;
        }}
        [data-testid="stSidebarHeader"] span[data-testid="stIconMaterial"],
        [data-testid="stSidebarCollapseButton"] span,
        [data-testid="stHeader"] button span,
        [data-testid="stHeader"] button svg {{
            fill: #F1F5F9 !important;
            color: #F1F5F9 !important;
        }}
        [data-testid="stTooltipIcon"] svg {{
            fill: none !important;
            stroke: #94A3B8 !important;
            color: #94A3B8 !important;
        }}
        div[data-testid="stSelectbox"] [data-baseweb="select"],
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div,
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
        div[data-testid="stMultiSelect"] [data-baseweb="select"],
        div[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
        div[data-testid="stMultiSelect"] [data-baseweb="select"] > div > div,
        div[data-testid="stSelectbox"] input,
        div[data-testid="stMultiSelect"] input {{
            background-color: #0F172A !important;
            color: #F1F5F9 !important;
            -webkit-text-fill-color: #F1F5F9 !important;
            border-color: #334155 !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stSelectbox"] [data-baseweb="select"] svg,
        section[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="select"] svg {{
            fill: #CBD5E1 !important;
            color: #CBD5E1 !important;
        }}
        button[data-testid="stBaseButton-secondary"] {{
            background-color: #1E293B !important;
            color: #F1F5F9 !important;
            border: 1px solid #334155 !important;
        }}
        div[data-testid="stAlert"],
        div[data-testid="stAlertContainer"],
        div[role="alert"] {{
            background-color: #0F172A !important;
            border: 1px solid #1E293B !important;
            color: #E2E8F0 !important;
        }}
        div[data-testid="stAlert"] *,
        div[data-testid="stAlertContainer"] *,
        div[role="alert"] * {{
            color: #E2E8F0 !important;
        }}
        div[data-baseweb="popover"] > div,
        ul[data-baseweb="menu"],
        li[role="option"] {{
            background-color: #0F172A !important;
            color: #F1F5F9 !important;
        }}
        li[role="option"]:hover {{
            background-color: #1E293B !important;
        }}
        button[data-baseweb="tab"] {{
            color: #94A3B8 !important;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: #10B981 !important;
        }}
        """
    else:
        app_bg = LIGHT_CANVAS_BG
        card_bg = "#FFFFFF"
        header_bg = "#F1F5F9"
        border_col = "#E2E8F0"
        legend_col = "#334155"
        detail_col = "#0F172A"
        fg_col = "#0F172A"
        sub_col = "#475569"
        grid_col = "rgba(100, 116, 139, 0.18)"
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
        div[data-testid="stMetricDelta"] {{
            background-color: #F1F5F9 !important;
            color: #334155 !important;
            border-radius: 999px;
            padding: 2px 8px;
        }}
        div[data-testid="stMetricDelta"] * {{
            color: #334155 !important;
        }}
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
        button[data-testid="stBaseButton-secondary"] {{
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            border: 1px solid #CBD5E1 !important;
        }}
        button[data-testid="stBaseButton-secondary"]:hover {{
            background-color: #F1F5F9 !important;
            border-color: #94A3B8 !important;
        }}
        button[data-baseweb="tab"] {{
            color: #475569 !important;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: #059669 !important;
        }}
        /* Sidebar collapse / expand buttons, help (?) icons & header toolbar icons */
        [data-testid="stSidebarHeader"] button,
        [data-testid="stSidebarCollapseButton"] button,
        [data-testid="collapsedControl"] button,
        [data-testid="stExpandSidebarButton"],
        [data-testid="stHeader"] button {{
            color: #0F172A !important;
            background-color: transparent !important;
        }}
        [data-testid="stSidebarHeader"] button:hover,
        [data-testid="stSidebarCollapseButton"] button:hover {{
            background-color: #E2E8F0 !important;
        }}
        [data-testid="stSidebarHeader"] span[data-testid="stIconMaterial"],
        [data-testid="stSidebarCollapseButton"] span,
        [data-testid="stHeader"] button span,
        [data-testid="stSidebarCollapseButton"] svg,
        [data-testid="collapsedControl"] svg,
        [data-testid="stExpandSidebarButton"] svg,
        [data-testid="stHeader"] button svg {{
            fill: #0F172A !important;
            color: #0F172A !important;
        }}
        /* Keep help (?) tooltip icons stroked, NOT solid-filled black dots */
        [data-testid="stTooltipIcon"] svg {{
            fill: none !important;
            stroke: #475569 !important;
            color: #475569 !important;
        }}
        [data-testid="stTooltipIcon"] span {{
            color: #475569 !important;
        }}
        /* Light Mode tooltip popup bubble */
        [data-testid="stTooltipContent"],
        div[data-baseweb="tooltip"],
        div[data-baseweb="tooltip"] > div,
        div[role="tooltip"],
        div[role="tooltip"] * {{
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            border-color: #CBD5E1 !important;
        }}
        div[data-baseweb="tooltip"],
        div[role="tooltip"] {{
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12) !important;
        }}
        /* Toggle switch border & contrast in Light Mode */
        div[data-testid="stCheckbox"] label > div:first-of-type,
        div[data-testid="stToggle"] label > div:first-of-type,
        label[data-baseweb="checkbox"] > span:first-of-type,
        label[data-baseweb="checkbox"] > div:first-of-type,
        [role="switch"] {{
            border: 1.5px solid #64748B !important;
            background-color: #CBD5E1 !important;
            box-sizing: border-box !important;
        }}
        div[data-testid="stCheckbox"] input:checked + div,
        div[data-testid="stToggle"] input:checked + div,
        div[data-testid="stToggle"] input:checked + span,
        label[data-baseweb="checkbox"] input:checked + div,
        label[data-baseweb="checkbox"] input:checked + span {{
            background-color: #10B981 !important;
            border-color: #059669 !important;
        }}
        /* Force Light Mode on Streamlit 1.68+ selectbox & multiselect controls */
        section[data-testid="stSidebar"] div[data-testid="stSelectbox"] > div,
        section[data-testid="stSidebar"] div[data-testid="stSelectbox"] > div > div,
        section[data-testid="stSidebar"] div[data-testid="stMultiSelect"] > div,
        section[data-testid="stSidebar"] div[data-testid="stMultiSelect"] > div > div,
        div[data-testid="stSelectbox"] [data-baseweb="select"],
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div,
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
        div[data-testid="stMultiSelect"] [data-baseweb="select"],
        div[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
        div[data-testid="stMultiSelect"] [data-baseweb="select"] > div > div,
        div[data-testid="stSelectbox"] input,
        div[data-testid="stMultiSelect"] input {{
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            -webkit-text-fill-color: #0F172A !important;
            border-color: #CBD5E1 !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stSelectbox"] [data-baseweb="select"] svg,
        section[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="select"] svg {{
            fill: #475569 !important;
            color: #475569 !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"],
        div[data-testid="stMultiSelect"] [data-baseweb="tag"] {{
            background-color: #10B981 !important;
            color: #0F172A !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] button,
        div[data-testid="stMultiSelect"] [data-baseweb="tag"] button,
        section[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] span[role="presentation"],
        div[data-testid="stMultiSelect"] [data-baseweb="tag"] span[role="presentation"] {{
            background-color: #10B981 !important;
            border: none !important;
            color: #0F172A !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] *,
        div[data-testid="stMultiSelect"] [data-baseweb="tag"] * {{
            background-color: transparent !important;
            color: #0F172A !important;
            fill: #0F172A !important;
            -webkit-text-fill-color: #0F172A !important;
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
                background-color: {app_bg} !important;
                border: 1px solid {border_col};
                border-radius: 10px;
                overflow: hidden;
                transition: none !important;
            }}
            div[data-testid="stDeckGlJsonChart"] canvas,
            div[data-testid="stPydeckChart"] canvas,
            div[data-testid="stPlotlyChart"],
            [data-stale="true"],
            .stale-element {{
                opacity: 1 !important;
                transition: none !important;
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
            /* Crisp outline on toggle switches in both themes */
            label[data-baseweb="checkbox"] > div:first-of-type,
            div[data-testid="stToggle"] label > div:first-of-type {{
                border: 1.5px solid {"#64748B" if dark_mode else "#64748B"} !important;
                box-sizing: border-box !important;
            }}
            /* Instant CSS theme switching for Atlas Legend Table & Plotly Bar Chart */
            .ag-atlas-card {{
                margin-top: 8px;
                border: 1px solid {border_col};
                border-radius: 8px;
                overflow: hidden;
                background: {card_bg};
            }}
            .ag-atlas-header {{
                padding: 7px 12px;
                background: {header_bg};
                font-weight: 700;
                font-size: 0.84rem;
                color: {fg_col};
                border-bottom: 1px solid {border_col};
            }}
            .ag-atlas-table {{
                width: 100%;
                border-collapse: collapse;
                font-size: 0.80rem;
                color: {fg_col};
            }}
            .ag-atlas-table tr {{
                border-bottom: 1px solid {border_col};
            }}
            .ag-atlas-table th,
            .ag-atlas-table td {{
                padding: 5px 10px;
                text-align: left;
            }}
            .ag-atlas-sub {{
                color: {sub_col};
            }}
            div[data-testid="stPlotlyChart"] svg text.gtitle,
            div[data-testid="stPlotlyChart"] svg .bartext {{
                fill: {fg_col} !important;
            }}
            div[data-testid="stPlotlyChart"] svg .xtick text,
            div[data-testid="stPlotlyChart"] svg .ytick text {{
                fill: {sub_col} !important;
            }}
            div[data-testid="stPlotlyChart"] svg .xgrid {{
                stroke: {grid_col} !important;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )
