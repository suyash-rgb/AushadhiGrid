"""3-tier pharmacy dataset loader with DuckDB schema & privacy validation.

Resolution order:
1. Local private Parquet:
   - data/private/unified_pharmacies_enriched.parquet
   - data/private/unified_pharmacies.parquet
2. Kaggle dataset via kagglehub (using KAGGLE_API_TOKEN & KAGGLE_DATASET_HANDLE
   from Streamlit Secrets or environment variables).
3. Deterministic synthetic demo dataset fallback (written to a temporary Parquet
   file so DuckDB exercises the exact same query path as production).
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import duckdb
import streamlit as st

from src.config import (
    CORE_COLUMNS,
    CORE_PARQUET,
    ENRICHED_COLUMNS,
    ENRICHED_PARQUET,
    FORBIDDEN_COLUMNS,
    INDIA_BOUNDS,
    JAN_AUSHADHI_KAGGLE_HANDLE,
    NIN_KAGGLE_HANDLE,
    NIN_PARQUET,
    PRIVATE_CHAINS_KAGGLE_HANDLE,
)


@dataclass
class DataSource:
    parquet_path: str
    mode: str  # "LOCAL_ENRICHED" | "LOCAL_CORE" | "KAGGLE" | "DEMO"
    source_label: str
    columns: list[str]
    has_enriched_cols: bool
    warnings: list[str] = field(default_factory=list)


def validate_columns(columns: Iterable[str], source_name: str = "dataset") -> list[str]:
    """Validate required core columns and fail fast if any forbidden column exists."""
    col_list = list(columns)
    lower_map = {c.lower(): c for c in col_list}

    forbidden_found = sorted(FORBIDDEN_COLUMNS.intersection(lower_map.keys()))
    if forbidden_found:
        orig = [lower_map[k] for k in forbidden_found]
        raise ValueError(
            f"Privacy/schema guardrail triggered in {source_name}: "
            f"forbidden column(s) detected: {', '.join(orig)}. "
            "Remove PII / disallowed columns before loading into AushadhiGrid."
        )

    missing_core = [c for c in CORE_COLUMNS if c not in col_list]
    if missing_core:
        raise ValueError(
            f"Schema mismatch in {source_name}: missing required column(s): "
            f"{', '.join(missing_core)}."
        )

    return col_list


def inspect_parquet_columns(parquet_path: Path | str) -> list[str]:
    """Read column names from a Parquet file via DuckDB without loading rows."""
    con = duckdb.connect(":memory:")
    try:
        desc = con.execute(
            "DESCRIBE SELECT * FROM read_parquet(?)", [str(parquet_path)]
        ).fetchall()
        return [row[0] for row in desc]
    finally:
        con.close()


def _get_secret(key: str) -> str | None:
    """Safely read a key from environment variables or st.secrets without crashing."""
    env_val = os.environ.get(key)
    if env_val:
        return env_val
    try:
        val = st.secrets.get(key)
        return str(val) if val else None
    except Exception:
        return None


@st.cache_data(ttl=86400, show_spinner=False)
def _download_kaggle_dataset(dataset_handle: str, token: str | None) -> str:
    """Download a Kaggle dataset via kagglehub and return the local path."""
    if token:
        os.environ["KAGGLE_API_TOKEN"] = token
    import kagglehub

    return str(kagglehub.dataset_download(dataset_handle))


def _find_best_parquet_in_dir(directory: Path) -> Path | None:
    """Prefer enriched parquet over core parquet when scanning a downloaded folder."""
    parquet_files = sorted(directory.rglob("*.parquet"))
    if not parquet_files:
        return None
    for candidate in parquet_files:
        if "enriched" in candidate.name.lower():
            return candidate
    for candidate in parquet_files:
        if "unified_pharmacies" in candidate.name.lower():
            return candidate
    return parquet_files[0]


@st.cache_resource(show_spinner=False)
def _get_unified_kaggle_parquet_path() -> tuple[str | None, str]:
    """Download & merge public Jan Aushadhi + top 10 private chains into the 10-col schema."""
    cached_pq = Path(tempfile.gettempdir()) / "aushadhigrid_unified_public_private_v1.parquet"
    if cached_pq.exists():
        return str(cached_pq), "Kaggle Public (Jan Aushadhi + 10 Private Chains)"

    token = _get_secret("KAGGLE_API_TOKEN")
    ja_csv: Path | None = None
    priv_csv: Path | None = None

    try:
        ja_dir = Path(_download_kaggle_dataset(JAN_AUSHADHI_KAGGLE_HANDLE, token))
        ja_files = sorted(ja_dir.rglob("*.csv"))
        ja_csv = ja_files[0] if ja_files else None
    except Exception:
        ja_csv = None

    try:
        priv_dir = Path(_download_kaggle_dataset(PRIVATE_CHAINS_KAGGLE_HANDLE, token))
        priv_files = sorted(priv_dir.rglob("*.csv"))
        priv_csv = priv_files[0] if priv_files else None
    except Exception:
        priv_csv = None

    if not ja_csv and not priv_csv:
        return None, ""

    select_parts: list[str] = []
    params: list = []

    if ja_csv:
        select_parts.append(
            """
            SELECT
                'pmbjk_' || LPAD(CAST(ROW_NUMBER() OVER () AS VARCHAR), 5, '0') AS store_id,
                'Jan Aushadhi' AS chain,
                'Public' AS sector,
                COALESCE(NULLIF(TRIM(CAST(kendra_name AS VARCHAR)), ''), 'Jan Aushadhi Kendra') AS store_name,
                CAST(latitude AS DOUBLE) AS lat,
                CAST(longitude AS DOUBLE) AS lon,
                COALESCE(CAST(pincode AS VARCHAR), '') AS pincode,
                COALESCE(TRIM(CAST(district AS VARCHAR)), '') AS city,
                COALESCE(TRIM(CAST(district AS VARCHAR)), '') AS district,
                CASE TRIM(CAST(state AS VARCHAR))
                    WHEN 'Andaman And Nicobar Islands' THEN 'Andaman and Nicobar Islands'
                    WHEN 'Jammu And Kashmir' THEN 'Jammu and Kashmir'
                    WHEN 'The Dadra And Nagar Haveli And Daman And Diu' THEN 'Dadra and Nagar Haveli and Daman and Diu'
                    ELSE TRIM(CAST(state AS VARCHAR))
                END AS state
            FROM read_csv_auto(?, sample_size=20000)
            WHERE latitude BETWEEN ? AND ?
              AND longitude BETWEEN ? AND ?
            """
        )
        params.extend(
            [
                str(ja_csv),
                INDIA_BOUNDS["lat_min"],
                INDIA_BOUNDS["lat_max"],
                INDIA_BOUNDS["lon_min"],
                INDIA_BOUNDS["lon_max"],
            ]
        )

    if priv_csv:
        select_parts.append(
            """
            SELECT
                'priv_' || LPAD(CAST(ROW_NUMBER() OVER () AS VARCHAR), 5, '0') AS store_id,
                TRIM(CAST(chain AS VARCHAR)) AS chain,
                'Private' AS sector,
                COALESCE(NULLIF(TRIM(CAST(store_name AS VARCHAR)), ''), TRIM(CAST(chain AS VARCHAR))) AS store_name,
                CAST(lat AS DOUBLE) AS lat,
                CAST(lon AS DOUBLE) AS lon,
                COALESCE(CAST(pincode AS VARCHAR), '') AS pincode,
                COALESCE(TRIM(CAST(city AS VARCHAR)), '') AS city,
                COALESCE(TRIM(CAST(district AS VARCHAR)), '') AS district,
                TRIM(CAST(state AS VARCHAR)) AS state
            FROM read_csv_auto(?, sample_size=20000)
            WHERE lat BETWEEN ? AND ?
              AND lon BETWEEN ? AND ?
            """
        )
        params.extend(
            [
                str(priv_csv),
                INDIA_BOUNDS["lat_min"],
                INDIA_BOUNDS["lat_max"],
                INDIA_BOUNDS["lon_min"],
                INDIA_BOUNDS["lon_max"],
            ]
        )

    union_sql = " UNION ALL ".join(select_parts)
    if ja_csv and priv_csv:
        label = "Kaggle Public (Jan Aushadhi + 10 Private Chains)"
    elif ja_csv:
        label = "Kaggle Public (Jan Aushadhi Kendras)"
    else:
        label = "Kaggle Public (Top 10 Private Chains)"

    out_path = cached_pq if (ja_csv and priv_csv) else (
        Path(tempfile.gettempdir()) / "aushadhigrid_partial_kaggle_v1.parquet"
    )
    con = duckdb.connect(":memory:")
    try:
        con.execute(
            f"COPY ({union_sql}) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",
            [*params, str(out_path)],
        )
    finally:
        con.close()
    return str(out_path), label


def _build_source(
    parquet_path: Path | str,
    mode: str,
    source_label: str,
    warnings: list[str] | None = None,
) -> DataSource:
    cols = inspect_parquet_columns(parquet_path)
    validate_columns(cols, source_name=source_label)
    has_enriched = any(c in cols for c in ENRICHED_COLUMNS)
    return DataSource(
        parquet_path=str(parquet_path),
        mode=mode,
        source_label=source_label,
        columns=cols,
        has_enriched_cols=has_enriched,
        warnings=list(warnings or []),
    )


def resolve_store_source() -> DataSource | None:
    """Resolve the active pharmacy dataset across Local -> Kaggle Private -> Kaggle Public."""
    warnings: list[str] = []

    # Tier 1: Local private Parquet
    for candidate, mode, label in [
        (ENRICHED_PARQUET, "LOCAL_ENRICHED", "Local Enriched Parquet"),
        (CORE_PARQUET, "LOCAL_CORE", "Local Core Parquet"),
    ]:
        if candidate.exists():
            try:
                return _build_source(candidate, mode=mode, source_label=label, warnings=warnings)
            except Exception as exc:
                warnings.append(f"Skipped `{candidate.name}`: {exc}")

    # Tier 2: KaggleHub (private or configured dataset)
    dataset_handle = _get_secret("KAGGLE_DATASET_HANDLE")
    token = _get_secret("KAGGLE_API_TOKEN")
    if dataset_handle:
        try:
            dl_dir = Path(_download_kaggle_dataset(dataset_handle, token))
            pq_path = _find_best_parquet_in_dir(dl_dir)
            if pq_path is None:
                warnings.append(
                    f"Kaggle dataset `{dataset_handle}` downloaded, but no `.parquet` file was found."
                )
            else:
                return _build_source(
                    pq_path,
                    mode="KAGGLE",
                    source_label=f"Kaggle ({dataset_handle})",
                    warnings=warnings,
                )
        except Exception as exc:
            warnings.append(f"Could not load Kaggle dataset `{dataset_handle}`: {exc}")

    # Tier 3: Unified public Kaggle datasets (Jan Aushadhi + Top 10 Private Chains)
    try:
        unified_path, label = _get_unified_kaggle_parquet_path()
        if unified_path:
            return _build_source(
                unified_path,
                mode="KAGGLE_PUBLIC",
                source_label=label,
                warnings=warnings,
            )
    except Exception as exc:
        warnings.append(f"Could not load public Kaggle pharmacy datasets: {exc}")

    return None


def get_optional_nin_parquet() -> Path | None:
    """Return path to optional NIN health facilities Parquet if available."""
    return NIN_PARQUET if NIN_PARQUET.exists() else None


@st.cache_data(ttl=86400, show_spinner=False)
def resolve_nin_parquet() -> str | None:
    """Resolve NIN Govt Health Facilities Parquet (Local -> KaggleHub CSV->Parquet).

    Strictly strips PII/address columns (address, street, landline_number, etc.)
    and keeps only the 7 safe schema columns within India's bounding box.
    """
    if NIN_PARQUET.exists():
        return str(NIN_PARQUET)

    cached_pq = Path(tempfile.gettempdir()) / "aushadhigrid_nin_facilities_v1.parquet"
    if cached_pq.exists():
        return str(cached_pq)

    try:
        token = _get_secret("KAGGLE_API_TOKEN")
        dl_dir = Path(_download_kaggle_dataset(NIN_KAGGLE_HANDLE, token))
        pq_files = sorted(dl_dir.rglob("*.parquet"))
        if pq_files:
            src_file = pq_files[0]
            read_expr = "read_parquet(?)"
        else:
            csv_files = sorted(dl_dir.rglob("*.csv"))
            if not csv_files:
                return None
            src_file = csv_files[0]
            read_expr = "read_csv_auto(?, sample_size=20000)"

        con = duckdb.connect(":memory:")
        try:
            con.execute(
                f"""
                COPY (
                    SELECT
                        TRIM(CAST(health_facility_name AS VARCHAR)) AS facility_name,
                        COALESCE(TRIM(CAST(facility_type AS VARCHAR)), 'Others') AS facility_type,
                        CAST(latitude AS DOUBLE) AS lat,
                        CAST(longitude AS DOUBLE) AS lon,
                        COALESCE(CAST(pincode AS VARCHAR), '') AS pincode,
                        TRIM(CAST(district_name AS VARCHAR)) AS district,
                        TRIM(CAST(state_name AS VARCHAR)) AS state
                    FROM {read_expr}
                    WHERE latitude BETWEEN ? AND ?
                      AND longitude BETWEEN ? AND ?
                ) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)
                """,
                [
                    str(src_file),
                    INDIA_BOUNDS["lat_min"],
                    INDIA_BOUNDS["lat_max"],
                    INDIA_BOUNDS["lon_min"],
                    INDIA_BOUNDS["lon_max"],
                    str(cached_pq),
                ],
            )
        finally:
            con.close()
        return str(cached_pq)
    except Exception:
        return None
