"""DuckDB analytical query engine for KPIs, filtering, and aggregations."""

from __future__ import annotations

import math
from typing import Any

import duckdb
import pandas as pd
import streamlit as st

from src.config import (
    CHAIN_COLORS,
    DEFAULT_CHAIN_COLOR,
    NIN_DEFAULT_COLOR,
    NIN_FACILITY_COLORS,
)


def _connect() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(":memory:")


def _freeze_filters(filters: dict[str, Any]) -> tuple[tuple[str, Any], ...]:
    """Convert filter dict into a deterministic hashable key for st.cache_data."""
    frozen: list[tuple[str, Any]] = []
    for key in sorted(filters.keys()):
        val = filters[key]
        if isinstance(val, (list, set)):
            frozen.append((key, tuple(sorted(str(x) for x in val))))
        elif isinstance(val, tuple):
            frozen.append((key, val))
        else:
            frozen.append((key, val))
    return tuple(frozen)


def build_filter_clause(
    filters: dict[str, Any],
    available_columns: list[str],
) -> tuple[str, list[Any]]:
    """Construct a parameterized SQL WHERE clause from sidebar filters."""
    clauses: list[str] = []
    params: list[Any] = []

    state = filters.get("state")
    if state and state != "All" and "state" in available_columns:
        clauses.append("state = ?")
        params.append(state)

    district = filters.get("district")
    if district and district != "All" and "district" in available_columns:
        clauses.append("district = ?")
        params.append(district)

    sector = filters.get("sector")
    if sector and sector != "All" and "sector" in available_columns:
        clauses.append("sector = ?")
        params.append(sector)

    chains = filters.get("chains")
    if chains is not None and "chain" in available_columns:
        if len(chains) == 0:
            clauses.append("1 = 0")
        else:
            placeholders = ", ".join(["?"] * len(chains))
            clauses.append(f"chain IN ({placeholders})")
            params.extend(list(chains))

    zone_classes = filters.get("zone_classes")
    if zone_classes and "zone_class" in available_columns:
        placeholders = ", ".join(["?"] * len(zone_classes))
        clauses.append(f"zone_class IN ({placeholders})")
        params.extend(list(zone_classes))

    wealth_bands = filters.get("wealth_bands")
    if wealth_bands and "wealth_band" in available_columns:
        placeholders = ", ".join(["?"] * len(wealth_bands))
        clauses.append(f"wealth_band IN ({placeholders})")
        params.extend(list(wealth_bands))

    bbox = filters.get("bbox")
    if bbox is not None:
        lat_min, lat_max, lon_min, lon_max = bbox
        clauses.append("lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?")
        params.extend([float(lat_min), float(lat_max), float(lon_min), float(lon_max)])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


@st.cache_data(show_spinner=False, ttl=3600)
def get_filter_options(
    parquet_path: str,
    available_columns: tuple[str, ...] | list[str],
    selected_state: str = "All",
) -> dict[str, list[str]]:
    """Query distinct dropdown values lazily via DuckDB."""
    con = _connect()
    try:
        states = [
            r[0]
            for r in con.execute(
                "SELECT DISTINCT state FROM read_parquet(?) WHERE state IS NOT NULL ORDER BY state",
                [parquet_path],
            ).fetchall()
        ]
        if selected_state and selected_state != "All":
            districts = [
                r[0]
                for r in con.execute(
                    "SELECT DISTINCT district FROM read_parquet(?) "
                    "WHERE state = ? AND district IS NOT NULL ORDER BY district",
                    [parquet_path, selected_state],
                ).fetchall()
            ]
        else:
            districts = []

        chains = [
            r[0]
            for r in con.execute(
                "SELECT DISTINCT chain FROM read_parquet(?) WHERE chain IS NOT NULL ORDER BY chain",
                [parquet_path],
            ).fetchall()
        ]

        zone_classes: list[str] = []
        if "zone_class" in available_columns:
            zone_classes = [
                r[0]
                for r in con.execute(
                    "SELECT DISTINCT zone_class FROM read_parquet(?) "
                    "WHERE zone_class IS NOT NULL ORDER BY zone_class",
                    [parquet_path],
                ).fetchall()
            ]

        wealth_bands: list[str] = []
        if "wealth_band" in available_columns:
            wealth_bands = [
                r[0]
                for r in con.execute(
                    "SELECT DISTINCT wealth_band FROM read_parquet(?) "
                    "WHERE wealth_band IS NOT NULL ORDER BY wealth_band",
                    [parquet_path],
                ).fetchall()
            ]

        return {
            "states": states,
            "districts": districts,
            "chains": chains,
            "zone_classes": zone_classes,
            "wealth_bands": wealth_bands,
        }
    finally:
        con.close()


