"""Central configuration, schemas, color palettes, and geographic constants."""

from __future__ import annotations

import re
from pathlib import Path

# ---------------------------------------------------------------------------
# Project Metadata & Paths
# ---------------------------------------------------------------------------
APP_TITLE = "AushadhiGrid"
APP_SUBTITLE = "Mapping India's Public vs. Private Pharmacy Access"
DARK_CANVAS_BG = "#0B1120"
LIGHT_CANVAS_BG = "#F8FAFC"

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
LOGO_PATH = ASSETS_DIR / "logo.png"
LOGO_VIDEO_PATH = ASSETS_DIR / "video-erasio.mp4"
DATA_DIR = BASE_DIR / "data"
GEO_DIR = DATA_DIR / "geo"
STATES_GEO_DIR = GEO_DIR / "states"
SLUMS_GEO_DIR = GEO_DIR / "slums"
PUBLIC_DIR = DATA_DIR / "public"
PRIVATE_DIR = DATA_DIR / "private"
RAW_DIR = DATA_DIR / "raw"

INDIA_STATES_GEOJSON = GEO_DIR / "india_states.geojson"
INDIA_STATES_SIMPLIFIED_GEOJSON = GEO_DIR / "india_states_simplified.geojson"
INDIA_RWI_PARQUET = GEO_DIR / "india_rwi.parquet"
INDIA_RWI_ZONES_GEOJSON = GEO_DIR / "india_rwi_zones.geojson"
DEGURBA_GEOJSON = GEO_DIR / "india_degurba_zones.geojson"

ENRICHED_PARQUET = PRIVATE_DIR / "unified_pharmacies_enriched.parquet"
CORE_PARQUET = PRIVATE_DIR / "unified_pharmacies.parquet"
NIN_PARQUET = PRIVATE_DIR / "nin_facilities.parquet"
NIN_KAGGLE_HANDLE = "suyashbaoney/nin-health-faclities-with-geo-code"
JAN_AUSHADHI_KAGGLE_HANDLE = "suyashbaoney/pradhan-mantri-bhartiya-janaushadhi-kendras"
PRIVATE_CHAINS_KAGGLE_HANDLE = "suyashbaoney/top-10-generic-pharmacy-chains-india"

# ---------------------------------------------------------------------------
# External Open-Data Sources
# ---------------------------------------------------------------------------
INDIA_STATES_URL = (
    "https://raw.githubusercontent.com/udit-001/india-maps-data/main/geojson/india.geojson"
)
STATE_DISTRICTS_URL_TEMPLATE = (
    "https://cdn.jsdelivr.net/gh/udit-001/india-maps-data@main/geojson/states/{state_slug}.geojson"
)
META_RWI_URL = (
    "https://data.humdata.org/dataset/76f2a2ea-ba50-40f5-b79c-db95d668b843/"
    "resource/977923ab-c65a-4203-b216-e4b7483d56a5/download/"
    "ind_pak_relative_wealth_index.csv"
)

# ---------------------------------------------------------------------------
# Geographic Bounds (India) & Default Camera
# ---------------------------------------------------------------------------
INDIA_BOUNDS = {
    "lat_min": 6.0,
    "lat_max": 38.0,
    "lon_min": 68.0,
    "lon_max": 98.0,
}

DEFAULT_VIEW = {
    "latitude": 22.5,
    "longitude": 79.0,
    "zoom": 4.1,
}

