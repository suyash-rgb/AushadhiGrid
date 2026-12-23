"""Offline spatial enrichment pipeline for AushadhiGrid pharmacy datasets.

Requires `requirements-etl.txt`:
    geopandas, shapely, scipy, pandas, pyarrow

Usage:
    python scripts/enrich_spatial.py \
        --input data/private/unified_pharmacies.parquet \
        --output data/private/unified_pharmacies_enriched.parquet
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.config import (  # noqa: E402
    CITY_DEEP_DIVES,
    CORE_COLUMNS,
    CORE_PARQUET,
    DEGURBA_GEOJSON,
    ENRICHED_PARQUET,
    FORBIDDEN_COLUMNS,
    INDIA_BOUNDS,
    INDIA_RWI_PARQUET,
    SLUMS_GEO_DIR,
)


def _to_unit_sphere(lat_deg: np.ndarray, lon_deg: np.ndarray) -> np.ndarray:
    """Project (lat, lon) degrees onto 3D unit sphere for exact Haversine NN queries."""
    lat = np.radians(lat_deg)
    lon = np.radians(lon_deg)
    cos_lat = np.cos(lat)
    return np.column_stack((cos_lat * np.cos(lon), cos_lat * np.sin(lon), np.sin(lat)))


def _load_input(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype={"pincode": str})
    return pd.read_parquet(path)


def validate_and_clean(df: pd.DataFrame) -> pd.DataFrame:
    """Enforce zero-PII forbidden column check, core schema, and India bounds."""
    lower_map = {c.lower(): c for c in df.columns}
    forbidden_found = sorted(FORBIDDEN_COLUMNS.intersection(lower_map.keys()))
    if forbidden_found:
        orig = [lower_map[k] for k in forbidden_found]
        raise ValueError(
            f"Forbidden column(s) detected in input file: {', '.join(orig)}. "
            "Aborting enrichment — remove these columns before running."
        )

    missing = [c for c in CORE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required core column(s): {', '.join(missing)}")

    out = df.copy()
    out["pincode"] = out["pincode"].astype(str).str.strip()
    out["lat"] = pd.to_numeric(out["lat"], errors="coerce")
    out["lon"] = pd.to_numeric(out["lon"], errors="coerce")

    start_n = len(out)
    out = out.dropna(subset=["lat", "lon"]).copy()
    dropped_null = start_n - len(out)

    in_bounds = out["lat"].between(INDIA_BOUNDS["lat_min"], INDIA_BOUNDS["lat_max"]) & out[
        "lon"
    ].between(INDIA_BOUNDS["lon_min"], INDIA_BOUNDS["lon_max"])
    dropped_bounds = int((~in_bounds).sum())
    out = out.loc[in_bounds].reset_index(drop=True)

    print(
        f"[validate] Loaded {start_n:,} rows | dropped {dropped_null:,} null coords | "
        f"dropped {dropped_bounds:,} out-of-bounds | kept {len(out):,} rows."
    )
    return out


def enrich_degurba(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Join Copernicus GHSL / DEGURBA settlement zones if GeoJSON is present."""
    if not DEGURBA_GEOJSON.exists():
        print(f"[degurba] Not found ({DEGURBA_GEOJSON}) — setting zone_class='Unknown'.")
        gdf["zone_class"] = "Unknown"
        return gdf

    print(f"[degurba] Joining settlement polygons from {DEGURBA_GEOJSON} ...")
    zones = gpd.read_file(DEGURBA_GEOJSON).to_crs("EPSG:4326")
    if "zone_class" not in zones.columns:
        raise ValueError("DEGURBA GeoJSON must contain a `zone_class` property.")

    joined = gpd.sjoin(
        gdf,
        zones[["zone_class", "geometry"]],
        how="left",
        predicate="within",
    )
    if "index_right" in joined.columns:
        joined = joined.drop(columns=["index_right"])
    joined = joined.loc[~joined.index.duplicated(keep="first")].copy()
    joined["zone_class"] = joined["zone_class"].fillna("Unknown").astype(str)
    return joined