def compute_kpis(
    parquet_path: str,
    filters: dict[str, Any],
    available_columns: tuple[str, ...] | list[str],
) -> dict[str, Any]:
    """Compute headline KPI metrics via DuckDB (cached by filter state)."""
    return _compute_kpis_cached(parquet_path, _freeze_filters(filters), tuple(available_columns))


@st.cache_data(show_spinner=False, ttl=3600)
def _compute_kpis_cached(
    parquet_path: str,
    frozen_filters: tuple[tuple[str, Any], ...],
    available_columns: tuple[str, ...],
) -> dict[str, Any]:
    filters = {k: (list(v) if k in {"chains", "zone_classes", "wealth_bands"} and v is not None else v) for k, v in frozen_filters}
    where_sql, params = build_filter_clause(filters, list(available_columns))
    has_wealth = "wealth_band" in available_columns
    has_zone = "zone_class" in available_columns

    low_wealth_expr = (
        "SUM(CASE WHEN wealth_band IN ('Lowest', 'Low') THEN 1 ELSE 0 END)"
        if has_wealth
        else "NULL"
    )
    rural_expr = (
        "SUM(CASE WHEN zone_class = 'Rural' THEN 1 ELSE 0 END)"
        if has_zone
        else "NULL"
    )

    sql = f"""
        SELECT
            COUNT(*) AS total_stores,
            COALESCE(SUM(CASE WHEN sector = 'Public' THEN 1 ELSE 0 END), 0) AS public_count,
            COALESCE(SUM(CASE WHEN sector = 'Private' THEN 1 ELSE 0 END), 0) AS private_count,
            COUNT(DISTINCT district) AS covered_districts,
            {low_wealth_expr} AS low_wealth_count,
            {rural_expr} AS rural_count
        FROM read_parquet(?)
        {where_sql}
    """
    con = _connect()
    try:
        row = con.execute(sql, [parquet_path, *params]).fetchone()
    finally:
        con.close()

    total = int(row[0] or 0)
    public_count = int(row[1] or 0)
    private_count = int(row[2] or 0)
    covered_districts = int(row[3] or 0)
    low_wealth_count = int(row[4]) if row[4] is not None else None
    rural_count = int(row[5]) if row[5] is not None else None

    if total > 0:
        private_share = (private_count / total) * 100.0
        public_share = (public_count / total) * 100.0
    else:
        private_share = 0.0
        public_share = 0.0

    if public_count > 0:
        ratio_str = f"1 : {private_count / public_count:.1f}"
    elif private_count > 0:
        ratio_str = f"0 : {private_count}"
    else:
        ratio_str = "0 : 0"

    return {
        "total_stores": total,
        "public_count": public_count,
        "private_count": private_count,
        "private_share_pct": round(private_share, 1),
        "public_share_pct": round(public_share, 1),
        "ratio_str": ratio_str,
        "covered_districts": covered_districts,
        "low_wealth_share_pct": (
            round((low_wealth_count / total) * 100.0, 1)
            if (low_wealth_count is not None and total > 0)
            else None
        ),
        "rural_share_pct": (
            round((rural_count / total) * 100.0, 1)
            if (rural_count is not None and total > 0)
            else None
        ),
    }


def get_top_regions(
    parquet_path: str,
    filters: dict[str, Any],
    available_columns: tuple[str, ...] | list[str],
    group_by: str = "state",
    metric: str = "store_count",
    limit: int = 5,
) -> pd.DataFrame:
    """Return top-N states or districts ranked by store count or lowest public share."""
    return _get_top_regions_cached(
        parquet_path, _freeze_filters(filters), tuple(available_columns), group_by, metric, limit
    )