# ---------------------------------------------------------------------------
# Data Schemas & Privacy Guardrails
# ---------------------------------------------------------------------------
CORE_COLUMNS = [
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

ENRICHED_COLUMNS = [
    "zone_class",
    "city_tier",
    "rwi_score",
    "wealth_band",
    "within_500m_slum",
]

NIN_COLUMNS = [
    "facility_name",
    "facility_type",
    "lat",
    "lon",
    "pincode",
    "district",
    "state",
]

FORBIDDEN_COLUMNS = {
    "pharmacy_type",
    "phone",
    "mobile",
    "contact",
    "email",
    "owner",
    "owner_name",
    "pharmacist",
    "address",
    "street_address",
    "full_address",
    "url",
    "source_url",
    "review",
    "reviews",
    "html",
}

# ---------------------------------------------------------------------------
# Chain Palette (RGBA) & Sector Derivation
# ---------------------------------------------------------------------------
PUBLIC_CHAIN_NAME = "Jan Aushadhi"

CHAIN_COLORS: dict[str, list[int]] = {
    "Jan Aushadhi": [16, 185, 129, 205],          # Emerald
    "Apollo Pharmacy": [249, 115, 22, 195],       # Orange
    "MedPlus": [59, 130, 246, 195],               # Blue
    "DavaIndia": [168, 85, 247, 195],             # Purple
    "Wellness Forever": [20, 184, 166, 195],      # Teal
    "Tata 1mg": [239, 68, 68, 195],               # Red
    "Zeelab Pharmacy": [245, 158, 11, 195],       # Amber
    "Netmeds": [234, 179, 8, 195],                # Yellow
    "Netmeds Pharmacy": [234, 179, 8, 195],       # Yellow
    "PharmEasy": [236, 72, 153, 195],             # Pink
    "Genericart": [132, 204, 22, 195],            # Lime
    "Genericart Medicine": [132, 204, 22, 195],   # Lime
    "Medkart Pharmacy": [6, 182, 212, 195],       # Cyan
}
DEFAULT_CHAIN_COLOR: list[int] = [148, 163, 184, 175]  # Slate

# ---------------------------------------------------------------------------
# Govt Health Facilities (NIN) Palette (RGBA)
# ---------------------------------------------------------------------------
NIN_DEFAULT_COLOR: list[int] = [56, 189, 248, 180]
NIN_FACILITY_COLORS: dict[str, list[int]] = {
    "District Hospital": [6, 182, 212, 220],               # Cyan
    "Sub-District Hospital": [6, 182, 212, 210],           # Cyan
    "Medical Colleges Hospital": [6, 182, 212, 220],       # Cyan
    "Civil Hospital/General Hospital": [6, 182, 212, 210], # Cyan
    "Community Health Center": [56, 189, 248, 200],        # Sky
    "Primary Health Centre": [99, 102, 241, 190],          # Indigo
    "Urban Health Centre": [99, 102, 241, 190],            # Indigo
    "SubCentre": [139, 92, 246, 165],                      # Soft Violet
}


def derive_sector(chain: str) -> str:
    """Derive sector strictly from chain name."""
    return "Public" if str(chain).strip() == PUBLIC_CHAIN_NAME else "Private"


def rgba_to_hex(rgba: list[int]) -> str:
    """Convert an RGBA list to a hex color string."""
    r, g, b = rgba[0], rgba[1], rgba[2]
    return f"#{r:02x}{g:02x}{b:02x}"


# ---------------------------------------------------------------------------
# Socio-Economic & Settlement Layer Styling (Atlas-grade, zero emerald clash)
# ---------------------------------------------------------------------------
WEALTH_BANDS = ["Lowest", "Low", "Middle", "Upper-Mid", "High"]
WEALTH_BAND_COLORS: dict[str, list[int]] = {
    "Lowest": [159, 18, 57, 135],     # Muted Rose-Crimson
    "Low": [202, 138, 4, 110],        # Muted Ochre-Gold
    "Middle": [148, 163, 184, 85],    # Neutral Cool Slate
    "Upper-Mid": [56, 189, 248, 105], # Soft Cerulean
    "High": [37, 99, 235, 130],       # Cobalt Blue
}
WEALTH_BAND_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "Lowest": ("Bottom 20% RWI", "Most economically deprived districts"),
    "Low": ("20th–40th percentile", "Lower-income / predominantly rural districts"),
    "Middle": ("40th–60th percentile", "Mid-range relative wealth districts"),
    "Upper-Mid": ("60th–80th percentile", "Developing / semi-urban growth hubs"),
    "High": ("Top 20% RWI", "Affluent / metro-core districts"),
}

ZONE_CLASSES = ["Urban Centre", "Suburb / Town", "Rural", "Unknown"]
ZONE_CLASS_COLORS: dict[str, list[int]] = {
    "Urban Centre": [56, 189, 248, 105],   # Sky
    "Suburb / Town": [250, 204, 21, 95],   # Warm yellow
    "Rural": [52, 211, 153, 95],           # Soft emerald
    "Unknown": [71, 85, 105, 70],          # Muted slate
}

# ---------------------------------------------------------------------------
# City Deep-Dives (Slum GIS Coverage Supported Cities)
# ---------------------------------------------------------------------------
CITY_DEEP_DIVES: dict[str, dict] = {
    "Mumbai": {
        "slug": "mumbai",
        "lat": 19.0760,
        "lon": 72.8777,
        "zoom": 10.6,
        "bbox": (18.88, 19.32, 72.75, 73.05),
    },
    "Delhi": {
        "slug": "delhi",
        "lat": 28.6139,
        "lon": 77.2090,
        "zoom": 10.4,
        "bbox": (28.40, 28.88, 76.84, 77.35),
    },
    "Bengaluru": {
        "slug": "bengaluru",
        "lat": 12.9716,
        "lon": 77.5946,
        "zoom": 10.6,
        "bbox": (12.80, 13.16, 77.45, 77.78),
    },
    "Hyderabad": {
        "slug": "hyderabad",
        "lat": 17.3850,
        "lon": 78.4867,
        "zoom": 10.6,
        "bbox": (17.22, 17.56, 78.28, 78.66),
    },
}

SLUM_DISCLAIMER = (
    "Slum boundary coverage is limited to cities with published municipal GIS data; "
    "absence of polygons does not imply absence of informal settlements."
)

# ---------------------------------------------------------------------------
# State Slug Normalization (handles udit-001/india-maps-data filenames)
# ---------------------------------------------------------------------------
STATE_SLUG_OVERRIDES: dict[str, str] = {
    "andaman and nicobar islands": "andaman-and-nicobar-islands",
    "andaman & nicobar island": "andaman-and-nicobar-islands",
    "andaman & nicobar": "andaman-and-nicobar-islands",
    "dadra and nagar haveli and daman and diu": "dnh-and-dd",
    "dadra and nagar haveli": "dnh-and-dd",
    "daman and diu": "dnh-and-dd",
    "dnh and dd": "dnh-and-dd",
    "jammu and kashmir": "jammu-and-kashmir",
    "jammu & kashmir": "jammu-and-kashmir",
    "nct of delhi": "delhi",
    "delhi": "delhi",
    "orissa": "odisha",
    "uttaranchal": "uttarakhand",
    "pondicherry": "puducherry",
}


def state_to_slug(state_name: str) -> str:
    """Convert an Indian state/UT display name into the jsDelivr GeoJSON filename slug."""
    cleaned = re.sub(r"\s+", " ", state_name.strip().lower())
    if cleaned in STATE_SLUG_OVERRIDES:
        return STATE_SLUG_OVERRIDES[cleaned]
    slug = cleaned.replace("&", "and")
    slug = re.sub(r"[^a-z0-9\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug).strip("-")
    return slug
