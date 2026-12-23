"""GeoJSON boundary loaders, Meta RWI Parquet queries, and caching helpers."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import requests
import streamlit as st

from src.config import (
    CITY_DEEP_DIVES,
    DEFAULT_VIEW,
    DEGURBA_GEOJSON,
    INDIA_RWI_PARQUET,
    INDIA_RWI_ZONES_GEOJSON,
    INDIA_STATES_GEOJSON,
    INDIA_STATES_SIMPLIFIED_GEOJSON,
    SLUMS_GEO_DIR,
    STATE_DISTRICTS_URL_TEMPLATE,
    STATES_GEO_DIR,
    WEALTH_BAND_COLORS,
    ZONE_CLASS_COLORS,
    state_to_slug,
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

DISTRICT_PROPERTY_CANDIDATES = (
    "district_name",
    "district",
    "DISTRICT",
    "dtname",
    "DTNAME",
    "NAME_2",
    "name_2",
    "NAME",
    "name",
)


def _first_matching_key(props: dict[str, Any], candidates: tuple[str, ...]) -> str | None:
    for key in candidates:
        if key in props and props[key]:
            return key
    return None


def normalize_geojson_names(
    geojson: dict[str, Any],
    target_key: str,
    candidates: tuple[str, ...],
) -> tuple[dict[str, Any], list[str]]:
    """Ensure every feature carries `target_key` plus tooltip fields."""
    source_keys: set[str] = set()
    for feature in geojson.get("features", []):
        props = feature.setdefault("properties", {})
        if target_key not in props or not props[target_key]:
            found = _first_matching_key(props, candidates)
            if found:
                source_keys.add(found)
                props[target_key] = str(props[found]).strip()
            else:
                props[target_key] = "Unknown"
        else:
            source_keys.add(target_key)
            props[target_key] = str(props[target_key]).strip()

        label = props[target_key]
        district_label = props.get("district") or props.get("district_name")
        if target_key == "state_name" and district_label:
            props.setdefault("tooltip_title", str(district_label).strip())
            props.setdefault("tooltip_subtitle", f"{label} · State/UT Boundary")
        else:
            props.setdefault("tooltip_title", label)
            props.setdefault(
                "tooltip_subtitle",
                "State / UT Boundary" if target_key == "state_name" else "District Boundary",
            )
        props.setdefault("tooltip_meta", "Click to inspect or filter in sidebar")

    return geojson, sorted(source_keys)


@st.cache_resource(show_spinner=False)
def load_india_states_geojson() -> dict[str, Any] | None:
    """Load India state boundaries (preferring simplified GeoJSON if available)."""
    target = (
        INDIA_STATES_SIMPLIFIED_GEOJSON
        if INDIA_STATES_SIMPLIFIED_GEOJSON.exists()
        else INDIA_STATES_GEOJSON
    )
    if not target.exists():
        return None
    with target.open("r", encoding="utf-8") as f:
        data = json.load(f)
    data, _ = normalize_geojson_names(data, "state_name", STATE_PROPERTY_CANDIDATES)
    return data


@st.cache_resource(show_spinner=False)
def load_state_districts_geojson(state_name: str) -> dict[str, Any] | None:
    """Lazy-load district boundaries for a single state, caching to disk on first fetch."""
    if not state_name or state_name == "All":
        return None

    slug = state_to_slug(state_name)
    STATES_GEO_DIR.mkdir(parents=True, exist_ok=True)
    local_path = STATES_GEO_DIR / f"{slug}.geojson"

    data: dict[str, Any] | None = None
    if local_path.exists():
        try:
            with local_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = None

    if data is None:
        url = STATE_DISTRICTS_URL_TEMPLATE.format(state_slug=slug)
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code != 200:
                return None
            data = resp.json()
            data, _ = normalize_geojson_names(
                data, "district_name", DISTRICT_PROPERTY_CANDIDATES
            )
            with local_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, separators=(",", ":"))
            return data
        except Exception:
            return None

    data, _ = normalize_geojson_names(data, "district_name", DISTRICT_PROPERTY_CANDIDATES)
    return data


def _extract_coords(geom_coords: Any, out: list[tuple[float, float]]) -> None:
    """Recursively collect (lon, lat) pairs from GeoJSON coordinate arrays."""
    if not geom_coords:
        return
    if isinstance(geom_coords[0], (int, float)):
        out.append((float(geom_coords[0]), float(geom_coords[1])))
        return
    for item in geom_coords:
        _extract_coords(item, out)


def compute_state_view(
    state_name: str,
    states_geojson: dict[str, Any] | None,
) -> dict[str, float]:
    """Compute a fitted ViewState dict for a selected state without Shapely."""
    if not states_geojson or not state_name or state_name == "All":
        return dict(DEFAULT_VIEW)

    target_lower = state_name.strip().lower()
    pts: list[tuple[float, float]] = []
    for feat in states_geojson.get("features", []):
        props = feat.get("properties", {})
        name = str(props.get("state_name", "")).strip().lower()
        if name == target_lower:
            geom = feat.get("geometry", {})
            _extract_coords(geom.get("coordinates", []), pts)

    if not pts:
        return dict(DEFAULT_VIEW)

    lons = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    span = max(max_lon - min_lon, max_lat - min_lat, 0.5)

    zoom = 9.0 - math.log2(span + 0.5)
    zoom = max(4.6, min(7.6, zoom))

    return {
        "latitude": (min_lat + max_lat) / 2.0,
        "longitude": (min_lon + max_lon) / 2.0,
        "zoom": round(zoom, 2),
    }


def get_state_bbox(
    state_name: str,
    states_geojson: dict[str, Any] | None,
) -> tuple[float, float, float, float] | None:
    """Return (lat_min, lat_max, lon_min, lon_max) for a state."""
    if not states_geojson or not state_name or state_name == "All":
        return None
    target_lower = state_name.strip().lower()
    pts: list[tuple[float, float]] = []
    for feat in states_geojson.get("features", []):
        props = feat.get("properties", {})
        if str(props.get("state_name", "")).strip().lower() == target_lower:
            _extract_coords(feat.get("geometry", {}).get("coordinates", []), pts)
    if not pts:
        return None
    lons = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    return (min(lats), max(lats), min(lons), max(lons))


def filter_state_geojson(
    states_geojson: dict[str, Any] | None,
    state_name: str,
) -> dict[str, Any] | None:
    """Slice india_states.geojson in-memory to only the selected state's polygons."""
    if not states_geojson or not state_name or state_name == "All":
        return None
    target_lower = state_name.strip().lower()
    matched: list[dict[str, Any]] = []
    for feat in states_geojson.get("features", []):
        props = feat.get("properties", {})
        if str(props.get("state_name", "")).strip().lower() == target_lower:
            new_props = dict(props)
            dist = new_props.get("district") or new_props.get("district_name") or state_name
            new_props["district_name"] = str(dist).strip()
            new_props["tooltip_title"] = new_props["district_name"]
            new_props["tooltip_subtitle"] = f"{state_name} · District"
            matched.append(
                {
                    "type": feat.get("type", "Feature"),
                    "geometry": feat.get("geometry"),
                    "properties": new_props,
                }
            )
    if not matched:
        return None
    return {"type": "FeatureCollection", "features": matched}