@st.cache_data(show_spinner=False, ttl=3600)
def _get_top_regions_cached(
    parquet_path: str,
    frozen_filters: tuple[tuple[str, Any], ...],
    available_columns: tuple[str, ...],
    group_by: str = "state",
    metric: str = "store_count",
    limit: int = 5,
) -> pd.DataFrame:
    filters = {k: (list(v) if k in {"chains", "zone_classes", "wealth_bands"} and v is not None else v) for k, v in frozen_filters}
    col = "district" if group_by == "district" else "state"
    where_sql, params = build_filter_clause(filters, list(available_columns))

    if metric == "lowest_public_share":
        order_sql = "ORDER BY public_share_pct ASC, store_count DESC"
    else:
        order_sql = "ORDER BY store_count DESC"

    sql = f"""
        SELECT
            {col} AS region,
            COUNT(*) AS store_count,
            SUM(CASE WHEN sector = 'Public' THEN 1 ELSE 0 END) AS public_count,
            SUM(CASE WHEN sector = 'Private' THEN 1 ELSE 0 END) AS private_count,
            ROUND(
                100.0 * SUM(CASE WHEN sector = 'Public' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0),
                1
            ) AS public_share_pct
        FROM read_parquet(?)
        {where_sql}
        GROUP BY {col}
        {order_sql}
        LIMIT {int(limit)}
    """
    con = _connect()
    try:
        return con.execute(sql, [parquet_path, *params]).df()
    finally:
        con.close()


def get_district_breakdown(
    parquet_path: str,
    state_name: str,
    filters: dict[str, Any],
    available_columns: tuple[str, ...] | list[str],
) -> pd.DataFrame:
    """Return per-district store metrics for a single state (cached)."""
    state_filters = {
        k: v for k, v in filters.items() if k not in {"district", "bbox"}
    }
    state_filters["state"] = state_name
    return _get_district_breakdown_cached(
        parquet_path, _freeze_filters(state_filters), tuple(available_columns)
    )


@st.cache_data(show_spinner=False, ttl=3600)
def _get_district_breakdown_cached(
    parquet_path: str,
    frozen_filters: tuple[tuple[str, Any], ...],
    available_columns: tuple[str, ...],
) -> pd.DataFrame:
    fdict = {
        k: (list(v) if k in {"chains", "zone_classes", "wealth_bands"} and v is not None else v)
        for k, v in frozen_filters
    }
    where_sql, params = build_filter_clause(fdict, list(available_columns))
    sql = f"""
        SELECT
            district,
            COUNT(*) AS total_stores,
            SUM(CASE WHEN sector = 'Public' THEN 1 ELSE 0 END) AS public_count,
            SUM(CASE WHEN sector = 'Private' THEN 1 ELSE 0 END) AS private_count,
            ROUND(
                100.0 * SUM(CASE WHEN sector = 'Public' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0),
                1
            ) AS public_share_pct,
            COUNT(DISTINCT pincode) AS unique_pincodes
        FROM read_parquet(?)
        {where_sql}
        GROUP BY district
        ORDER BY total_stores DESC, district ASC
    """
    con = _connect()
    try:
        return con.execute(sql, [parquet_path, *params]).df()
    finally:
        con.close()


def get_state_choropleth_data(
    parquet_path: str,
    filters: dict[str, Any],
    available_columns: tuple[str, ...] | list[str],
) -> pd.DataFrame:
    """Aggregate store counts and public share at state level for Plotly choropleth."""
    national_filters = {
        k: v
        for k, v in filters.items()
        if k not in {"state", "district", "bbox"}
    }
    return _get_state_choropleth_cached(
        parquet_path, _freeze_filters(national_filters), tuple(available_columns)
    )


@st.cache_data(show_spinner=False, ttl=3600)
def _get_state_choropleth_cached(
    parquet_path: str,
    frozen_filters: tuple[tuple[str, Any], ...],
    available_columns: tuple[str, ...],
) -> pd.DataFrame:
    national_filters = {
        k: (list(v) if k in {"chains", "zone_classes", "wealth_bands"} and v is not None else v)
        for k, v in frozen_filters
    }
    where_sql, params = build_filter_clause(national_filters, list(available_columns))
    sql = f"""
        SELECT
            state,
            COUNT(*) AS total_stores,
            SUM(CASE WHEN sector = 'Public' THEN 1 ELSE 0 END) AS public_count,
            SUM(CASE WHEN sector = 'Private' THEN 1 ELSE 0 END) AS private_count,
            ROUND(
                100.0 * SUM(CASE WHEN sector = 'Public' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0),
                1
            ) AS public_share_pct
        FROM read_parquet(?)
        {where_sql}
        GROUP BY state
        ORDER BY total_stores DESC
    """
    con = _connect()
    try:
        return con.execute(sql, [parquet_path, *params]).df()
    finally:
        con.close()


