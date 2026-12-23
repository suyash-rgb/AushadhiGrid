"""Deterministic synthetic store generator for demo mode.

Follows the exact 10-column core schema plus the 5 optional enriched columns
so all UI flows, filters, maps, tooltips, and DuckDB queries can be exercised
before the real Kaggle Parquet datasets are plugged in.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import (
    CITY_DEEP_DIVES,
    INDIA_BOUNDS,
    WEALTH_BANDS,
    derive_sector,
)

# (city, district, state, lat, lon, tier, weight, pincode_prefix, has_slum_gis)
_CITIES: list[tuple[str, str, str, float, float, str, float, str, bool]] = [
    ("Delhi", "New Delhi", "Delhi", 28.6139, 77.2090, "Tier 1 (X)", 1.00, "110", True),
    ("Mumbai", "Mumbai", "Maharashtra", 19.0760, 72.8777, "Tier 1 (X)", 1.05, "400", True),
    ("Bengaluru", "Bengaluru Urban", "Karnataka", 12.9716, 77.5946, "Tier 1 (X)", 1.00, "560", True),
    ("Hyderabad", "Hyderabad", "Telangana", 17.3850, 78.4867, "Tier 1 (X)", 0.90, "500", True),
    ("Chennai", "Chennai", "Tamil Nadu", 13.0827, 80.2707, "Tier 1 (X)", 0.85, "600", False),
    ("Kolkata", "Kolkata", "West Bengal", 22.5726, 88.3639, "Tier 1 (X)", 0.80, "700", False),
    ("Pune", "Pune", "Maharashtra", 18.5204, 73.8567, "Tier 1 (X)", 0.75, "411", False),
    ("Ahmedabad", "Ahmedabad", "Gujarat", 23.0225, 72.5714, "Tier 1 (X)", 0.72, "380", False),
    ("Jaipur", "Jaipur", "Rajasthan", 26.9124, 75.7873, "Tier 2 (Y)", 0.62, "302", False),
    ("Lucknow", "Lucknow", "Uttar Pradesh", 26.8467, 80.9462, "Tier 2 (Y)", 0.65, "226", False),
    ("Indore", "Indore", "Madhya Pradesh", 22.7196, 75.8577, "Tier 2 (Y)", 0.60, "452", False),
    ("Bhopal", "Bhopal", "Madhya Pradesh", 23.2599, 77.4126, "Tier 2 (Y)", 0.45, "462", False),
    ("Patna", "Patna", "Bihar", 25.5941, 85.1376, "Tier 2 (Y)", 0.55, "800", False),
    ("Kochi", "Ernakulam", "Kerala", 9.9312, 76.2673, "Tier 2 (Y)", 0.48, "682", False),
    ("Chandigarh", "Chandigarh", "Chandigarh", 30.7333, 76.7794, "Tier 2 (Y)", 0.40, "160", False),
    ("Guwahati", "Kamrup Metropolitan", "Assam", 26.1445, 91.7362, "Tier 2 (Y)", 0.42, "781", False),
    ("Bhubaneswar", "Khordha", "Odisha", 20.2961, 85.8245, "Tier 2 (Y)", 0.44, "751", False),
    ("Nagpur", "Nagpur", "Maharashtra", 21.1458, 79.0882, "Tier 2 (Y)", 0.50, "440", False),
    ("Surat", "Surat", "Gujarat", 21.1702, 72.8311, "Tier 2 (Y)", 0.55, "395", False),
    ("Visakhapatnam", "Visakhapatnam", "Andhra Pradesh", 17.6868, 83.2185, "Tier 2 (Y)", 0.46, "530", False),
    ("Varanasi", "Varanasi", "Uttar Pradesh", 25.3176, 82.9739, "Tier 2 (Y)", 0.42, "221", False),
    ("Ranchi", "Ranchi", "Jharkhand", 23.3441, 85.3096, "Tier 2 (Y)", 0.38, "834", False),
    ("Srinagar", "Srinagar", "Jammu and Kashmir", 34.0837, 74.7973, "Tier 2 (Y)", 0.32, "190", False),
    ("Dehradun", "Dehradun", "Uttarakhand", 30.3165, 78.0322, "Tier 2 (Y)", 0.35, "248", False),
]

_RURAL_CLUSTERS: list[tuple[str, str, str, float, float, str]] = [
    ("Barabanki Block", "Barabanki", "Uttar Pradesh", 26.9260, 81.1830, "225"),
    ("Gaya Rural", "Gaya", "Bihar", 24.7955, 85.0002, "823"),
    ("Betul", "Betul", "Madhya Pradesh", 21.9012, 77.9012, "460"),
    ("Bastar", "Bastar", "Chhattisgarh", 19.1071, 81.9535, "494"),
    ("Kalahandi", "Kalahandi", "Odisha", 19.9137, 83.1649, "766"),
    ("Barmer", "Barmer", "Rajasthan", 25.7521, 71.3967, "344"),
    ("Nagaon", "Nagaon", "Assam", 26.3480, 92.6840, "782"),
    ("Gadchiroli", "Gadchiroli", "Maharashtra", 20.1849, 80.0046, "442"),
    ("Dumka", "Dumka", "Jharkhand", 24.2678, 87.2496, "814"),
    ("Anantapur Rural", "Anantapur", "Andhra Pradesh", 14.6819, 77.6006, "515"),
    ("Shimoga Rural", "Shivamogga", "Karnataka", 13.9299, 75.5681, "577"),
    ("Kangra", "Kangra", "Himachal Pradesh", 32.0998, 76.2691, "176"),
    ("Mandi", "Mandi", "Himachal Pradesh", 31.7084, 76.9319, "175"),
    ("Satara Rural", "Satara", "Maharashtra", 17.6805, 74.0183, "415"),
    ("Nalgonda", "Nalgonda", "Telangana", 17.0575, 79.2684, "508"),
    ("Alwar", "Alwar", "Rajasthan", 27.5530, 76.6346, "301"),
]

_LOCALITIES = [
    "Civil Lines",
    "Rajendra Nagar",
    "Gandhi Chowk",
    "Station Road",
    "Subhash Nagar",
    "Indira Colony",
    "Model Town",
    "Sindhi Colony",
    "Shastri Nagar",
    "Nehru Marg",
    "Bazaar Street",
    "Bus Stand Road",
    "Hospital Crossing",
    "Sector 14",
    "Main Market",
    "Kavi Nagar",
    "Ashok Vihar",
    "Tilak Road",
]

_CHAIN_PREFIX = {
    "Jan Aushadhi": "pmbjk",
    "Apollo Pharmacy": "apollo",
    "MedPlus": "medplus",
    "DavaIndia": "dava",
    "Tata 1mg": "t1mg",
    "Netmeds": "netmeds",
    "Genericart": "genart",
    "PharmEasy": "peasy",
}

_CHAINS_URBAN = list(_CHAIN_PREFIX.keys())
_URBAN_PROBS = np.array([0.20, 0.23, 0.16, 0.12, 0.08, 0.08, 0.07, 0.06])
_RURAL_PROBS = np.array([0.62, 0.08, 0.06, 0.08, 0.03, 0.03, 0.07, 0.03])


def _rwi_to_band(score: float) -> str:
    if score < -0.55:
        return WEALTH_BANDS[0]
    if score < -0.10:
        return WEALTH_BANDS[1]
    if score < 0.35:
        return WEALTH_BANDS[2]
    if score < 0.80:
        return WEALTH_BANDS[3]
    return WEALTH_BANDS[4]


def generate_demo_stores(n_rows: int = 2500, seed: int = 42) -> pd.DataFrame:
    """Generate deterministic synthetic pharmacy records following the exact schema."""
    rng = np.random.default_rng(seed)

    n_urban = int(n_rows * 0.78)
    n_rural = n_rows - n_urban

    city_weights = np.array([c[6] for c in _CITIES], dtype=float)
    city_weights /= city_weights.sum()

    rows: list[dict] = []
    chain_counters = {k: 0 for k in _CHAIN_PREFIX}

    # --- Urban & Suburban clusters ---
    city_indices = rng.choice(len(_CITIES), size=n_urban, p=city_weights)
    for idx in city_indices:
        city, district, state, base_lat, base_lon, tier, _, pin_prefix, has_slum = _CITIES[idx]

        # 70% urban centre, 30% suburb / town
        is_centre = rng.random() < 0.70
        spread = 0.075 if is_centre else 0.165
        zone_class = "Urban Centre" if is_centre else "Suburb / Town"

        lat = float(np.clip(base_lat + rng.normal(0, spread), INDIA_BOUNDS["lat_min"], INDIA_BOUNDS["lat_max"]))
        lon = float(np.clip(base_lon + rng.normal(0, spread), INDIA_BOUNDS["lon_min"], INDIA_BOUNDS["lon_max"]))

        rwi_base = 0.82 if (tier.startswith("Tier 1") and is_centre) else (0.35 if is_centre else -0.05)
        rwi_score = float(np.round(np.clip(rng.normal(rwi_base, 0.42), -1.8, 2.0), 3))
        wealth_band = _rwi_to_band(rwi_score)

        # Shift slightly toward Jan Aushadhi in lower-RWI pockets
        probs = _URBAN_PROBS.copy()
        if rwi_score < 0.0:
            probs[0] += 0.18
            probs[1:] *= (1.0 - probs[0]) / probs[1:].sum()
        probs /= probs.sum()

        chain = str(rng.choice(_CHAINS_URBAN, p=probs))
        chain_counters[chain] += 1
        store_id = f"{_CHAIN_PREFIX[chain]}_{chain_counters[chain]:05d}"

        locality = str(rng.choice(_LOCALITIES))
        label_chain = "Jan Aushadhi Kendra" if chain == "Jan Aushadhi" else chain
        store_name = f"{label_chain} - {locality}"
        pincode = f"{pin_prefix}{int(rng.integers(1, 99)):02d}{int(rng.integers(0, 9))}"

        within_slum: bool | None = None
        if has_slum and city in CITY_DEEP_DIVES:
            slum_prob = 0.38 if rwi_score < 0.15 else 0.14
            within_slum = bool(rng.random() < slum_prob)

        rows.append(
            {
                "store_id": store_id,
                "chain": chain,
                "sector": derive_sector(chain),
                "store_name": store_name,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "pincode": pincode,
                "city": city,
                "district": district,
                "state": state,
                "zone_class": zone_class,
                "city_tier": tier,
                "rwi_score": rwi_score,
                "wealth_band": wealth_band,
                "within_500m_slum": within_slum,
            }
        )

    # --- Rural / Semi-Urban dispersed pockets ---
    rural_indices = rng.choice(len(_RURAL_CLUSTERS), size=n_rural)
    for idx in rural_indices:
        city, district, state, base_lat, base_lon, pin_prefix = _RURAL_CLUSTERS[idx]
        lat = float(np.clip(base_lat + rng.normal(0, 0.24), INDIA_BOUNDS["lat_min"], INDIA_BOUNDS["lat_max"]))
        lon = float(np.clip(base_lon + rng.normal(0, 0.24), INDIA_BOUNDS["lon_min"], INDIA_BOUNDS["lon_max"]))

        zone_class = "Rural" if rng.random() < 0.78 else "Suburb / Town"
        rwi_score = float(np.round(np.clip(rng.normal(-0.55, 0.45), -2.0, 1.2), 3))
        wealth_band = _rwi_to_band(rwi_score)

        chain = str(rng.choice(_CHAINS_URBAN, p=_RURAL_PROBS))
        chain_counters[chain] += 1
        store_id = f"{_CHAIN_PREFIX[chain]}_{chain_counters[chain]:05d}"

        locality = str(rng.choice(_LOCALITIES))
        label_chain = "Jan Aushadhi Kendra" if chain == "Jan Aushadhi" else chain
        store_name = f"{label_chain} - {locality}"
        pincode = f"{pin_prefix}{int(rng.integers(10, 99)):02d}{int(rng.integers(0, 9))}"

        rows.append(
            {
                "store_id": store_id,
                "chain": chain,
                "sector": derive_sector(chain),
                "store_name": store_name,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "pincode": pincode,
                "city": city,
                "district": district,
                "state": state,
                "zone_class": zone_class,
                "city_tier": "Tier 3 (Z)",
                "rwi_score": rwi_score,
                "wealth_band": wealth_band,
                "within_500m_slum": None,
            }
        )

    df = pd.DataFrame(rows)
    df["pincode"] = df["pincode"].astype(str)
    df["lat"] = df["lat"].astype("float64")
    df["lon"] = df["lon"].astype("float64")
    df["rwi_score"] = df["rwi_score"].astype("float64")
    df["within_500m_slum"] = pd.array(df["within_500m_slum"], dtype="boolean")
    return df