_DISTRICT_ALIASES: dict[str, str] = {
    # Andaman & Nicobar
    "south andamans": "south andaman",
    # Andhra Pradesh
    "ananthapuramu": "anantapur",
    "sri potti sriramulu nellore": "s.p.s. nellore",
    "y.s.r.": "y.s.r. kadapa",
    # Arunachal Pradesh
    "leparada": "lepa rada",
    "dibang valley": "upper dibang valley",
    # Assam
    "kamrup metro": "kamrup metropolitan",
    "marigaon": "morigaon",
    "south salmara mancachar": "south salmara mankachar",
    # Bihar
    "kaimur (bhabua)": "kaimur",
    "pashchim champaran": "west champaran",
    "purbi champaran": "east champaran",
    # Chhattisgarh
    "balodabazar bhatapara": "baloda bazar",
    "balrampur ramanujganj": "balrampur",
    "bemetara": "bametara",
    "gariyaband": "gariaband",
    "korea": "koriya",
    # Gujarat
    "arvalli": "aravalli",
    "banas kantha": "banaskantha",
    "chhotaudepur": "chhota udaipur",
    "dangs": "dang",
    "kachchh": "kutch",
    "mahesana": "mehsana",
    "panch mahals": "panchmahal",
    "sabar kantha": "sabarkantha",
    # Haryana
    "charki dadri": "charkhi dadri",
    # Himachal Pradesh
    "lahul and spiti": "lahaul and spiti",
    # Jammu & Kashmir
    "poonch": "punch",
    "shopian": "shopiyan",
    # Jharkhand
    "east singhbum": "east singhbhum",
    "sahebganj": "sahibganj",
    # Karnataka
    "davangere": "davanagere",
    # Ladakh & Lakshadweep
    "leh ladakh": "leh",
    "lakshadweep district": "lakshadweep",
    # Madhya Pradesh
    "agar-malwa": "agar malwa",
    "khandwa (east nimar)": "khandwa",
    "khargone (west nimar)": "khargone",
    "narmadapuram": "hoshangabad",
    "narsimhapur": "narsinghpur",
    # Maharashtra
    "chhatrapati sambhajinagar": "aurangabad",
    "dharashiv": "osmanabad",
    "ahilyanagar": "ahmednagar",
    # Meghalaya & Mizoram
    "ri bhoi": "ribhoi",
    "siaha": "saiha",
    # Odisha
    "anugul": "angul",
    "baleshwar": "balasore",
    "jagatsinghapur": "jagatsinghpur",
    "jajapur": "jajpur",
    "nabarangpur": "nabarangapur",
    "sonepur": "subarnapur",
    # Puducherry & Punjab
    "pondicherry": "puducherry",
    "s.a.s nagar": "s.a.s. nagar",
    # Sikkim
    "gangtok": "east sikkim",
    "gyalshing": "west sikkim",
    "mangan": "north sikkim",
    "namchi": "south sikkim",
    # Tamil Nadu
    "kanniyakumari": "kanyakumari",
    "the nilgiris": "nilgiris",
    # Telangana
    "jagitial": "jagtial",
    "jangoan": "jangaon",
    "kumuram bheem asifabad": "komaram bheem",
    # Tripura
    "sepahijala": "sipahijala",
    "unakoti": "unokoti",
    # Uttar Pradesh
    "bara banki": "barabanki",
    "kheri": "lakhimpur kheri",
    "mahrajganj": "maharajganj",
    # Uttarakhand
    "rudra prayag": "rudraprayag",
    "udam singh nagar": "udham singh nagar",
    "uttar kashi": "uttarkashi",
}


