"""Download and prepare open-source India boundaries and Meta RWI socio-economic layer.

Usage:
    python scripts/fetch_geo_layers.py
    python scripts/fetch_geo_layers.py --skip-rwi
    python scripts/fetch_geo_layers.py --simplify --force

Data sources:
- Primary India state boundaries (~3.9 MB):
  https://raw.githubusercontent.com/udit-001/india-maps-data/main/geojson/india.geojson
- Fallback option (CC BY 4.0, 15 MB raw — simplify to <2 MB before committing):
  datameet/maps -> website/docs/data/geojson/states.geojson
  NOTE: Do NOT use the legacy india-land-simplified.geojson (incomplete northern coverage).
- On-demand state-level district boundaries (fetched lazily by src/geo_layers.py):
  https://cdn.jsdelivr.net/gh/udit-001/india-maps-data@main/geojson/states/{state_slug}.geojson
- Meta Relative Wealth Index (HDX, 19.7 MB CSV, 2021 vintage, India + Pakistan):
  Filtered to India bounds (6.0-38.0 N, 68.0-98.0 E), optionally polygon-clipped if
  geopandas is installed, and saved as compact Parquet.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests

# Allow importing from repository root when run as `python scripts/fetch_geo_layers.py`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.config import (  # noqa: E402
    GEO_DIR,
    INDIA_BOUNDS,
    INDIA_RWI_PARQUET,
    INDIA_RWI_ZONES_GEOJSON,
    INDIA_STATES_GEOJSON,
    INDIA_STATES_SIMPLIFIED_GEOJSON,
    INDIA_STATES_URL,
    META_RWI_URL,
    SLUMS_GEO_DIR,
    STATES_GEO_DIR,
    WEALTH_BANDS,
)

STATE_PROPERTY_CANDIDATES = (
    "state_name",
    "st_nm",
    "ST_NM",
    "NAME_1",
    "name_1",
    "STATE",
    "state",
    "NAME",
    "name",
)


def normalize_geojson_names(
    geojson: dict,
    target_key: str,
    candidates: tuple[str, ...],
) -> tuple[dict, list[str]]:
    """Ensure every feature carries `target_key` normalized from known candidate keys."""
    source_keys: set[str] = set()
    for feature in geojson.get("features", []):
        props = feature.setdefault("properties", {})
        if target_key not in props or not props[target_key]:
            found = next((k for k in candidates if k in props and props[k]), None)
            if found:
                source_keys.add(found)
                props[target_key] = str(props[found]).strip()
            else:
                props[target_key] = "Unknown"
        else:
            source_keys.add(target_key)
            props[target_key] = str(props[target_key]).strip()
    return geojson, sorted(source_keys)


def _format_mb(path: Path) -> str:
    return f"{path.stat().st_size / (1024 * 1024):.2f} MB"


def fetch_india_states(force: bool = False, simplify: bool = False) -> Path:
    """Download India state boundaries and normalize the state name property."""
    GEO_DIR.mkdir(parents=True, exist_ok=True)
    STATES_GEO_DIR.mkdir(parents=True, exist_ok=True)
    SLUMS_GEO_DIR.mkdir(parents=True, exist_ok=True)

    if INDIA_STATES_GEOJSON.exists() and not force:
        print(f"[states] Already exists: {INDIA_STATES_GEOJSON} ({_format_mb(INDIA_STATES_GEOJSON)})")
        with INDIA_STATES_GEOJSON.open("r", encoding="utf-8") as f:
            geojson = json.load(f)
    else:
        print(f"[states] Downloading {INDIA_STATES_URL} ...")
        resp = requests.get(INDIA_STATES_URL, timeout=60)
        resp.raise_for_status()
        geojson = resp.json()

        features = geojson.get("features", [])
        if not features:
            raise RuntimeError("Downloaded GeoJSON contains zero features.")

        detected_keys = sorted(
            {k for feat in features for k in feat.get("properties", {}).keys()}
        )
        print(f"[states] Detected property keys: {detected_keys}")

        geojson, source_keys = normalize_geojson_names(
            geojson, "state_name", STATE_PROPERTY_CANDIDATES
        )
        print(f"[states] Normalized `state_name` from key(s): {source_keys}")
        print(f"[states] Feature count: {len(features)}")

        with INDIA_STATES_GEOJSON.open("w", encoding="utf-8") as f:
            json.dump(geojson, f, separators=(",", ":"))
        print(f"[states] Saved: {INDIA_STATES_GEOJSON} ({_format_mb(INDIA_STATES_GEOJSON)})")

    if simplify:
        _simplify_states(INDIA_STATES_GEOJSON, INDIA_STATES_SIMPLIFIED_GEOJSON)

    return INDIA_STATES_GEOJSON


def _simplify_states(src_path: Path, dst_path: Path, tolerance: float = 0.015) -> None:
    """Optionally create a lighter simplified GeoJSON if geopandas/shapely is installed."""
    try:
        import geopandas as gpd
    except ImportError:
        print(
            "[states] Skipping simplification: `geopandas` is not installed. "
            "Install `requirements-etl.txt` to enable --simplify."
        )
        return

    print(f"[states] Simplifying with tolerance={tolerance} ...")
    gdf = gpd.read_file(src_path)
    gdf["geometry"] = gdf["geometry"].simplify(tolerance=tolerance, preserve_topology=True)
    gdf.to_file(dst_path, driver="GeoJSON")
    print(f"[states] Saved simplified: {dst_path} ({_format_mb(dst_path)})")


def _pip_ring(px: np.ndarray, py: np.ndarray, ring: np.ndarray) -> np.ndarray:
    """Vectorized ray-casting point-in-polygon test for a single GeoJSON ring."""
    xs = ring[:, 0]
    ys = ring[:, 1]
    x1, y1 = xs[:-1], ys[:-1]
    x2, y2 = xs[1:], ys[1:]
    cond = (y1 > py[:, None]) != (y2 > py[:, None])
    denom = np.where(y2 != y1, y2 - y1, 1e-12)
    x_int = (x2 - x1) * (py[:, None] - y1) / denom + x1
    crossings = cond & (px[:, None] < x_int)
    return (crossings.sum(axis=1) % 2) == 1


def _clip_and_aggregate_rwi_polygons(
    df: pd.DataFrame,
    states_geojson_path: Path,
) -> tuple[pd.DataFrame, dict]:
    """Clip RWI points strictly to India polygons and build district socio-economic GeoJSON."""
    with states_geojson_path.open("r", encoding="utf-8") as f:
        geojson = json.load(f)

    pts_lon = df["longitude"].to_numpy(dtype=np.float64)
    pts_lat = df["latitude"].to_numpy(dtype=np.float64)
    rwi_vals = df["rwi"].to_numpy(dtype=np.float64)
    n_pts = len(pts_lon)

    inside_any = np.zeros(n_pts, dtype=bool)
    dist_means: list[float | None] = []

    print("[rwi] Clipping points strictly to India polygons (pure-NumPy ray-casting) ...")
    for feat in geojson.get("features", []):
        geom = feat.get("geometry", {})
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])

        feat_mask = np.zeros(n_pts, dtype=bool)
        for poly in polys:
            if not poly:
                continue
            outer = np.asarray(poly[0], dtype=np.float64)
            minx, miny = outer[:, 0].min(), outer[:, 1].min()
            maxx, maxy = outer[:, 0].max(), outer[:, 1].max()
            cand_idx = np.where(
                (pts_lon >= minx)
                & (pts_lon <= maxx)
                & (pts_lat >= miny)
                & (pts_lat <= maxy)
            )[0]
            if len(cand_idx) == 0:
                continue
            hit_idx = cand_idx[_pip_ring(pts_lon[cand_idx], pts_lat[cand_idx], outer)]
            if len(hit_idx) > 0 and len(poly) > 1:
                for hole_coords in poly[1:]:
                    hole = np.asarray(hole_coords, dtype=np.float64)
                    hit_idx = hit_idx[~_pip_ring(pts_lon[hit_idx], pts_lat[hit_idx], hole)]
            feat_mask[hit_idx] = True

        inside_any |= feat_mask
        dist_means.append(float(rwi_vals[feat_mask].mean()) if feat_mask.any() else None)

    clipped_df = df.loc[inside_any].copy()
    print(f"[rwi] Polygon clip kept {len(clipped_df):,} / {n_pts:,} rows strictly inside India.")

    # Assign 5 quantile wealth bands across India-clipped points
    clipped_df["wealth_band"] = pd.qcut(
        clipped_df["rwi"],
        q=5,
        labels=WEALTH_BANDS,
        duplicates="drop",
    ).astype(str)

    # Compute quantile thresholds for district-level socio-economic polygons
    valid_means = pd.Series([m for m in dist_means if m is not None], dtype="float64")
    if not valid_means.empty:
        _, bins = pd.qcut(valid_means, q=5, retbins=True, duplicates="drop")
        bins[0] = -float("inf")
        bins[-1] = float("inf")
    else:
        bins = [-float("inf"), float("inf")]

    zone_features = []
    for feat, mean_val in zip(geojson.get("features", []), dist_means):
        props = dict(feat.get("properties", {}))
        if mean_val is None:
            band = "Middle"
            rwi_rounded = None
        else:
            band_idx = int(np.searchsorted(bins[1:-1], mean_val, side="right"))
            band = WEALTH_BANDS[min(band_idx, len(WEALTH_BANDS) - 1)]
            rwi_rounded = round(mean_val, 4)
        props["rwi_mean"] = rwi_rounded
        props["wealth_band"] = band
        zone_features.append(
            {
                "type": feat.get("type", "Feature"),
                "geometry": feat.get("geometry"),
                "properties": props,
            }
        )

    zones_geojson = {"type": "FeatureCollection", "features": zone_features}
    return clipped_df, zones_geojson


def fetch_meta_rwi(states_geojson_path: Path, force: bool = False) -> Path | None:
    """Download Meta Relative Wealth Index CSV, clip to India polygons, and save Parquet + GeoJSON."""
    if INDIA_RWI_PARQUET.exists() and INDIA_RWI_ZONES_GEOJSON.exists() and not force:
        print(f"[rwi] Already exists: {INDIA_RWI_PARQUET} ({_format_mb(INDIA_RWI_PARQUET)})")
        return INDIA_RWI_PARQUET

    print(f"[rwi] Downloading Meta RWI CSV from HDX ...")
    resp = requests.get(META_RWI_URL, timeout=180)
    resp.raise_for_status()

    df = pd.read_csv(io.BytesIO(resp.content))
    df.columns = [c.strip().lower() for c in df.columns]

    lat_col = "latitude" if "latitude" in df.columns else "lat"
    lon_col = "longitude" if "longitude" in df.columns else "lon"
    if lat_col not in df.columns or lon_col not in df.columns or "rwi" not in df.columns:
        raise RuntimeError(f"Unexpected RWI CSV columns: {list(df.columns)}")

    df = df.rename(columns={lat_col: "latitude", lon_col: "longitude"})
    df = df[["latitude", "longitude", "rwi"]].dropna()
    before = len(df)

    # Filter to India bounding box first
    mask = df["latitude"].between(INDIA_BOUNDS["lat_min"], INDIA_BOUNDS["lat_max"]) & df[
        "longitude"
    ].between(INDIA_BOUNDS["lon_min"], INDIA_BOUNDS["lon_max"])
    df = df.loc[mask].copy()
    print(f"[rwi] Bounding-box filter kept {len(df):,} / {before:,} rows.")

    df, zones_geojson = _clip_and_aggregate_rwi_polygons(df, states_geojson_path)

    df["latitude"] = df["latitude"].astype("float32")
    df["longitude"] = df["longitude"].astype("float32")
    df["rwi"] = df["rwi"].astype("float32")

    df.to_parquet(INDIA_RWI_PARQUET, index=False, compression="zstd")
    print(f"[rwi] Saved: {INDIA_RWI_PARQUET} ({_format_mb(INDIA_RWI_PARQUET)}, {len(df):,} rows)")

    with INDIA_RWI_ZONES_GEOJSON.open("w", encoding="utf-8") as f:
        json.dump(zones_geojson, f, separators=(",", ":"))
    print(
        f"[rwi] Saved polygon zones: {INDIA_RWI_ZONES_GEOJSON} "
        f"({_format_mb(INDIA_RWI_ZONES_GEOJSON)}, {len(zones_geojson['features'])} polygons)"
    )
    return INDIA_RWI_PARQUET


def print_next_steps() -> None:
    """Print instructions for optional heavier layers."""
    print("\n--- Optional Additional Geo Layers ---")
    print("1. Copernicus GHSL / DEGURBA Settlement Zones:")
    print("   Save simplified polygons (<5-10 MB) with a `zone_class` property to:")
    print("   data/geo/india_degurba_zones.geojson")
    print("   Allowed values: 'Urban Centre', 'Suburb / Town', 'Rural'.")
    print("\n2. City-Level Municipal Slum Polygons:")
    print("   Source: https://github.com/yashveeeeeeer/india-geodata")
    print("   Save per-city GeoJSONs (Mumbai, Delhi, Bengaluru, Hyderabad) to:")
    print("   data/geo/slums/{city_slug}.geojson  (e.g., data/geo/slums/mumbai.geojson)")
    print("\n3. District Boundaries:")
    print("   No upfront download required — cached automatically on state selection via:")
    print("   https://cdn.jsdelivr.net/gh/udit-001/india-maps-data@main/geojson/states/{state_slug}.geojson")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch open-source India geo layers for AushadhiGrid.")
    parser.add_argument("--skip-rwi", action="store_true", help="Skip downloading Meta RWI CSV.")
    parser.add_argument(
        "--simplify",
        action="store_true",
        help="Also write india_states_simplified.geojson (requires geopandas/shapely).",
    )
    parser.add_argument("--force", action="store_true", help="Re-download existing files.")
    args = parser.parse_args()

    states_path = fetch_india_states(force=args.force, simplify=args.simplify)
    if not args.skip_rwi:
        fetch_meta_rwi(states_path, force=args.force)
    else:
        print("[rwi] Skipped (--skip-rwi).")

    print_next_steps()


if __name__ == "__main__":
    main()
