<p align="center">
  <img src="assets/logo.png" alt="AushadhiGrid Logo" width="120" />
</p>

<h1 align="center">AushadhiGrid</h1>

<p align="center">
  <strong>Mapping India's Public vs. Private Pharmacy Access</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Streamlit-1.45%2B-FF4B4B?logo=streamlit&logoColor=white" alt="Streamlit" />
  <img src="https://img.shields.io/badge/DuckDB-In--Memory_SQL-FFF000?logo=duckdb&logoColor=black" alt="DuckDB" />
  <img src="https://img.shields.io/badge/PyDeck-WebGL_Maps-10B981" alt="PyDeck" />
  <img src="https://img.shields.io/badge/Plotly-Interactive_Charts-3F4F75?logo=plotly&logoColor=white" alt="Plotly" />
  <img src="https://img.shields.io/badge/Data-Zero_PII-059669" alt="Zero PII" />
</p>

<p align="center">
  <a href="https://github.com/suyash-rgb/AushadhiGrid">GitHub Repository</a> •
  <a href="#9-how-to-run--view-locally">Run Locally</a> •
  <a href="#11-resources--attributions">Kaggle Datasets &amp; Resources</a>
</p>

---

## 2. Project Overview & Demo Preview

**AushadhiGrid** is a lightweight, zero-PII geospatial analytics application built with **Streamlit, DuckDB, PyDeck, and Plotly** that maps India's **Public Generic Pharmacy Network (Pradhan Mantri Bhartiya Janaushadhi Kendras)** alongside **Government Health Facilities (NIN)** and **Meta Relative Wealth Index (RWI)** socio-economic polygons. Designed for free-tier cloud deployment, it queries compressed Parquet files lazily in-memory via DuckDB and renders verified Indian boundaries offline by default.

> **Preview:** Launch locally via `uv run streamlit run app.py` to explore the 5-tab interactive dashboard in **Dark** or **Light** mode with an atlas-style color key below each map. *(Add your live Streamlit Community Cloud URL and dashboard screenshot/GIF here once deployed.)*

---

## 3. Problem Statement & Business Context

Affordable medicine access in India sits at the intersection of public generic expansion (**PMBJP — Jan Aushadhi Kendras**, targeting 25,000 outlets nationwide) and private retail pharmacy chains. Yet decision-makers lack a unified spatial view answering:

- *Where are Jan Aushadhi Kendras concentrated, and which districts remain underserved?*
- *How does public pharmacy coverage align with economically deprived (low-RWI) districts and public health facilities (PHCs, CHCs, District Hospitals)?*
- *Which states and districts exhibit the sharpest gaps when normalized against administrative boundaries?*

**Stakeholders:** Public health researchers, PMBJP expansion planners, state health departments, and healthcare access analysts.

---

## 4. Key Findings & Impact (Executive Summary)

Based on the live datasets currently integrated into AushadhiGrid:

- **National Kendra Footprint:** **21,950** validated Jan Aushadhi Kendras span **36 states/UTs**, **765 districts**, and **8,949 unique pincodes** across India (`21,973` raw records before coordinate validation).
- **High Geographic Concentration:** The top 5 states account for **53.1%** (**11,653 stores**) of all Kendras nationwide — led by **Uttar Pradesh (4,576 | 20.8%)**, **Kerala (1,969 | 9.0%)**, **Karnataka (1,861 | 8.5%)**, **Tamil Nadu (1,734 | 7.9%)**, and **Bihar (1,513 | 6.9%)**.
- **Public Health Facility Reference Layer:** **165,552** geocoded Government Health Facilities (out of `192,905` raw NIN records) across **34 states/UTs** — including **132,298 SubCentres**, **21,652 Primary Health Centres (PHCs)**, and **4,475 Community Health Centres (CHCs)** — can be toggled directly onto the map for proximity context.
- **Strict India Socio-Economic Coverage:** Clipping Meta's 2021 Relative Wealth Index against India's 760 district polygons removed **71,682** non-India points, leaving **510,389** verified Indian RWI cells aggregated into **760 district socio-economic polygons** across 5 wealth quintiles.
- **Boundary Reconciliation:** Auditing all 36 states uncovered and resolved official district renames (e.g., *Narmadapuram ↔ Hoshangabad*, *Chhatrapati Sambhajinagar ↔ Aurangabad*, *Dharashiv ↔ Osmanabad*) and newer 2023+ districts (*Maihar, Mauganj, Pandhurna, Mumbai Suburban*) to eliminate false zero-store gaps.

---

## 5. Data Overview & Dictionary

### Dataset Summary