def normalize_district_key(name: str) -> str:
    """Normalize district names for matching store records against GeoJSON polygons."""
    key = " ".join(str(name).strip().lower().split())
    if key in _DISTRICT_ALIASES:
        return _DISTRICT_ALIASES[key]
    return key.replace("-", " ")


def get_geojson_districts_for_state(
    states_geojson: dict[str, Any] | None,
    state_name: str,
) -> list[str]:
    """Return sorted unique district names from india_states.geojson for a state."""
    if not states_geojson or not state_name or state_name == "All":
        return []
    target_lower = state_name.strip().lower()
    districts = {
        str(feat.get("properties", {}).get("district") or feat.get("properties", {}).get("district_name") or "").strip()
        for feat in states_geojson.get("features", [])
        if str(feat.get("properties", {}).get("state_name", "")).strip().lower() == target_lower
    }
    return sorted(d for d in districts if d)


@st.cache_data(show_spinner=False)
def load_rwi_layer_data(
    max_points: int = 15000,
    bbox: tuple[float, float, float, float] | None = None,
) -> pd.DataFrame | None:
    """Lazily query Meta RWI Parquet via DuckDB with bbox filtering and downsampling."""
    if not INDIA_RWI_PARQUET.exists():
        return None

    con = duckdb.connect(":memory:")
    try:
        where_sql = ""
        params: list[Any] = [str(INDIA_RWI_PARQUET)]
        if bbox is not None:
            lat_min, lat_max, lon_min, lon_max = bbox
            where_sql = (
                "WHERE latitude BETWEEN ? AND ? AND longitude BETWEEN ? AND ?"
            )
            params.extend([lat_min, lat_max, lon_min, lon_max])

        count_q = f"SELECT COUNT(*) FROM read_parquet(?) {where_sql}"
        total = int(con.execute(count_q, params).fetchone()[0])
        if total == 0:
            return None

        if total > max_points:
            # Deterministic hash-modulo stride keeps memory flat on Streamlit Cloud
            step = max(2, math.ceil(total / max_points))
            query = f"""
                SELECT latitude, longitude, rwi, wealth_band
                FROM (
                    SELECT latitude, longitude, rwi, wealth_band,
                           ROW_NUMBER() OVER () AS rn
                    FROM read_parquet(?)
                    {where_sql}
                )
                WHERE rn % {step} = 0
                LIMIT {int(max_points)}
            """
        else:
            query = f"""
                SELECT latitude, longitude, rwi, wealth_band
                FROM read_parquet(?)
                {where_sql}
            """
        df = con.execute(query, params).df()
    finally:
        con.close()

    default_color = WEALTH_BAND_COLORS["Middle"]
    df["color"] = df["wealth_band"].map(lambda b: WEALTH_BAND_COLORS.get(str(b), default_color))
    df["tooltip_title"] = df["wealth_band"].map(lambda b: f"RWI: {b}")
    df["tooltip_subtitle"] = df["rwi"].map(lambda v: f"Relative Wealth Index: {v:.3f}")
    df["tooltip_meta"] = "Meta Data for Good (2021)"
    return df