def get_filtered_stores(
    parquet_path: str,
    filters: dict[str, Any],
    available_columns: tuple[str, ...] | list[str],
    limit: int = 50000,
) -> pd.DataFrame:
    """Fetch filtered store rows with pre-computed RGBA colors & tooltip strings."""
    return _get_filtered_stores_cached(
        parquet_path, _freeze_filters(filters), tuple(available_columns), limit
    )


@st.cache_data(show_spinner=False, ttl=3600)
def _get_filtered_stores_cached(
    parquet_path: str,
    frozen_filters: tuple[tuple[str, Any], ...],
    available_columns: tuple[str, ...],
    limit: int = 50000,
) -> pd.DataFrame:
    filters = {k: (list(v) if k in {"chains", "zone_classes", "wealth_bands"} and v is not None else v) for k, v in frozen_filters}
    where_sql, params = build_filter_clause(filters, list(available_columns))
    select_cols = [
        "store_id",
        "chain",
        "sector",
        "store_name",
        "lat",
        "lon",
        "pincode",
        "city",
        "district",
        "state",
    ]
    for opt in ("zone_class", "city_tier", "rwi_score", "wealth_band", "within_500m_slum"):
        if opt in available_columns:
            select_cols.append(opt)

    sql = f"""
        SELECT {", ".join(select_cols)}
        FROM read_parquet(?)
        {where_sql}
        LIMIT {int(limit)}
    """
    con = _connect()
    try:
        df = con.execute(sql, [parquet_path, *params]).df()
    finally:
        con.close()

    if df.empty:
        return df

    df["color"] = df["chain"].map(lambda c: CHAIN_COLORS.get(str(c), DEFAULT_CHAIN_COLOR))
    df["tooltip_title"] = df["store_name"].astype(str)
    df["tooltip_subtitle"] = df["chain"].astype(str) + " · " + df["sector"].astype(str)

    meta_parts = df["district"].astype(str) + ", " + df["state"].astype(str)
    if "zone_class" in df.columns:
        meta_parts = meta_parts + " | " + df["zone_class"].fillna("Unknown").astype(str)
    if "wealth_band" in df.columns:
        meta_parts = meta_parts + " | RWI: " + df["wealth_band"].fillna("N/A").astype(str)
    df["tooltip_meta"] = meta_parts
    return df