| Dataset | Source | Validated Rows | Scope / Vintage | Format in App |
|---|---|---|---|---|
| **Jan Aushadhi Kendras** | Kaggle (Public) | `21,950` | Pan-India (36 states/UTs, 765 districts) | Zstd Parquet (10-col core schema) |
| **Govt Health Facilities (NIN)** | Kaggle (Public) | `165,552` | Pan-India (34 states/UTs, 20 types) | Zstd Parquet (7-col safe schema) |
| **Relative Wealth Index (RWI)** | Meta Data for Good / HDX | `510,389` pts → `760` polygons | India polygon-clipped (2021) | `india_rwi.parquet` + `india_rwi_zones.geojson` |
| **India State & District Borders** | `udit-001/india-maps-data` | `760` polygons (`36` states) | Pan-India administrative boundaries | `data/geo/india_states.geojson` (1.08 MB) |
| **Private Pharmacy Chains** | Private Kaggle / Local ETL | *Plug-in ready* | Multi-chain retail outlets | `data/private/unified_pharmacies*.parquet` |

### Core Unified Store Schema (`unified_pharmacies.parquet`) — 10 Columns

| Column | Type | Example | Description |
|---|---|---|---|
| `store_id` | `string` | `pmbjk_00412` | Synthetic identifier (vendor/internal IDs never exposed) |
| `chain` | `string` | `Jan Aushadhi` | Retail/public chain (`Jan Aushadhi`, `Apollo Pharmacy`, `MedPlus`, `DavaIndia`, `Tata 1mg`, `Netmeds`, `Genericart`, `PharmEasy`) |
| `sector` | `string` | `Public` / `Private` | Derived from `chain` (`Jan Aushadhi` → `Public`; all private chains → `Private`) |
| `store_name` | `string` | `Pradhan Mantri Bhartiya Janaushadhi Kendra` | Display label for map tooltips & inspection card |
| `lat` | `float64` | `22.7196` | Latitude validated to India bounds (`6.0` to `38.0`) |
| `lon` | `float64` | `75.8577` | Longitude validated to India bounds (`68.0` to `98.0`) |
| `pincode` | `string` | `452001` | 6-digit postal code stored strictly as string |
| `city` | `string` | `Indore` | City / urban cluster name |
| `district` | `string` | `Indore` | Primary join key for district breakdowns & choropleths |
| `state` | `string` | `Madhya Pradesh` | Normalized 36-state/UT name for filtering & aggregation |

> **Optional Enriched Columns (`unified_pharmacies_enriched.parquet`):** `zone_class` (DEGURBA), `city_tier` (`Tier 1/2/3`), `rwi_score` (`float64`), `wealth_band` (`Lowest` → `High`), and `within_500m_slum` (nullable `boolean`, populated only for cities with published municipal slum GIS).

> **Zero-PII & Methodology Guardrail:** Both `src/data_loader.py` and `scripts/enrich_spatial.py` enforce `FORBIDDEN_COLUMNS` — stripping or rejecting phone numbers, emails, owner/pharmacist names, full street addresses, reviews, URLs, and any `pharmacy_type` column (all private chains in scope retail generic and/or in-house generic medicines, so they are grouped under `sector = "Private"` and differentiated solely by `chain`).

---

## 6. Data Analytics Pipeline / Workflow

```mermaid
flowchart LR
    A["Kaggle & Open Data<br/>(CSV / GeoJSON)"] --> B["Zero-PII & Bounds Filter<br/>(6-38°N, 68-98°E)"]
    B --> C["Spatial Clipping & Aliases<br/>(NumPy Ray-Casting + 36 States)"]
    C --> D["Zstd Parquet Cache<br/>(Temp / data/geo / data/private)"]
    D --> E["DuckDB In-Memory SQL<br/>(Cached KPIs & Aggregations)"]
    E --> F["PyDeck & Plotly UI<br/>(5 Tabs + Atlas Legend)"]
```

### Key Cleaning & Engineering Decisions
1. **3-Tier Data Resolution (`src/data_loader.py`):** Checks `data/private/unified_pharmacies_enriched.parquet` → `unified_pharmacies.parquet` → private `KAGGLE_DATASET_HANDLE` → public Jan Aushadhi Kaggle dataset (`KAGGLE_PUBLIC`).
2. **PII Stripping on Ingestion:** Raw `address`, `street`, and `landline_number` fields in upstream Kaggle CSVs are dropped inside DuckDB `COPY (...) TO ... (FORMAT PARQUET, COMPRESSION ZSTD)` before caching.
3. **Pure-NumPy Polygon Clipping (`scripts/fetch_geo_layers.py`):** Meta's HDX file covers both India and Pakistan; a vectorized ray-casting point-in-polygon filter clips points strictly to India's 760 GeoJSON polygons without requiring heavy GDAL/GeoPandas at runtime.
4. **State & District Reconciliation (`src/geo_layers.py`):** Normalizes state casing (`Andaman And Nicobar Islands` → `Andaman and Nicobar Islands`) and maps 50+ official district renames/spellings via `_DISTRICT_ALIASES` so choropleths and coverage ratios (`Districts Covered (Mapped)`) remain accurate.

