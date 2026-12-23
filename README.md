# AushadhiGrid

**Mapping India's Public vs. Private Pharmacy Access**

An interactive geospatial analytics dashboard built with Streamlit, PyDeck, Plotly, and DuckDB comparing **Public (Jan Aushadhi Kendras)** against **Private Pharmacy Chains** alongside socio-economic and settlement-zone layers.

---

## Quickstart

### Using `uv` (recommended locally)
```powershell
uv sync
python scripts/fetch_geo_layers.py --skip-rwi
uv run streamlit run app.py
```

### Using `requirements.txt` (Streamlit Community Cloud / pip)
```powershell
pip install -r requirements.txt
python scripts/fetch_geo_layers.py --skip-rwi
streamlit run app.py
```

To download the pan-India Meta Relative Wealth Index layer (`data/geo/india_rwi.parquet`) as well:
```powershell
python scripts/fetch_geo_layers.py
```

---

## Data Architecture & Privacy Model

AushadhiGrid enforces a **zero-PII, two-tier privacy model**:

- **Core Unified Schema (`unified_pharmacies.parquet`) — 10 columns:**
  `store_id`, `chain`, `sector`, `store_name`, `lat`, `lon`, `pincode`, `city`, `district`, `state`
- **Optional Enriched Columns (`unified_pharmacies_enriched.parquet`):**
  `zone_class`, `city_tier`, `rwi_score`, `wealth_band`, `within_500m_slum`
- **Private Store Data:** Raw CSVs (`data/raw/`) and store-level Parquet files (`data/private/`) are gitignored.
- **Public Artifacts:** Only simplified open-source boundaries and aggregated summary tables belong in version control.
- **Runtime Guardrail:** Both `src/data_loader.py` and `scripts/enrich_spatial.py` enforce `FORBIDDEN_COLUMNS` (blocking PII fields such as phone numbers, emails, owner/pharmacist names, full street addresses, reviews, URLs, and disallowed schema columns like `pharmacy_type`).

### 3-Tier Data Loading
1. **Local Private File:** `data/private/unified_pharmacies_enriched.parquet` → fallback `data/private/unified_pharmacies.parquet`
2. **Private Kaggle Dataset (`kagglehub`):** Configured via `KAGGLE_API_TOKEN` and `KAGGLE_DATASET_HANDLE`
3. **Synthetic Demo Fallback:** 2,500 deterministic stores (`seed=42`) matching the exact schema so the app runs immediately out of the box.

---

## Private Kaggle Dataset Setup

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` (or paste into Streamlit Community Cloud → App Settings → Secrets):

```toml
KAGGLE_API_TOKEN = "KGAT_your_token_here"
KAGGLE_DATASET_HANDLE = "suyashbaoney/your-private-dataset"
```

Never commit `.streamlit/secrets.toml` to Git.

---

## Offline Spatial Enrichment (ETL)

Install offline geospatial libraries separately (not required on Streamlit Cloud):

```powershell
pip install -r requirements-etl.txt
python scripts/enrich_spatial.py `
  --input data/private/unified_pharmacies.parquet `
  --output data/private/unified_pharmacies_enriched.parquet
```

The script validates schema & India bounds (`6.0–38.0°N`, `68.0–98.0°E`), joins optional Copernicus GHSL/DEGURBA polygons (`data/geo/india_degurba_zones.geojson`), runs a `scipy.spatial.cKDTree` nearest-neighbor join against Meta RWI (`data/geo/india_rwi.parquet`), and computes `within_500m_slum` for any city GeoJSON placed in `data/geo/slums/`.

---

## Methodology Notes

- **Grouping of Private Chains:** AushadhiGrid intentionally omits any `pharmacy_type` column. Every private pharmacy chain in scope (`Apollo Pharmacy`, `MedPlus`, `DavaIndia`, `Tata 1mg`, `Netmeds`, `Genericart`, `PharmEasy`, etc.) retails generic medicines and/or in-house generics alongside or in place of branded drugs. While chains like DavaIndia and Genericart are generic-focused and full-line chains also stock branded formulations, all private chains are grouped under `sector = "Private"` and differentiated solely by `chain`.
- **Unified Indian Borders:** PyDeck defaults to `map_provider=None` so verified Indian GeoJSON polygons serve directly as the map canvas without external basemap border conflicts. A sidebar toggle switches to Carto Dark tiles if preferred.
- **Slum Boundary Coverage Caveat:** Slum boundary coverage is limited to cities with published municipal GIS data; absence of polygons does not imply absence of informal settlements.

---

## Open-Data Attributions

- **India State & District Boundaries:** [`udit-001/india-maps-data`](https://github.com/udit-001/india-maps-data) (primary state polygons + on-demand jsDelivr district boundaries)
- **Fallback Boundaries Reference:** [DataMeet Maps](https://github.com/datameet/maps) (CC BY 4.0)
- **City-Level Slum Polygons (Optional):** [`yashveeeeeeer/india-geodata`](https://github.com/yashveeeeeeer/india-geodata)
- **Relative Wealth Index (2021):** [Meta Data for Good via HDX](https://data.humdata.org/dataset/relative-wealth-index)
- **Settlement Zones (Optional):** Copernicus Global Human Settlement Layer (GHSL / DEGURBA)