def enrich_rwi(df: pd.DataFrame) -> pd.DataFrame:
    """Assign nearest Meta RWI score & wealth_band using scipy cKDTree."""
    if not INDIA_RWI_PARQUET.exists():
        print(f"[rwi] Not found ({INDIA_RWI_PARQUET}) — skipping rwi_score & wealth_band.")
        return df

    print(f"[rwi] Running nearest-neighbor join against {INDIA_RWI_PARQUET} ...")
    rwi_df = pd.read_parquet(INDIA_RWI_PARQUET)
    rwi_xyz = _to_unit_sphere(
        rwi_df["latitude"].to_numpy(dtype=np.float64),
        rwi_df["longitude"].to_numpy(dtype=np.float64),
    )
    store_xyz = _to_unit_sphere(
        df["lat"].to_numpy(dtype=np.float64),
        df["lon"].to_numpy(dtype=np.float64),
    )
    tree = cKDTree(rwi_xyz)
    _, idxs = tree.query(store_xyz, k=1)

    df["rwi_score"] = rwi_df["rwi"].to_numpy(dtype=np.float64)[idxs].round(4)
    df["wealth_band"] = rwi_df["wealth_band"].to_numpy(dtype=str)[idxs]
    return df


def enrich_slums(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Compute within_500m_slum ONLY for cities with published slum GeoJSONs."""
    gdf["within_500m_slum"] = pd.array([pd.NA] * len(gdf), dtype="boolean")
    slum_files = sorted(SLUMS_GEO_DIR.glob("*.geojson"))
    if not slum_files:
        print(f"[slums] No GeoJSON files in {SLUMS_GEO_DIR} — leaving within_500m_slum as NA.")
        return gdf

    slug_to_meta = {meta["slug"]: (city, meta) for city, meta in CITY_DEEP_DIVES.items()}
    for path in slum_files:
        slug = path.stem.lower()
        print(f"[slums] Processing {path.name} ...")
        slums = gpd.read_file(path).to_crs("EPSG:3857")
        slum_buf = slums.copy()
        slum_buf["geometry"] = slum_buf.geometry.buffer(500)

        if slug in slug_to_meta:
            city_name, meta = slug_to_meta[slug]
            lat_min, lat_max, lon_min, lon_max = meta["bbox"]
            city_mask = gdf["lat"].between(lat_min, lat_max) & gdf["lon"].between(lon_min, lon_max)
            print(f"[slums] Matched {int(city_mask.sum()):,} stores in {city_name} bbox.")
        else:
            minx, miny, maxx, maxy = (
                gpd.GeoSeries(slum_buf.geometry, crs="EPSG:3857").to_crs("EPSG:4326").total_bounds
            )
            city_mask = gdf["lon"].between(minx, maxx) & gdf["lat"].between(miny, maxy)
            print(f"[slums] Matched {int(city_mask.sum()):,} stores in {slug} polygon bbox.")

        if not city_mask.any():
            continue

        subset = gdf.loc[city_mask, ["geometry"]].to_crs("EPSG:3857")
        hits = gpd.sjoin(subset, slum_buf[["geometry"]], how="inner", predicate="within")
        hit_indices = hits.index.unique()

        gdf.loc[city_mask, "within_500m_slum"] = False
        gdf.loc[hit_indices, "within_500m_slum"] = True

    return gdf


def main() -> None:
    parser = argparse.ArgumentParser(description="Enrich AushadhiGrid pharmacy stores offline.")
    parser.add_argument("--input", type=Path, default=CORE_PARQUET, help="Input Parquet or CSV path.")
    parser.add_argument(
        "--output",
        type=Path,
        default=ENRICHED_PARQUET,
        help="Output enriched Parquet path.",
    )
    args = parser.parse_args()

    raw_df = _load_input(args.input)
    clean_df = validate_and_clean(raw_df)

    gdf = gpd.GeoDataFrame(
        clean_df,
        geometry=gpd.points_from_xy(clean_df["lon"], clean_df["lat"]),
        crs="EPSG:4326",
    )

    gdf = enrich_degurba(gdf)
    gdf = enrich_slums(gdf)

    result = pd.DataFrame(gdf.drop(columns=["geometry"]))
    result = enrich_rwi(result)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_parquet(args.output, index=False, compression="zstd")
    size_mb = args.output.stat().st_size / (1024 * 1024)
    print(f"[done] Saved {len(result):,} rows to {args.output} ({size_mb:.2f} MB).")


if __name__ == "__main__":
    main()