---

## 7. Key Features & Dashboard Walkthrough

- **🗺️ Tab 1 — Multi-Layer Explorer:**
  - `3:1` split with an interactive PyDeck map (`on_select="rerun"`) and stacked right-hand KPI cards (`Govt Health Facilities` when toggled, `Total Stores`, `Public : Private Ratio`, `Private Share %`, `Covered Districts` / `Low-Wealth Share %`).
  - Top 5 States/Districts Plotly bar chart (`Highest Store Count` vs. `Lowest Public Share %`) and a dynamic `Selected Feature` inspection card.
  - **Atlas-Style Map Key & Color Reference Table** below the map explaining RWI polygon quintiles (`Rose → Ochre → Slate → Cerulean → Cobalt`), pharmacy chains, and NIN facility types.
- **📍 Tab 2 — State Deep-Dive:**
  - Dedicated state/UT selector (`@st.fragment`) with **Pin Map (PyDeck)** and **District Choropleth (Plotly)** modes, state KPIs, Top 5 Districts chart, and a full **District-Wise Breakdown** table (including `0`-store and `(new)` districts) with CSV export.
- **⬢ Tab 3 — 3D Access Density:**
  - Extruded PyDeck `HexagonLayer` (`45°` pitch) with live `Hexbin Radius (1–25 km)` and `Elevation Scale` sliders inside an isolated `@st.fragment`.
- **🇮🇳 Tab 4 — Regional Choropleth:**
  - Pan-India Plotly state choropleth (`Total Stores`, `Jan Aushadhi Count`, `Private Chains Count`, `Public Share %`) shading all 760 polygons cleanly.
- **🧪 Tab 5 — Analytical Modules (Phase 2 Roadmap):**
  - Scaffolds for *Pharmacy Desert & Pincode Classifier*, *Road to 25,000 Recommender*, *Hospital Proximity & Leakage (`cKDTree` vs. NIN)*, and *What-If Radius Explorer*.
- **Sidebar Controls:** `Dark` / `Light` theme toggle, **Offline Unified India Borders** (`map_provider=None` inline blank MapLibre style) vs. **Carto Basemap Tiles**, `City Deep-Dive` (`Mumbai`, `Delhi`, `Bengaluru`, `Hyderabad`), `Show Govt Health Facilities (NIN)` opt-in toggle (OFF by default), and cascading `State → District → Sector → Chain` filters.

---

## 8. Tech Stack & Project Structure

- **Runtime:** Python 3.11+, Streamlit, PyDeck (Deck.gl), Plotly, DuckDB, Pandas, PyArrow, NumPy, KaggleHub, Requests
- **Offline ETL (`requirements-etl.txt`):** GeoPandas, Shapely, SciPy (`cKDTree`), Pandas, PyArrow

```text
AushadhiGrid/
├── app.py                          # Slim ~140-line Streamlit entrypoint
├── pyproject.toml & uv.lock        # uv environment lockfile
├── requirements.txt                # Lightweight Streamlit Cloud runtime deps
├── requirements-etl.txt            # Offline geospatial ETL deps
├── assets/
│   └── logo.png                    # AushadhiGrid brand mark
├── .streamlit/
│   ├── config.toml                 # Dark-first base theme & headless config
│   └── secrets.toml.example        # Template for KAGGLE_API_TOKEN & dataset handle
├── src/
│   ├── config.py                   # Schemas, FORBIDDEN_COLUMNS, palettes, bounds
│   ├── data_loader.py              # 3-tier Parquet/Kaggle loader + DuckDB validation
│   ├── geo_layers.py               # GeoJSON loaders, RWI zones, district aliases
│   ├── analytics.py                # Cached parameterized DuckDB SQL queries
│   ├── map_builder.py              # PyDeck multi-layer & 3D HexagonLayer builders
│   ├── charts.py                   # Plotly bar charts & state/district choropleths
│   └── ui/
│       ├── theme.py                # Dark & Light CSS theme injection
│       ├── sidebar.py              # Sidebar controls, NIN toggle, cascading filters
│       ├── components.py           # Header, selection card, Atlas color reference table
│       └── tabs.py                 # 5 dashboard tab views & @st.fragment isolation
├── scripts/
│   ├── fetch_geo_layers.py         # Downloads India GeoJSON & clips Meta RWI
│   └── enrich_spatial.py           # Offline GeoPandas + cKDTree enrichment pipeline
└── data/
    ├── geo/                        # india_states.geojson, india_rwi.parquet, india_rwi_zones.geojson
    │   └── slums/                  # Optional city slum GeoJSONs (mumbai.geojson, etc.)
    ├── public/                     # Future public aggregated summary Parquets
    ├── private/                    # GITIGNORED: unified_pharmacies*.parquet
    └── raw/                        # GITIGNORED: raw upstream CSVs
```