@st.cache_resource(show_spinner=False)
def load_rwi_zones_geojson(state_name: str | None = None) -> dict[str, Any] | None:
    """Load district-level Meta RWI socio-economic polygons (zero out-of-bounds points)."""
    if not INDIA_RWI_ZONES_GEOJSON.exists():
        return None
    with INDIA_RWI_ZONES_GEOJSON.open("r", encoding="utf-8") as f:
        data = json.load(f)

    default_color = WEALTH_BAND_COLORS["Middle"]
    target_lower = state_name.strip().lower() if (state_name and state_name != "All") else None
    features_out: list[dict[str, Any]] = []
    for feat in data.get("features", []):
        props = dict(feat.get("properties", {}))
        st_name = str(props.get("state_name", "")).strip()
        if target_lower and st_name.lower() != target_lower:
            continue
        band = str(props.get("wealth_band", "Middle"))
        rwi_mean = props.get("rwi_mean")
        dist = str(props.get("district") or props.get("district_name") or st_name).strip()
        props["fill_color"] = WEALTH_BAND_COLORS.get(band, default_color)
        props["tooltip_title"] = f"{dist} ({st_name})"
        props["tooltip_subtitle"] = f"Socio-Economic Zone: {band}"
        props["tooltip_meta"] = (
            f"Mean RWI: {rwi_mean:.3f} · Meta Data for Good (2021)"
            if isinstance(rwi_mean, (int, float))
            else "Meta Data for Good (2021)"
        )
        features_out.append(
            {
                "type": feat.get("type", "Feature"),
                "geometry": feat.get("geometry"),
                "properties": props,
            }
        )
    if not features_out:
        return None
    return {"type": "FeatureCollection", "features": features_out}


@st.cache_resource(show_spinner=False)
def load_degurba_geojson() -> dict[str, Any] | None:
    """Load optional Copernicus GHSL / DEGURBA settlement polygons."""
    if not DEGURBA_GEOJSON.exists():
        return None
    with DEGURBA_GEOJSON.open("r", encoding="utf-8") as f:
        data = json.load(f)
    default_color = ZONE_CLASS_COLORS["Unknown"]
    for feat in data.get("features", []):
        props = feat.setdefault("properties", {})
        z = str(props.get("zone_class", "Unknown"))
        props["fill_color"] = ZONE_CLASS_COLORS.get(z, default_color)
        props["tooltip_title"] = f"Settlement Zone: {z}"
        props["tooltip_subtitle"] = "Copernicus GHSL / DEGURBA"
        props["tooltip_meta"] = ""
    return data


@st.cache_resource(show_spinner=False)
def load_slum_geojson(city_name: str) -> dict[str, Any] | None:
    """Lazy-load municipal slum polygons for a supported City Deep-Dive metro."""
    info = CITY_DEEP_DIVES.get(city_name)
    if not info:
        return None
    path = SLUMS_GEO_DIR / f"{info['slug']}.geojson"
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    for feat in data.get("features", []):
        props = feat.setdefault("properties", {})
        name = (
            props.get("slum_name")
            or props.get("NAME")
            or props.get("name")
            or "Informal Settlement Polygon"
        )
        props["tooltip_title"] = str(name)
        props["tooltip_subtitle"] = f"{city_name} — Municipal Slum GIS"
        props["tooltip_meta"] = "Partial published coverage only"
    return data


def get_layer_availability() -> dict[str, Any]:
    """Return boolean availability flags for optional/downloadable geo layers."""
    slums_available = {
        city: (SLUMS_GEO_DIR / f"{meta['slug']}.geojson").exists()
        for city, meta in CITY_DEEP_DIVES.items()
    }
    return {
        "states": INDIA_STATES_SIMPLIFIED_GEOJSON.exists() or INDIA_STATES_GEOJSON.exists(),
        "rwi": INDIA_RWI_ZONES_GEOJSON.exists() or INDIA_RWI_PARQUET.exists(),
        "degurba": DEGURBA_GEOJSON.exists(),
        "slums": slums_available,
        "slums_any": any(slums_available.values()),
    }
