# Disclosure

## AI assistance

AI coding assistance was used in this project. Claude Code (Anthropic Claude models) wrote code and tests under team review. Claude was also used for research and for drafting the design and the build plan.

## Third-party libraries

| Library | Purpose |
|---|---|
| pandas | Tabular data handling |
| geopandas | Geospatial tables and spatial joins |
| shapely | Geometry operations |
| h3 (version 4 or newer) | H3 hexagonal grid cells |
| numpy | Numerical arrays and random draws |
| statsmodels | Time-series forecasting for registrations |
| rapidfuzz | Fuzzy name matching for charger records |
| rasterstats | Zonal statistics on population rasters |
| rasterio | Reading population rasters (CRS, pixel size, windowed reads to split coarse pixels) and test rasters |
| pyyaml | Reading config/defaults.yaml |
| jinja2 | Brief template rendering |
| streamlit | Dashboard application |
| pydeck | Map layers in the dashboard |
| fastapi, uvicorn | Local API server for the web dashboard (`python -m webapp`) |
| React, React Router | Web dashboard front end (`web/`) |
| deck.gl | Map layers in the web dashboard (no basemap tiles) |
| Vite, TypeScript | Build tooling for the web dashboard |
| lucide-react | Interface icons (ISC licence) |
| IBM Plex Sans, IBM Plex Mono (via @fontsource) | Fonts, bundled locally (SIL Open Font License) |
| pyarrow | Parquet file input and output |
| pytest (dev) | Test runner |

## Network use

The dashboard makes no network call at runtime. Streamlit's usage telemetry is on by default, so
`.streamlit/config.toml` switches it off (`browser.gatherUsageStats = false`) and runs headless.
Streamlit reads that file from the directory it is started in: start the dashboard from the
repository root with `streamlit run app/Home.py`.