---

## 9. How to Run / View Locally

### Option A: Using `uv` (Recommended)
```powershell
git clone https://github.com/suyash-rgb/AushadhiGrid.git
cd AushadhiGrid
uv sync
python scripts/fetch_geo_layers.py
uv run streamlit run app.py
```

### Option B: Using `pip`
```powershell
git clone https://github.com/suyash-rgb/AushadhiGrid.git
cd AushadhiGrid
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/fetch_geo_layers.py
streamlit run app.py
```

### Optional: Connecting Private Store Parquet / Kaggle Secrets
Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` (never commit it):
```toml
KAGGLE_API_TOKEN = "KGAT_your_token_here"
KAGGLE_DATASET_HANDLE = "suyashbaoney/your-private-dataset"
```
Or run offline spatial enrichment on local private data:
```powershell
pip install -r requirements-etl.txt
python scripts/enrich_spatial.py --input data/private/unified_pharmacies.parquet --output data/private/unified_pharmacies_enriched.parquet
```

---

## 10. Limitations & Future Improvements

- **Private Pharmacy Chains Pending:** The live public build currently displays all **21,950 Jan Aushadhi Kendras** (`Public`) and **165,552 NIN Govt Health Facilities**; multi-chain private pharmacy data (`Private`) is schema-ready and will plug in via `data/private/` or private Kaggle Secrets.
- **Boundary Vintage vs. Newly Created Districts:** `india_states.geojson` reflects 760 districts (~2020 vintage), while 2025/2026 store records include newer districts (e.g., *Maihar, Mauganj, Pandhurna* in MP; *Balotra, Beawar, Phalodi* in Rajasthan). Unmapped newer districts are surfaced in the State Deep-Dive table with `(new)` tags.
- **Slum GIS Coverage Caveat:** Municipal slum boundary overlays (`data/geo/slums/`) apply only to cities with published municipal GIS data; absence of polygons does not imply absence of informal settlements.
- **Phase 2 Roadmap:** Implement pincode-level *Pharmacy Desert* classification, Census/WorldPop per-100,000 population normalization on choropleths, `cKDTree` hospital-to-pharmacy leakage distances (1/3/5 km), and weighted *Road to 25,000* expansion recommendations.

---

## 11. Resources & Attributions

### Kaggle Datasets
- **Pradhan Mantri Bhartiya Janaushadhi Kendras (Public Pharmacy Dataset):** [suyashbaoney/pradhan-mantri-bhartiya-janaushadhi-kendras](https://www.kaggle.com/datasets/suyashbaoney/pradhan-mantri-bhartiya-janaushadhi-kendras)
- **Top 10 Generic Pharmacy Chains India (Private Pharmacy Dataset):** [suyashbaoney/top-10-generic-pharmacy-chains-india](https://www.kaggle.com/datasets/suyashbaoney/top-10-generic-pharmacy-chains-india)
- **NIN Health Facilities with Geo-Code (Secondary Govt Reference Layer):** [suyashbaoney/nin-health-faclities-with-geo-code](https://www.kaggle.com/datasets/suyashbaoney/nin-health-faclities-with-geo-code)

### Open-Source Geospatial & Socio-Economic Data
- **India State & District Boundaries:** [`udit-001/india-maps-data`](https://github.com/udit-001/india-maps-data)
- **Fallback Boundaries Reference:** [DataMeet Maps](https://github.com/datameet/maps) (CC BY 4.0)
- **Relative Wealth Index (2021):** [Meta Data for Good via HDX](https://data.humdata.org/dataset/relative-wealth-index)
- **City-Level Slum Polygons (Optional):** [`yashveeeeeeer/india-geodata`](https://github.com/yashveeeeeeer/india-geodata)
- **Settlement Zones (Optional):** Copernicus Global Human Settlement Layer (GHSL / DEGURBA)