@st.cache_data(show_spinner=False, ttl=3600)
def get_nin_facility_types(nin_parquet_path: str) -> list[str]:
    """Return distinct NIN facility types ordered by frequency."""
    con = _connect()
    try:
        rows = con.execute(
            """
            SELECT facility_type, COUNT(*) AS cnt
            FROM read_parquet(?)
            WHERE facility_type IS NOT NULL
            GROUP BY facility_type
            ORDER BY cnt DESC
            """,
            [nin_parquet_path],
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        con.close()


def count_filtered_nin_facilities(
    nin_parquet_path: str,
    filters: dict[str, Any],
    facility_types: tuple[str, ...] | list[str] | None = None,
) -> int:
    """Return total matching NIN facilities count (before map downsampling)."""
    nin_filters = {
        k: v
        for k, v in filters.items()
        if k in {"state", "district", "bbox"}
    }
    if facility_types is not None:
        nin_filters["facility_types"] = list(facility_types)
    return _count_filtered_nin_cached(nin_parquet_path, _freeze_filters(nin_filters))


@st.cache_data(show_spinner=False, ttl=3600)
def _count_filtered_nin_cached(
    nin_parquet_path: str,
    frozen_filters: tuple[tuple[str, Any], ...],
) -> int:
    fdict = {
        k: (list(v) if k == "facility_types" and v is not None else v)
        for k, v in frozen_filters
    }
    clauses: list[str] = []
    params: list[Any] = []

    state = fdict.get("state")
    if state and state != "All":
        clauses.append("state = ?")
        params.append(state)

    district = fdict.get("district")
    if district and district != "All":
        clauses.append("district = ?")
        params.append(district)

    bbox = fdict.get("bbox")
    if bbox is not None:
        lat_min, lat_max, lon_min, lon_max = bbox
        clauses.append("lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?")
        params.extend([float(lat_min), float(lat_max), float(lon_min), float(lon_max)])

    ftypes = fdict.get("facility_types")
    if ftypes is not None:
        if len(ftypes) == 0:
            clauses.append("1 = 0")
        else:
            placeholders = ", ".join(["?"] * len(ftypes))
            clauses.append(f"facility_type IN ({placeholders})")
            params.extend(ftypes)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    con = _connect()
    try:
        return int(
            con.execute(
                f"SELECT COUNT(*) FROM read_parquet(?) {where_sql}",
                [nin_parquet_path, *params],
            ).fetchone()[0]
        )
    finally:
        con.close()


def get_filtered_nin_facilities(
    nin_parquet_path: str,
    filters: dict[str, Any],
    facility_types: tuple[str, ...] | list[str] | None = None,
    max_points: int = 18000,
) -> pd.DataFrame:
    """Query filtered Govt Health Facilities with deterministic downsampling for all-India view."""
    nin_filters = {
        k: v
        for k, v in filters.items()
        if k in {"state", "district", "bbox"}
    }
    if facility_types is not None:
        nin_filters["facility_types"] = list(facility_types)
    return _get_filtered_nin_cached(nin_parquet_path, _freeze_filters(nin_filters), max_points)


@st.cache_data(show_spinner=False, ttl=3600)
def _get_filtered_nin_cached(
    nin_parquet_path: str,
    frozen_filters: tuple[tuple[str, Any], ...],
    max_points: int = 18000,
) -> pd.DataFrame:
    fdict = {
        k: (list(v) if k == "facility_types" and v is not None else v)
        for k, v in frozen_filters
    }
    clauses: list[str] = []
    params: list[Any] = []

    state = fdict.get("state")
    if state and state != "All":
        clauses.append("state = ?")
        params.append(state)

    district = fdict.get("district")
    if district and district != "All":
        clauses.append("district = ?")
        params.append(district)

    bbox = fdict.get("bbox")
    if bbox is not None:
        lat_min, lat_max, lon_min, lon_max = bbox
        clauses.append("lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?")
        params.extend([float(lat_min), float(lat_max), float(lon_min), float(lon_max)])

    ftypes = fdict.get("facility_types")
    if ftypes is not None:
        if len(ftypes) == 0:
            clauses.append("1 = 0")
        else:
            placeholders = ", ".join(["?"] * len(ftypes))
            clauses.append(f"facility_type IN ({placeholders})")
            params.extend(ftypes)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    con = _connect()
    try:
        total = int(
            con.execute(
                f"SELECT COUNT(*) FROM read_parquet(?) {where_sql}",
                [nin_parquet_path, *params],
            ).fetchone()[0]
        )
        if total == 0:
            return pd.DataFrame()

        if total > max_points:
            step = max(2, math.ceil(total / max_points))
            sql = f"""
                SELECT facility_name, facility_type, lat, lon, pincode, district, state
                FROM (
                    SELECT facility_name, facility_type, lat, lon, pincode, district, state,
                           ROW_NUMBER() OVER () AS rn
                    FROM read_parquet(?)
                    {where_sql}
                )
                WHERE rn % {step} = 0
                LIMIT {int(max_points)}
            """
        else:
            sql = f"""
                SELECT facility_name, facility_type, lat, lon, pincode, district, state
                FROM read_parquet(?)
                {where_sql}
            """
        df = con.execute(sql, [nin_parquet_path, *params]).df()
    finally:
        con.close()

    if df.empty:
        return df

    df["color"] = df["facility_type"].map(
        lambda t: NIN_FACILITY_COLORS.get(str(t), NIN_DEFAULT_COLOR)
    )
    df["tooltip_title"] = df["facility_name"].astype(str)
    df["tooltip_subtitle"] = df["facility_type"].astype(str) + " · Govt Health Facility (NIN)"
    df["tooltip_meta"] = (
        df["district"].astype(str) + ", " + df["state"].astype(str) + " | Pincode: " + df["pincode"].astype(str)
    )
    return df
