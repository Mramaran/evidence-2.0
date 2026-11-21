# EVidence 2.0 Verdict Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Pune verdict pipeline and offline dashboard described in the spec, with every engine producing a measured number, frozen by 12 Dec 2026.

**Architecture:** A Python package (`evidence/`) of small pure functions turns raw snapshots into tables in `data/processed/`. One command (`python -m evidence.pipeline`) runs the whole chain. A Streamlit app (`app/`) reads only `data/processed/` and never touches the network. Every code task is built and tested against a tiny synthetic fixture city, so code does not wait for real data.

**Tech Stack:** Python ≥ 3.11, pandas, geopandas, shapely, h3 ≥ 4, numpy, statsmodels, rapidfuzz, rasterstats, pyyaml, jinja2, streamlit, pydeck, pytest.

**Spec:** [`docs/superpowers/specs/2026-11-21-evidence-verdict-engine-design.md`](../specs/2026-11-21-evidence-verdict-engine-design.md). Read it before any task.

## Global Constraints

- Pilot area is PMC + PCMC. Analysis cells are H3 resolution 8. The two years are 2026 ("today") and 2030.
- Must-have charger classes: `low_power`, `car`. `heavy` is a stretch goal: compute it only if Tasks 1–24 are done.
- The dashboard reads only `data/processed/`. No network call at runtime, no external URL in `app/` or in the brief template.
- Expected use is labelled **"modelled estimate"** wherever it is shown or exported.
- An area without records is worded **"no listed station"**. The strings "no charger" and "no chargers" never appear in `app/` or the brief.
- A verdict describes a cell. No verdict table carries a `site_id` or a station name.
- Every file under `data/raw/` has a row in `data/manifest.csv` (source, URL, retrieval date, licence, sha256).
- Any synthetic or placeholder record or parameter carries a flag and is shown on the Evidence page.
- No parameter is tuned to reach the published 1–5% utilisation range.
- Every default lives in `config/defaults.yaml` and is listed on the Evidence page.
- Gates: **24 Nov** data gate, **30 Nov** register gate, **4 Dec** expected-use checkpoint, **12 Dec** freeze.

## Review Focus

Each line is pinned by a test in the task named.

1. A charger record with coordinates (0, 0), swapped latitude/longitude, or a point outside India must become Tier D and never reach the map or the supply totals. (Tasks 5, 7)
2. A cell or grid square with no records must read "no listed station" with confidence capped by register completeness, including when completeness cannot be estimated. (Tasks 8, 16, 17)
3. A segment with all-zero or very short registration history must not crash the forecast or divide by zero in the backtest. (Task 11)
4. A missing input (no substation data, no population for a cell, unknown charger power) must be shown as missing and never scored as zero. (Tasks 7, 13, 19)
5. Every dashboard page must render from local files with no external URL. (Tasks 23, 24)

## How tasks are written

- **[CODE]** tasks follow five steps. Steps 2, 4 and 5 are always the same and are written once here:
  - Step 2: run `pytest <the task's test file> -v`; expect FAIL because the function is not defined.
  - Step 4: run the same command; expect PASS. Then run `pytest -q`; expect no failures.
  - Step 5: `git add` the task's files and commit with the message given.
- **[HUMAN]** tasks need a team member (downloads, reading official texts, labelling). They have a checklist and a due date.
- Lanes: **L1** data and provenance, **L2** TrueCount, **L3** WattNeed, **L4** gap + NormCheck + verdict, **L5** dashboard and demo.

## File Structure

```
pyproject.toml
config/defaults.yaml          all tunable defaults
config/parameters.yaml        demand-model ranges with sources (Task 25 fills citations)
config/rules.yaml             NormCheck rule registry
config/pm_edrive.yaml         subsidy category notes for the screener
config/state_names.csv        alias -> canonical state name
config/mh_rto_district.csv    Maharashtra RTO code -> district
data/manifest.csv             one row per raw snapshot
data/raw/<source>/<date>/     immutable snapshots
data/labels/pairs.csv         hand-labelled duplicate pairs
data/labels/normcheck_audit.csv
data/processed/               everything the dashboard reads
evidence/config.py            load_settings
evidence/provenance.py        manifest
evidence/geo.py               cells, square grid, distances
evidence/truecount/{normalise,dedup,tiers,completeness,metrics}.py
evidence/wattneed/{fleet,forecast,energy,allocate}.py
evidence/gap/{accessibility,expected_use}.py
evidence/normcheck/{registry,urban_grid}.py
evidence/verdict/{engine,stability}.py
evidence/sites/{candidates,score,screener}.py
evidence/national/states.py
evidence/pipeline.py          runs everything
evidence/gate.py              30 Nov gate report
evidence/brief.py + evidence/templates/brief.html.j2
app/Home.py                   India overview
app/pages/1_Pune_Map.py       verdict map, thresholds, cell card, brief export
app/pages/2_Evidence.py       sources, quality numbers, assumptions
app/pages/3_Screener.py       proposal screener
app/lib.py                    cached loaders, shared labels
tests/conftest.py             the synthetic fixture city
tests/test_*.py               one file per module
```

## Data contracts

Column names below are exact. Later tasks rely on them.

| Table | Columns |
|---|---|
| `records` | `record_id` ("{source}:{id}"), `source` (bee/ocm/osm), `name`, `operator`, `lat`, `lon`, `power_kw`, `connectors` ("\|"-joined, lower case), `n_ports`, `state`, `last_updated`, `snapshot_id`, `is_synthetic`, `coord_issue` (none/zero/out_of_india/outside_area) |
| `sites` | `site_id`, `lat`, `lon`, `name`, `operator`, `sources`, `n_sources`, `tier` (A/B/C/D), `state`, `charger_class` (low_power/car/heavy/unknown), `capacity_kw`, `capacity_assumed`, `qualified`, `cell`, `is_synthetic` |
| `registrations` | `rto_code`, `state`, `month` (YYYY-MM), `segment` (e2w/e3w/ecar/ebus/egoods), `registrations`, `imputed` |
| `citywide_draws` | `charger_class`, `year`, `draw`, `kwh_day` |
| `demand_cells` | `cell`, `charger_class`, `year`, `kwh_p10`, `kwh_p50`, `kwh_p90`, `in_coverage` |
| `verdict_inputs` | `cell`, `charger_class`, `year`, `in_coverage`, `kwh_p10`, `kwh_p50`, `kwh_p90`, `access`, `n_qualified_reach`, `n_unverified_reach`, `site_in_cell`, `other_class_site_in_cell`, `any_unknown_state_reach`, `expected_use`, `new_charger_use`, `unreached_kwh`, `rule_result` |
| `verdicts` | `cell`, `charger_class`, `year`, `verdict`, `reasons` ("\|"-joined codes), `confidence` (high/medium/low), `stability`, `conflict` |
| `squares` | `square_id`, `geometry`, `result` (pass/unknown/fail_no_listed_station), `confidence` |

`verdict_inputs` fields, per cell × class × year: `access` is the accessibility score from qualified sites of this class; `n_qualified_reach` counts qualified sites of this class inside the catchment; `n_unverified_reach` counts located non-qualified sites of any class inside it; `site_in_cell` is True when a qualified site of this class lies in the cell; `other_class_site_in_cell` is True when a qualified site of another or unknown class lies in the cell; `any_unknown_state_reach` is True when any qualified site in reach has state `unknown`; `unreached_kwh` is the cell's demand that no site in reach can take; `rule_result` is the NormCheck result the cell inherits.

`state` values: `operational`, `reported_operational`, `not_operational`, `under_construction`, `planned`, `unknown`.
`verdict` values: `build`, `upgrade`, `verify_first`, `relocate`, `dont_build`, `not_enough_evidence`.

---

### Task 1 [CODE, L1, 21–22 Nov]: Skeleton, settings and the fixture city

**Files:** Create `pyproject.toml`, `.gitignore`, `config/defaults.yaml`, `evidence/__init__.py`, `evidence/config.py`, `tests/__init__.py`, `tests/conftest.py`, `tests/test_config.py`

**Interfaces:**
- Produces: `load_settings(path: str = "config/defaults.yaml") -> dict` (nested dict, exactly the YAML). Fixtures `settings`, `tiny_boundary`, `tiny_cells`, `tiny_records`, `tiny_sites`, `tiny_demand` (defined below; Tasks 4–7 replace hand-built fixture bodies with real function calls where noted).

- [ ] **Step 0: Set up the repository**

Run `git init`, create a virtual environment, and write `pyproject.toml` with the Tech Stack dependencies and `pytest` as a dev dependency. `.gitignore` excludes `data/raw/`, `data/processed/`, `.venv/`, `__pycache__/`.

- [ ] **Step 1: Write `config/defaults.yaml` and the failing test**

```yaml
pilot: {name: "Pune (PMC + PCMC)", h3_resolution: 8, utm_epsg: 32643, years: [2026, 2030]}
classes: {must_have: [low_power, car], stretch: [heavy]}
segment_class: {e2w: low_power, e3w: low_power, ecar: car, ebus: heavy, egoods: heavy}
truecount:
  dedup_distance_m: 100
  sure_match_distance_m: 25
  sample_distance_m: 500
  name_similarity_min: 80
  stale_after_days: 730
  low_power_max_kw: 12
  car_connectors: [type2, ccs2, chademo, gbt]
  default_capacity_kw: {low_power: 3.3, car: 30, heavy: 120}
gap:
  catchment_km: {low_power: 1.5, car: 3.0, heavy: 10.0}
  detour_factor: 1.3
  operating_hours: 18
  availability: 0.9
expected_use:
  bands: {very_low: 0.02, low: 0.05, moderate: 0.15}
  published_range: [0.01, 0.05]
  standard_kw: {low_power: 3.3, car: 60, heavy: 120}
verdict:
  need_high_quantile: 0.67
  need_low_quantile: 0.33
  access_low: 1.0
  relocate_rings: 2
  confidence: {spread_medium: 3.0, spread_low: 6.0, completeness_medium: 0.8, completeness_low: 0.5}
  stability_draws: 200
wattneed: {mc_draws: 2000, seed: 20261121, holdout_months: 6, min_history_months: 24}
sites:
  weights: {unmet_demand: 0.30, coverage_gap: 0.20, road_access: 0.15, policy_priority: 0.15, readiness: 0.10, cost_risk: 0.10}
  policy_priority: {government: 1.0, fuel: 0.7, parking: 0.5}
  readiness: {fuel: 1.0, parking: 0.7, government: 0.6}
  target_use: 0.15
  rank_perturbation: 0.2
  top_n: 10
features: {expected_use: true}
```

```python
# tests/test_config.py
from evidence.config import load_settings

def test_defaults_load():
    s = load_settings()
    assert s["pilot"]["h3_resolution"] == 8
    assert s["pilot"]["years"] == [2026, 2030]
    assert s["expected_use"]["bands"] == {"very_low": 0.02, "low": 0.05, "moderate": 0.15}
    assert abs(sum(s["sites"]["weights"].values()) - 1.0) < 1e-9
```

- [ ] **Step 3: Implement `load_settings` and the fixtures**

`tests/conftest.py` fixtures (all synthetic, all `is_synthetic=True`):
- `settings`: `load_settings()`.
- `tiny_boundary`: `shapely.geometry.box(73.84, 18.50, 73.87, 18.53)`.
- `tiny_records`: a `records` DataFrame with exactly these rows: `ocm:1` "Alpha Charge Hub" at (18.5100, 73.8500), 30 kW, `ccs2`, reported_operational; `osm:1` "Alpha Charge Hub" at (18.5102, 73.8501), no power; `osm:2` "Beta Point" at (18.5250, 73.8650), 3.3 kW, no connectors; `ocm:2` "Gamma" at (0.0, 0.0); `ocm:3` "Delta" with lat 73.86, lon 18.52; `osm:3` "Epsilon" at (18.5200, 73.8600), state planned. For all rows: `last_updated` is 2026-10-01, `n_ports` is 1 where power is given, `operator` is empty, and `state` is `unknown` unless stated above.
- `tiny_cells`, `tiny_sites`, `tiny_demand`: start as small hand-built frames matching the contracts; Tasks 4, 7 and 13 switch them to call the real functions on `tiny_boundary` / `tiny_records`.

- [ ] **Step 5: Commit** `chore: project skeleton, defaults and fixture city`

---

### Task 2 [CODE, L1, 22 Nov]: Snapshot manifest

**Files:** Create `evidence/provenance.py`, `tests/test_provenance.py`

**Interfaces:**
- Produces: `register_snapshot(path, source_name, url, licence, retrieved_on, manifest="data/manifest.csv") -> str` (returns `snapshot_id` = `"{source_name}-{retrieved_on}-{sha256[:8]}"`); `verify_manifest(manifest, raw_root="data/raw") -> list[str]` (returns problems: files whose hash changed, files under `raw_root` with no manifest row).

- [ ] **Step 1: Write the failing test**

```python
def test_register_then_verify(tmp_path):
    f = tmp_path / "raw" / "ocm" / "a.json"; f.parent.mkdir(parents=True); f.write_text("{}")
    m = tmp_path / "manifest.csv"
    sid = register_snapshot(f, "ocm", "https://example.org", "CC-BY", "2026-11-23", manifest=m)
    assert sid.startswith("ocm-2026-11-23-")
    assert verify_manifest(m, raw_root=tmp_path / "raw") == []

def test_verify_reports_changed_and_unregistered(tmp_path):
    raw = tmp_path / "raw"; raw.mkdir(); m = tmp_path / "manifest.csv"
    a = raw / "a.csv"; a.write_text("x"); register_snapshot(a, "bee", "u", "l", "2026-11-23", manifest=m)
    a.write_text("changed"); (raw / "b.csv").write_text("y")
    problems = verify_manifest(m, raw_root=raw)
    assert any("a.csv" in p and "hash" in p for p in problems)
    assert any("b.csv" in p and "unregistered" in p for p in problems)
```

- [ ] **Step 3: Implement both functions in `evidence/provenance.py`**
- [ ] **Step 5: Commit** `feat: snapshot manifest with hash verification`

---

### Task 3 [HUMAN, L1, due 24 Nov]: Data gate

Download each source, place it under `data/raw/<source>/<YYYY-MM-DD>/`, and call `register_snapshot` for every file. Tick only when the file is on disk and in the manifest.

- [ ] **BEE EV Yatra** public charging station list → `data/raw/bee/`. If it cannot be obtained by 24 Nov, write that in `data/raw/bee/UNAVAILABLE.md` with what was tried; the register then uses the other two sources (spec 7.2).
- [ ] **Open Charge Map**: register for a free API key, pull all India POIs as JSON → `data/raw/ocm/`. Record the licence text shown by the service.
- [ ] **OpenStreetMap**: download the Geofabrik India extract. With `osmium tags-filter` and `osmium export`, produce GeoJSON files in `data/raw/osm/`: `charging_station.geojson` (amenity=charging_station, all India), and for Pune district `fuel.geojson`, `parking.geojson`, `government.geojson` (office=government, amenity=townhall), `substation.geojson` (power=substation), `major_roads.geojson` (highway=motorway/trunk/primary/secondary).
- [ ] **Boundaries** → `data/raw/boundaries/`: `pmc.geojson`, `pcmc.geojson`, `india_states.geojson`, `maharashtra_districts.geojson`. Record source and licence for each.
- [ ] **Population raster** (GHSL or WorldPop, covering Pune district) → `data/raw/population/`.
- [ ] **VAHAN**: find the RTO codes covering PMC and PCMC and list them in `data/raw/vahan/RTO_SCOPE.md`. Export monthly registrations by vehicle class and fuel for those RTOs, as far back as the dashboard allows, and convert to the `registrations` contract as `data/raw/vahan/<date>/registrations.csv`. Document the vehicle-class → segment mapping used in `data/raw/vahan/SEGMENT_MAP.md`. Also save `state_ev_registrations.csv` (`state`, `ev_registered`, `as_of`) and Maharashtra RTO totals `mh_rto_ev_registrations.csv` (`rto_code`, `ev_registered`, `as_of`).
- [ ] **Official state-wise public charging station counts** from a dated government reply → `data/raw/national/state_station_counts.csv` (`state`, `stations`, `as_of`, `source_ref`), with the source PDF beside it.
- [ ] **Policy PDFs** → `data/raw/policy/`: MoP EVCI Guidelines 2024 and amendment, Maharashtra EV Policy 2025, PM E-DRIVE operational guidelines.
- [ ] Run `python -c "from evidence.provenance import verify_manifest; print(verify_manifest('data/manifest.csv'))"`; expected output `[]`.
- [ ] Post the gate result to the team: which sources arrived, which did not.

---

### Task 4 [CODE, L1, 22–23 Nov]: Cells, square grid, distances

**Files:** Create `evidence/geo.py`, `tests/test_geo.py`

**Interfaces:**
- Produces: `cells_for_boundary(boundary: Polygon | MultiPolygon, resolution: int) -> GeoDataFrame[cell, geometry, lat, lon]` (EPSG:4326; `lat`/`lon` are cell centres); `square_grid(boundary, utm_epsg: int, size_m: int = 1000) -> GeoDataFrame[square_id, geometry]` (in `utm_epsg`; origin snapped to multiples of `size_m`; only squares intersecting the boundary); `haversine_km(lat1, lon1, lat2, lon2)` (numpy-broadcastable); `cell_of(lat, lon, resolution) -> str`; `square_of(cells, squares) -> Series` (cell → `square_id` of the square containing the cell centre).

- [ ] **Step 1: Write the failing test**

```python
def test_cells_cover_boundary(tiny_boundary):
    cells = cells_for_boundary(tiny_boundary, 8)
    assert {"cell", "geometry", "lat", "lon"} <= set(cells.columns)
    assert len(cells) >= 5 and cells["cell"].is_unique

def test_square_grid_is_snapped_1km(tiny_boundary):
    sq = square_grid(tiny_boundary, 32643, 1000)
    x0, y0, x1, y1 = sq.geometry.iloc[0].bounds
    assert round(x1 - x0) == 1000 and round(y1 - y0) == 1000
    assert round(x0) % 1000 == 0 and round(y0) % 1000 == 0

def test_haversine():
    assert haversine_km(18.52, 73.86, 18.52, 73.86) == 0
    assert 110 < haversine_km(18.0, 73.86, 19.0, 73.86) < 112

def test_every_cell_gets_a_square(tiny_boundary):
    cells = cells_for_boundary(tiny_boundary, 8); sq = square_grid(tiny_boundary, 32643)
    assert square_of(cells, sq).notna().sum() >= len(cells) - 2  # edge cells may fall outside
```

- [ ] **Step 3: Implement in `evidence/geo.py`** using `h3.geo_to_cells` and `h3.cell_to_latlng`. Switch the `tiny_cells` fixture to `cells_for_boundary(tiny_boundary, 8)`.
- [ ] **Step 5: Commit** `feat: H3 cells, 1 km square grid, distances`

---

### Task 5 [CODE, L2, 23–25 Nov]: Normalise source records

**Files:** Create `evidence/truecount/__init__.py`, `evidence/truecount/normalise.py`, `tests/test_normalise.py`

**Interfaces:**
- Produces: `normalise_ocm(raw: list[dict], snapshot_id: str) -> DataFrame`, `normalise_osm(gdf: GeoDataFrame, snapshot_id: str) -> DataFrame`, `normalise_bee(df: DataFrame, snapshot_id: str) -> DataFrame`, each returning the `records` contract; `validate_coords(records, area: Polygon | None = None) -> DataFrame` (fills `coord_issue`); `combine(*frames) -> DataFrame`.

Rules: `coord_issue` is `zero` when lat and lon are both 0; `out_of_india` when lat is outside 6–38 or lon outside 68–98; `outside_area` when `area` is given and the point is not inside it; else `none`. Connector strings are lower-cased and mapped to `type2`, `ccs2`, `chademo`, `gbt`, `socket_15a`, `bharat_ac001`, `bharat_dc001`, or kept as-is. A source status meaning planned maps to `planned`; a missing status maps to `unknown`; an operational flag from a listing maps to `reported_operational` (never `operational`, which is reserved for field-verified records).

- [ ] **Step 1: Write the failing test**

```python
def test_coord_issues(tiny_records, tiny_boundary):
    r = validate_coords(tiny_records, area=tiny_boundary).set_index("record_id")
    assert r.loc["ocm:1", "coord_issue"] == "none"
    assert r.loc["ocm:2", "coord_issue"] == "zero"
    assert r.loc["ocm:3", "coord_issue"] == "out_of_india"   # swapped lat/lon

def test_ocm_status_and_connectors():
    raw = [{"ID": 7, "AddressInfo": {"Title": "X", "Latitude": 18.51, "Longitude": 73.85},
            "StatusType": None, "OperatorInfo": None,
            "Connections": [{"PowerKW": 30, "ConnectionType": {"Title": "CCS (Type 2)"}, "Quantity": 2}]}]
    r = normalise_ocm(raw, "ocm-x").iloc[0]
    assert r["record_id"] == "ocm:7" and r["state"] == "unknown"
    assert r["connectors"] == "ccs2" and r["power_kw"] == 30 and r["n_ports"] == 2

def test_osm_missing_power_is_nan():
    import geopandas as gpd, math
    from shapely.geometry import Point
    g = gpd.GeoDataFrame({"id": ["node/1"], "name": ["Y"]}, geometry=[Point(73.85, 18.51)], crs=4326)
    r = normalise_osm(g, "osm-x").iloc[0]
    assert math.isnan(r["power_kw"]) and r["source"] == "osm"
```

- [ ] **Step 3: Implement the adapters.** Inspect the real BEE file's columns (Task 3) before writing `normalise_bee`; if BEE is unavailable, implement it to raise `NotImplementedError("BEE list not obtained")` and skip its call in the pipeline.
- [ ] **Step 5: Commit** `feat: normalise charger records from three sources`

---

### Task 6 [CODE, L2, 25–27 Nov]: Duplicate detection

**Files:** Create `evidence/truecount/dedup.py`, `tests/test_dedup.py`

**Interfaces:**
- Consumes: `records` with `coord_issue`; `haversine_km`.
- Produces: `candidate_pairs(records, max_distance_m: float) -> DataFrame[record_id_a, record_id_b, distance_m, name_score, same_operator]` (only records with `coord_issue == "none"`; `name_score` is `rapidfuzz.fuzz.token_set_ratio`, 0 if either name is empty); `match_pairs(pairs, settings) -> DataFrame` (adds `is_match`); `cluster_sites(records, matched_pairs) -> Series` (record_id → `site_id`, transitive, every record gets one).

Match rule: `distance_m <= dedup_distance_m` **and** (`name_score >= name_similarity_min` **or** `same_operator` **or** `distance_m <= sure_match_distance_m`).

- [ ] **Step 1: Write the failing test**

```python
def test_alpha_duplicates_merge(tiny_records, tiny_boundary, settings):
    r = validate_coords(tiny_records, tiny_boundary)
    pairs = match_pairs(candidate_pairs(r, 500), settings)
    sid = cluster_sites(r, pairs[pairs["is_match"]])
    assert sid["ocm:1"] == sid["osm:1"]
    assert sid["osm:2"] != sid["ocm:1"]
    assert sid.notna().all() and len(sid) == len(r)

def test_bad_coordinates_never_pair(tiny_records, tiny_boundary):
    pairs = candidate_pairs(validate_coords(tiny_records, tiny_boundary), 10_000_000)
    ids = set(pairs["record_id_a"]) | set(pairs["record_id_b"])
    assert "ocm:2" not in ids and "ocm:3" not in ids

def test_clusters_are_transitive():
    import pandas as pd
    recs = pd.DataFrame({"record_id": ["a", "b", "c"]})
    m = pd.DataFrame({"record_id_a": ["a", "b"], "record_id_b": ["b", "c"]})
    sid = cluster_sites(recs, m)
    assert sid["a"] == sid["b"] == sid["c"]
```

- [ ] **Step 3: Implement.** Block candidates by H3 resolution-9 cell plus its `grid_disk` neighbours sized to `max_distance_m`, so India-wide runs stay fast. Cluster with union-find.
- [ ] **Step 5: Commit** `feat: rule-based duplicate detection and site clustering`

---

### Task 7 [CODE, L2, 27–28 Nov]: Tiers, charger class, qualified supply

**Files:** Create `evidence/truecount/tiers.py`, `tests/test_tiers.py`

**Interfaces:**
- Consumes: `records`, `site_id` Series, `settings`, `cell_of`.
- Produces: `classify_charger(power_kw, connectors: str, settings) -> str`; `build_sites(records, site_ids, settings, today: date) -> DataFrame` (the `sites` contract).

Rules (spec 7.3):
- Tier **D**: no record in the cluster has `coord_issue == "none"`. Tier **A**: two or more distinct sources. Tier **C**: one source and (`last_updated` older than `stale_after_days`, or name and operator both empty). Tier **B**: otherwise.
- Site `state`: `reported_operational` if any record says so; else the single non-unknown state if there is one; else `unknown`.
- `qualified`: tier A or B, and state not in `planned`, `under_construction`, `not_operational`.
- `classify_charger`: `car` if any connector is in `car_connectors` or `power_kw > low_power_max_kw`; `low_power` if `power_kw <= low_power_max_kw`; `unknown` if power is NaN and no connector decides.
- `capacity_kw`: the largest `power_kw × n_ports` reported by any one record in the cluster (never the sum across sources). If NaN and the class is known, use `default_capacity_kw[class]` and set `capacity_assumed = True`. If the class is `unknown`, `capacity_kw` stays NaN.
- Site position: the mean of valid record positions. Tier D sites have NaN position and NaN `cell`.

- [ ] **Step 1: Write the failing test**

```python
from datetime import date

def _sites(tiny_records, tiny_boundary, settings):
    r = validate_coords(tiny_records, tiny_boundary)
    p = match_pairs(candidate_pairs(r, 500), settings)
    return r, build_sites(r, cluster_sites(r, p[p["is_match"]]), settings, date(2026, 11, 21))

def test_tiers_and_qualification(tiny_records, tiny_boundary, settings):
    r, s = _sites(tiny_records, tiny_boundary, settings)
    by_name = s.set_index("name")
    assert by_name.loc["Alpha Charge Hub", "tier"] == "A" and by_name.loc["Alpha Charge Hub", "qualified"]
    assert by_name.loc["Beta Point", "tier"] == "B"
    assert by_name.loc["Gamma", "tier"] == "D" and not by_name.loc["Gamma", "qualified"]
    assert by_name.loc["Delta", "tier"] == "D"
    assert not by_name.loc["Epsilon", "qualified"]          # planned
    assert by_name.loc["Gamma", "cell"] != by_name.loc["Gamma", "cell"]  # NaN

def test_class_and_capacity(tiny_records, tiny_boundary, settings):
    _, s = _sites(tiny_records, tiny_boundary, settings)
    a = s.set_index("name").loc["Alpha Charge Hub"]
    assert a["charger_class"] == "car" and a["capacity_kw"] == 30 and not a["capacity_assumed"]
    b = s.set_index("name").loc["Beta Point"]
    assert b["charger_class"] == "low_power"

def test_unknown_power_is_not_zero(settings):
    assert classify_charger(float("nan"), "", settings) == "unknown"
```

- [ ] **Step 3: Implement.** Switch the `tiny_sites` fixture to the `_sites` chain above.
- [ ] **Step 5: Commit** `feat: evidence tiers, charger class and qualified supply`

---

### Task 8 [CODE, L2, 28–29 Nov]: Completeness estimate, pair sampling, matching accuracy

**Files:** Create `evidence/truecount/completeness.py`, `evidence/truecount/metrics.py`, `tests/test_completeness.py`, `tests/test_metrics.py`

**Interfaces:**
- Produces: `capture_recapture(n1: int, n2: int, m: int) -> dict` with keys `register_size`, `n_est`, `completeness_upper` (both `None` when `m == 0`); `register_completeness(sites, source_a: str, source_b: str) -> dict` (counts sites, not records; locatable sites only; the pipeline passes the two sources with the most sites); `sample_pairs(pairs, n: int, seed: int) -> DataFrame` (adds empty `label_a`, `label_b`; half the sample from pairs with `is_match`, half from non-matches, spread across distance); `matching_metrics(labelled) -> dict` with `precision`, `recall`, `n_scored`, `n_disagreed`.

- [ ] **Step 1: Write the failing test**

```python
def test_capture_recapture_numbers():
    out = capture_recapture(60, 40, 20)
    assert out["register_size"] == 80 and out["n_est"] == 120
    assert abs(out["completeness_upper"] - 80 / 120) < 1e-9

def test_no_overlap_cannot_estimate():
    out = capture_recapture(10, 10, 0)
    assert out["n_est"] is None and out["completeness_upper"] is None

def test_metrics_exclude_disagreements():
    import pandas as pd
    lab = pd.DataFrame({"is_match": [1, 1, 0, 0, 1], "label_a": [1, 0, 1, 0, 1], "label_b": [1, 0, 1, 0, 0]})
    m = matching_metrics(lab)
    assert m["n_disagreed"] == 1 and m["n_scored"] == 4
    assert m["precision"] == 0.5 and m["recall"] == 0.5
```

- [ ] **Step 3: Implement.** `completeness_upper` is capped at 1.0. Add `scripts/make_label_sheet.py`, which writes `data/labels/pairs_to_label.csv` with both records' name, operator, position, power and a map link column left blank for offline use.
- [ ] **Step 5: Commit** `feat: register completeness estimate and matching accuracy`

---

### Task 9 [HUMAN, L2, due 30 Nov]: Label duplicate pairs

- [ ] Run the pipeline through dedup on real Pune data, then `python scripts/make_label_sheet.py --n 300 --seed 1`.
- [ ] Two people label every pair independently (`1` same physical site, `0` different), without seeing each other's column. Minimum 150 pairs, target 300.
- [ ] Save as `data/labels/pairs.csv`. Do not resolve disagreements; the metric reports them.
- [ ] Record precision, recall, `n_scored`, `n_disagreed`. State in the methodology that recall is measured among pairs within `sample_distance_m` (500 m).

---

### Task 10 [CODE, L3, 23–25 Nov]: Registrations and active fleet

**Files:** Create `evidence/wattneed/__init__.py`, `evidence/wattneed/fleet.py`, `tests/test_fleet.py`

**Interfaces:**
- Produces: `validate_registrations(df) -> DataFrame` (the `registrations` contract; missing months between the first and last month of each `rto_code` × `segment` are added with 0 and `imputed=True`; raises `ValueError` on an unknown segment, a negative count, or a duplicate key); `active_fleet(reg, as_of: str, scrappage_rate: float) -> Series` (segment → vehicles; each month's registrations × `(1 - scrappage_rate) ** age_in_years`, age measured to `as_of`).

- [ ] **Step 1: Write the failing test**

```python
import pandas as pd, pytest

def _reg(rows):
    return pd.DataFrame(rows, columns=["rto_code", "state", "month", "segment", "registrations"])

def test_gap_months_are_imputed():
    out = validate_registrations(_reg([["MH12", "MH", "2026-01", "e2w", 10], ["MH12", "MH", "2026-03", "e2w", 30]]))
    feb = out[out["month"] == "2026-02"].iloc[0]
    assert feb["registrations"] == 0 and feb["imputed"]

def test_rejects_bad_rows():
    with pytest.raises(ValueError): validate_registrations(_reg([["MH12", "MH", "2026-01", "tractor", 1]]))
    with pytest.raises(ValueError): validate_registrations(_reg([["MH12", "MH", "2026-01", "e2w", -1]]))

def test_active_fleet_no_scrappage_is_cumulative():
    reg = validate_registrations(_reg([["MH12", "MH", "2025-11", "e2w", 100], ["MH12", "MH", "2026-11", "e2w", 50]]))
    assert active_fleet(reg, "2026-11", 0.0)["e2w"] == 150
    assert abs(active_fleet(reg, "2026-11", 0.1)["e2w"] - (100 * 0.9 + 50)) < 1e-6
```

- [ ] **Step 3: Implement.**
- [ ] **Step 5: Commit** `feat: registration validation and active fleet`

---

### Task 11 [CODE, L3, 25–27 Nov]: Forecast and backtest

**Files:** Create `evidence/wattneed/forecast.py`, `tests/test_forecast.py`

**Interfaces:**
- Produces: `forecast_registrations(series: pd.Series, horizon_months: int, min_history: int = 24) -> pd.Series` (monthly values ≥ 0; `.attrs["method"]` is `holt_damped`, or `naive_mean` when the series has fewer than `min_history` points or is all zero; `naive_mean` repeats the mean of the last 12 points); `backtest(series, holdout_months: int, min_history: int = 24) -> dict` with `wape_model`, `wape_naive` (naive = last training value repeated), `method`, `n_train`. WAPE = Σ|error| ÷ Σ actual over the holdout; `None` when Σ actual is 0.

- [ ] **Step 1: Write the failing test**

```python
import pandas as pd

def _s(vals):
    return pd.Series(vals, index=pd.period_range("2023-01", periods=len(vals), freq="M"))

def test_trend_beats_naive_on_growth():
    r = backtest(_s([10 * i for i in range(1, 37)]), 6)
    assert r["method"] == "holt_damped" and r["wape_model"] < r["wape_naive"]

def test_all_zero_history_does_not_crash():
    r = backtest(_s([0] * 36), 6)
    assert r["wape_model"] is None and r["wape_naive"] is None
    assert (forecast_registrations(_s([0] * 36), 12) == 0).all()

def test_short_history_uses_naive():
    f = forecast_registrations(_s([5, 7, 9]), 4)
    assert f.attrs["method"] == "naive_mean" and len(f) == 4 and (f >= 0).all()
```

- [ ] **Step 3: Implement** with `statsmodels.tsa.holtwinters.ExponentialSmoothing(trend="add", damped_trend=True)`; clip forecasts at 0.
- [ ] **Step 5: Commit** `feat: registration forecast with holdout backtest`

---

### Task 12 [CODE, L3, 27–29 Nov]: Energy model with uncertainty

**Files:** Create `config/parameters.yaml`, `evidence/wattneed/energy.py`, `tests/test_energy.py`

**Interfaces:**
- Produces: `load_parameters(path="config/parameters.yaml") -> dict` (raises `ValueError` naming every parameter whose `source` is empty); `simulate_daily_kwh(fleet: dict[str, float], params: dict, n_draws: int, seed: int) -> DataFrame[segment, draw, kwh_day, km_day, kwh_km, public_share, efficiency, pilot_share]`; `to_class_draws(sim, segment_class: dict, year: int) -> DataFrame` (the `citywide_draws` contract); `summarise(class_draws) -> DataFrame[charger_class, year, kwh_p10, kwh_p50, kwh_p90]`; `sensitivity(sim) -> DataFrame[segment, parameter, abs_spearman]` sorted descending.

Formula per draw: `kwh_day = fleet × km_day × kwh_km × public_share × pilot_share ÷ efficiency`. Each parameter is `{low, mode, high, source, is_placeholder}`, drawn from a triangular distribution; when `low == high` the value is constant.

`config/parameters.yaml` starter content. Every entry below is a **placeholder team assumption** (`is_placeholder: true`, `source: "PLACEHOLDER: team assumption, replace in Task 25"`):

| Parameter | e2w | e3w | ecar | ebus | egoods |
|---|---|---|---|---|---|
| `km_day` low / mode / high | 20 / 30 / 45 | 60 / 90 / 120 | 25 / 35 / 60 | 150 / 200 / 250 | 60 / 80 / 120 |
| `kwh_km` | 0.025 / 0.03 / 0.04 | 0.06 / 0.08 / 0.10 | 0.12 / 0.15 / 0.18 | 1.0 / 1.2 / 1.4 | 0.2 / 0.3 / 0.4 |
| `public_share` | 0.05 / 0.10 / 0.20 | 0.20 / 0.40 / 0.60 | 0.10 / 0.20 / 0.35 | 0.0 / 0.05 / 0.15 | 0.10 / 0.25 / 0.40 |

Shared: `efficiency` 0.85 / 0.90 / 0.95; `scrappage_rate` 0.02 / 0.04 / 0.06; `pilot_share` 0.5 / 0.7 / 0.9.

- [ ] **Step 1: Write the failing test**

```python
import pytest

def _const(v): return {"low": v, "mode": v, "high": v, "source": "test", "is_placeholder": False}

def _params():
    seg = {"km_day": _const(30), "kwh_km": _const(0.03), "public_share": _const(0.1)}
    return {"segments": {"e2w": seg}, "shared": {"efficiency": _const(0.9), "pilot_share": _const(1.0)}}

def test_exact_value_with_constant_inputs():
    sim = simulate_daily_kwh({"e2w": 1000}, _params(), 50, seed=1)
    assert abs(sim["kwh_day"] - 100.0).max() < 1e-9      # 1000*30*0.03*0.1/0.9

def test_seed_is_reproducible_and_percentiles_ordered(settings):
    p = load_parameters()
    a = simulate_daily_kwh({"e2w": 1000, "ecar": 100}, p, 500, seed=7)
    b = simulate_daily_kwh({"e2w": 1000, "ecar": 100}, p, 500, seed=7)
    assert a["kwh_day"].equals(b["kwh_day"])
    s = summarise(to_class_draws(a, settings["segment_class"], 2026))
    assert (s["kwh_p10"] <= s["kwh_p50"]).all() and (s["kwh_p50"] <= s["kwh_p90"]).all()

def test_missing_source_is_refused(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("segments: {e2w: {km_day: {low: 1, mode: 1, high: 1, source: '', is_placeholder: false}}}\nshared: {}\n")
    with pytest.raises(ValueError, match="km_day"): load_parameters(f)
```

- [ ] **Step 3: Implement.**
- [ ] **Step 5: Commit** `feat: Monte Carlo public-charging energy model`

---

### Task 13 [CODE, L3, 29 Nov – 1 Dec]: Spread demand to cells

**Files:** Create `evidence/wattneed/allocate.py`, `tests/test_allocate.py`

**Interfaces:**
- Produces: `population_per_cell(raster_path, cells: GeoDataFrame) -> Series` (cell → people; zonal sum with `rasterstats`; NaN where the raster has no data); `cell_weights(population: Series) -> Series` (sums to 1 over cells with population; NaN population stays NaN; raises `ValueError` if the total is 0); `allocate(summary: DataFrame, weights: Series) -> DataFrame` (the `demand_cells` contract; `in_coverage` is False and the kWh columns are NaN where the weight is NaN).

- [ ] **Step 1: Write the failing test**

```python
import pandas as pd, numpy as np, pytest

def test_weights_and_conservation():
    w = cell_weights(pd.Series({"a": 300.0, "b": 100.0, "c": np.nan}))
    assert abs(w.sum() - 1.0) < 1e-9 and np.isnan(w["c"]) and w["a"] == 0.75
    summ = pd.DataFrame([{"charger_class": "car", "year": 2026, "kwh_p10": 80, "kwh_p50": 100, "kwh_p90": 140}])
    d = allocate(summ, w)
    assert abs(d["kwh_p50"].sum() - 100) < 1e-9
    c = d[d["cell"] == "c"].iloc[0]
    assert not c["in_coverage"] and np.isnan(c["kwh_p50"])     # missing, not zero

def test_zero_population_is_refused():
    with pytest.raises(ValueError): cell_weights(pd.Series({"a": 0.0}))
```

- [ ] **Step 3: Implement.** Switch the `tiny_demand` fixture to `allocate` with equal weights over `tiny_cells` and 1,000 kWh/day for `car`, 200 for `low_power`, both years.
- [ ] **Step 5: Commit** `feat: allocate citywide demand to cells`

---

### Task 14 [CODE, L4, 24–27 Nov]: Accessibility and equity

**Files:** Create `evidence/gap/__init__.py`, `evidence/gap/accessibility.py`, `tests/test_accessibility.py`

**Interfaces:**
- Produces: `gaussian_weight(d_km, d0_km) -> np.ndarray` = `(exp(-0.5·(d/d0)²) − exp(-0.5)) ÷ (1 − exp(-0.5))` for `d <= d0`, else 0; `site_supply_kwh(sites, settings) -> Series` (site_id → `capacity_kw × operating_hours × availability`); `distance_matrix(cells, sites, detour_factor) -> np.ndarray` (cells × sites, haversine × detour); `accessibility(demand: DataFrame[cell, lat, lon, kwh_p50], sites: DataFrame[site_id, lat, lon, supply_kwh], d0_km, detour_factor) -> Series` (cell → A; two-step: `R_j = S_j ÷ Σ_k D_k·G(d_kj)`, `A_i = Σ_j R_j·G(d_ij)`; 0 when no site is in reach); `weighted_gini(values, weights) -> float`.

Callers pass only **qualified** sites of the class being analysed.

- [ ] **Step 1: Write the failing test**

```python
import numpy as np, pandas as pd

def test_gaussian_weight_ends():
    w = gaussian_weight(np.array([0.0, 3.0, 3.1]), 3.0)
    assert w[0] == 1.0 and abs(w[1]) < 1e-12 and w[2] == 0.0

def test_one_cell_one_site_ratio():
    d = pd.DataFrame({"cell": ["c1", "c2"], "lat": [18.51, 18.80], "lon": [73.85, 73.85], "kwh_p50": [100.0, 100.0]})
    s = pd.DataFrame({"site_id": ["s1"], "lat": [18.51], "lon": [73.85], "supply_kwh": [500.0]})
    a = accessibility(d, s, 3.0, 1.3)
    assert abs(a["c1"] - 5.0) < 1e-9 and a["c2"] == 0.0

def test_gini():
    assert weighted_gini([2, 2, 2, 2], [1, 1, 1, 1]) == 0
    assert abs(weighted_gini([0, 0, 0, 1], [1, 1, 1, 1]) - 0.75) < 1e-9
```

- [ ] **Step 3: Implement.**
- [ ] **Step 5: Commit** `feat: Gaussian two-step accessibility and Gini`

---

### Task 15 [CODE, L4, 27–30 Nov]: Expected use

**Files:** Create `evidence/gap/expected_use.py`, `tests/test_expected_use.py`

**Interfaces:**
- Consumes: `gaussian_weight`, `distance_matrix`.
- Produces: `allocate_demand_to_sites(demand, sites, d0_km, detour_factor) -> tuple[Series, Series]` (site_id → load kWh/day; cell → unreached kWh/day); each cell's demand is split across reachable sites in proportion to `G(d)`; a cell with no site in reach sends all its demand to "unreached". `cell_expected_use(demand, sites, d0_km, detour_factor) -> Series` (cell → mean of `load ÷ supply` over reachable sites, weighted by `G(d) × supply`; NaN when no site is in reach). `new_charger_use(demand, sites, cell_row, standard_kw, settings, d0_km) -> float` (re-run the allocation with one extra site at the cell centre; return that site's `load ÷ supply`). `citywide_use(total_demand_kwh, total_supply_kwh) -> float | None` (`None` when supply is 0). `use_band(u, bands: dict) -> str` (`very_low` below `bands["very_low"]`, `low` below `bands["low"]`, `moderate` below `bands["moderate"]`, else `high`; `"none"` for NaN). `implied_public_share(citywide_now: float, share_p50: float, published_range) -> tuple[float, float]` (`share_p50 × published ÷ citywide_now` for both ends).

- [ ] **Step 1: Write the failing test**

```python
import numpy as np, pandas as pd

def _d(): return pd.DataFrame({"cell": ["c1", "far"], "lat": [18.51, 18.90], "lon": [73.85, 73.85], "kwh_p50": [100.0, 40.0]})
def _s(n=1): return pd.DataFrame({"site_id": [f"s{i}" for i in range(n)], "lat": [18.51] * n, "lon": [73.85] * n, "supply_kwh": [500.0] * n})

def test_load_split_and_conservation():
    load, unreached = allocate_demand_to_sites(_d(), _s(2), 3.0, 1.3)
    assert abs(load["s0"] - 50) < 1e-9 and abs(load["s1"] - 50) < 1e-9
    assert unreached["far"] == 40 and abs(load.sum() + unreached.sum() - 140) < 1e-9

def test_cell_use_and_missing():
    u = cell_expected_use(_d(), _s(1), 3.0, 1.3)
    assert abs(u["c1"] - 0.2) < 1e-9 and np.isnan(u["far"])

def test_bands(settings):
    b = settings["expected_use"]["bands"]
    assert [use_band(x, b) for x in (0.019, 0.02, 0.05, 0.15, float("nan"))] == ["very_low", "low", "moderate", "high", "none"]

def test_citywide_and_reverse_calculation():
    assert citywide_use(100, 0) is None and citywide_use(30, 1000) == 0.03
    lo, hi = implied_public_share(0.30, 0.20, [0.01, 0.05])
    assert abs(lo - 0.20 * 0.01 / 0.30) < 1e-12 and abs(hi - 0.20 * 0.05 / 0.30) < 1e-12
```

- [ ] **Step 3: Implement.**
- [ ] **Step 5: Commit** `feat: expected-use estimate with demand conservation`

---

### Task 16 [CODE, L4, 30 Nov – 2 Dec]: NormCheck

**Files:** Create `config/rules.yaml`, `evidence/normcheck/__init__.py`, `evidence/normcheck/registry.py`, `evidence/normcheck/urban_grid.py`, `tests/test_normcheck.py`

**Interfaces:**
- Produces: `load_rules(path="config/rules.yaml") -> list[dict]` (each rule has `id`, `source_document`, `clause`, `effective_date`, `geography`, `unit`, `requirement`, `version`, `verified`; raises `ValueError` if any key is missing); `completeness_cap(completeness: float | None, settings) -> str` (`high` at or above `completeness_medium`, `medium` at or above `completeness_low`, else `low`; `low` for `None`); `evaluate_urban_grid(squares: GeoDataFrame, sites: DataFrame, completeness: float | None, settings) -> DataFrame` (the `squares` contract); `inherit_to_cells(cells, squares_result) -> Series` (cell → result, `unknown` when the cell centre is in no square); `audit_agreement(squares_result, audit: DataFrame[square_id, manual_result]) -> float`.

Result per square: `pass` if it contains a qualified site; else `unknown` if it contains any located tier C site, or any non-qualified site; else `fail_no_listed_station`. Confidence: `high` for `pass`; `low` for `unknown`; `completeness_cap(...)` for `fail_no_listed_station`.

`config/rules.yaml` starts with one rule, `MOP-2024-URBAN-GRID`, with `requirement: "at least one public charging station per 1 km x 1 km grid by 2030"`, `verified: false`, and `clause: "PLACEHOLDER: from news summary, replace in Task 25"`.

- [ ] **Step 1: Write the failing test**

```python
import geopandas as gpd, pandas as pd
from shapely.geometry import box

def _sq(): return gpd.GeoDataFrame({"square_id": ["q1", "q2", "q3"]}, geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000), box(2000, 0, 3000, 1000)], crs=32643)
def _sites():
    g = gpd.GeoDataFrame({"site_id": ["a", "c"], "tier": ["A", "C"], "qualified": [True, False]},
                         geometry=gpd.points_from_xy([500, 1500], [500, 500]), crs=32643).to_crs(4326)
    g["lat"], g["lon"] = g.geometry.y, g.geometry.x
    return g

def test_three_outcomes(settings):
    r = evaluate_urban_grid(_sq(), _sites(), 0.4, settings).set_index("square_id")
    assert r.loc["q1", "result"] == "pass"
    assert r.loc["q2", "result"] == "unknown"
    assert r.loc["q3", "result"] == "fail_no_listed_station" and r.loc["q3", "confidence"] == "low"

def test_cap_levels(settings):
    assert [completeness_cap(x, settings) for x in (0.9, 0.6, 0.4, None)] == ["high", "medium", "low", "low"]

def test_rules_need_every_field(tmp_path):
    import pytest
    f = tmp_path / "r.yaml"; f.write_text("- {id: X}\n")
    with pytest.raises(ValueError): load_rules(f)
```

- [ ] **Step 3: Implement.**
- [ ] **Step 5: Commit** `feat: NormCheck rule registry and 1 km grid evaluation`

---

### Task 17 [CODE, L4, 1–4 Dec]: Verdict engine

**Files:** Create `evidence/verdict/__init__.py`, `evidence/verdict/engine.py`, `tests/test_verdict.py`

**Interfaces:**
- Consumes: the `verdict_inputs` contract; `completeness_cap`.
- Produces: `need_thresholds(inputs, settings) -> dict[tuple[str, int], tuple[float, float]]` ((class, year) → (low_kwh, high_kwh): the `need_low_quantile` and `need_high_quantile` of `kwh_p50` over covered cells with demand > 0); `decide(inputs, settings, completeness: float | None, thresholds: dict | None = None) -> DataFrame` (the `verdicts` contract without `stability`); `headline(verdicts) -> DataFrame[cell, year, verdict]`; `conflict_flag(verdict: str, rule_result: str) -> str | None`; `VERDICT_LABELS: dict[str, str]`.

Decision order per row (spec 7.8). `need` is `high` when `kwh_p50 >= high_kwh`, `low` when `kwh_p50 < low_kwh`, else `medium`.

1. `not_enough_evidence`: `in_coverage` is False or `kwh_p50` is NaN. Reason `no_demand_inputs`.
2. `verify_first`: `n_qualified_reach == 0` and `n_unverified_reach > 0` and `need != "low"`. Reason `unverified_supply_in_reach`.
3. `build`: `need == "high"` and `access < access_low` and not `site_in_cell` and not `other_class_site_in_cell`. Reasons `high_need|no_listed_supply_in_reach`.
4. `upgrade`: (`need` in high/medium and `access < access_low` and (`site_in_cell` or `other_class_site_in_cell`)) or `expected_use >= bands["moderate"]`. Reason `extend_existing_site` or `high_expected_use`.
5. `relocate`: `n_qualified_reach > 0` and `expected_use < bands["very_low"]` and some cell within `relocate_rings` (H3 `grid_disk`) has `build` for the same class and year. Reason `very_low_expected_use|build_cell_nearby`. Computed in a second pass over rows that would otherwise be `dont_build`.
6. `dont_build`: everything else. Reason `low_need`, `need_served`, or `need_below_build_threshold`.

Confidence starts `high`; becomes `medium` if `kwh_p90 ÷ kwh_p10 > spread_medium`, `low` if `> spread_low`; for `build` it is additionally capped by `completeness_cap`; for `upgrade`, `relocate` and a `dont_build` with reason `need_served` it is capped at `medium` when `any_unknown_state_reach` is True. A cap only lowers.

`conflict_flag`: `"Rule requires a station, demand does not justify one"` for (`dont_build`, `fail_no_listed_station`); `"Rule met, demand unmet"` for (`build`, `pass`); else `None`.
`headline`: per cell and year, the first present in the order `build`, `upgrade`, `verify_first`, `relocate`, `dont_build`, `not_enough_evidence`, over the must-have classes.
`VERDICT_LABELS`: `build` → "Build", `upgrade` → "Upgrade", `verify_first` → "Verify first", `relocate` → "Relocate (review)", `dont_build` → "Don't build", `not_enough_evidence` → "Not enough evidence".

- [ ] **Step 1: Write the failing test**

```python
import numpy as np, pandas as pd, h3

BASE = dict(charger_class="car", year=2026, in_coverage=True, kwh_p10=80.0, kwh_p50=100.0, kwh_p90=120.0,
            access=0.0, n_qualified_reach=0, n_unverified_reach=0, site_in_cell=False,
            other_class_site_in_cell=False, any_unknown_state_reach=False, expected_use=np.nan,
            new_charger_use=0.1, unreached_kwh=100.0, rule_result="fail_no_listed_station")
TH = {("car", 2026): (30.0, 90.0)}

def _run(settings, rows, completeness=0.9):
    c0 = h3.latlng_to_cell(18.51, 73.85, 8); ring = list(h3.grid_disk(c0, 1) - {c0})
    cells = [c0] + ring
    df = pd.DataFrame([{**BASE, **r, "cell": cells[i]} for i, r in enumerate(rows)])
    return decide(df, settings, completeness, thresholds=TH)

def test_each_verdict(settings):
    out = _run(settings, [
        {},                                                                    # build
        {"in_coverage": False},                                                # not enough evidence
        {"n_unverified_reach": 2},                                             # verify first
        {"other_class_site_in_cell": True},                                    # upgrade
        {"access": 40.0, "n_qualified_reach": 3, "expected_use": 0.01, "kwh_p50": 20.0},  # relocate (next to a build)
        {"kwh_p50": 20.0},                                                     # don't build
    ])
    assert list(out["verdict"]) == ["build", "not_enough_evidence", "verify_first", "upgrade", "relocate", "dont_build"]

def test_relocate_needs_a_build_neighbour(settings):
    out = _run(settings, [{"kwh_p50": 20.0}, {"access": 40.0, "n_qualified_reach": 3, "expected_use": 0.01, "kwh_p50": 20.0}])
    assert list(out["verdict"]) == ["dont_build", "dont_build"]

def test_build_confidence_capped_by_completeness(settings):
    assert _run(settings, [{}], completeness=0.9)["confidence"].iloc[0] == "high"
    assert _run(settings, [{}], completeness=0.4)["confidence"].iloc[0] == "low"
    assert _run(settings, [{}], completeness=None)["confidence"].iloc[0] == "low"

def test_conflicts_labels_and_no_station_identity(settings):
    assert conflict_flag("dont_build", "fail_no_listed_station").startswith("Rule requires")
    assert conflict_flag("build", "pass") == "Rule met, demand unmet"
    assert conflict_flag("build", "fail_no_listed_station") is None
    assert VERDICT_LABELS["relocate"] == "Relocate (review)"
    assert "site_id" not in _run(settings, [{}]).columns

def test_headline_takes_most_demanding():
    v = pd.DataFrame({"cell": ["x", "x"], "year": [2026, 2026], "charger_class": ["car", "low_power"], "verdict": ["dont_build", "upgrade"]})
    assert headline(v)["verdict"].iloc[0] == "upgrade"
```

- [ ] **Step 3: Implement.**
- [ ] **Step 5: Commit** `feat: verdict decision table with confidence and conflict flag`

---

### Task 18 [CODE, L4, 4–5 Dec]: Verdict stability and threshold flips

**Files:** Create `evidence/verdict/stability.py`, `tests/test_stability.py`

**Interfaces:**
- Consumes: `decide`, `need_thresholds`.
- Produces: `scale_inputs(inputs, scale: float) -> DataFrame` (demand scales by `scale`: `kwh_*` and `unreached_kwh` × scale, `expected_use` and `new_charger_use` × scale, `access` ÷ scale); `demand_scales(citywide_draws, n: int, seed: int) -> dict[tuple[str, int], np.ndarray]` (each draw ÷ the median, `n` draws sampled); `verdict_stability(inputs, scales, settings, completeness, thresholds) -> Series` (share of scales giving the same verdict as scale 1.0; thresholds stay fixed); `threshold_flips(inputs, settings, completeness, param: str, new_value: float) -> int` (cells whose verdict differs when `settings["verdict"][param]` or `settings["expected_use"]["bands"][param]` is set to `new_value`).

- [ ] **Step 1: Write the failing test**

```python
import numpy as np, pandas as pd, h3
from tests.test_verdict import BASE, TH

def _one(**kw): return pd.DataFrame([{**BASE, **kw, "cell": h3.latlng_to_cell(18.51, 73.85, 8)}])

def test_stable_when_scales_are_one(settings):
    s = verdict_stability(_one(), {("car", 2026): np.ones(10)}, settings, 0.9, TH)
    assert s.iloc[0] == 1.0

def test_partial_stability(settings):
    # p50=100 is 'high' (>= 90); scaling by 0.5 makes it 50 -> 'medium' -> not build
    s = verdict_stability(_one(), {("car", 2026): np.array([0.5, 1, 1, 1])}, settings, 0.9, TH)
    assert s.iloc[0] == 0.75

def test_flips(settings):
    df = _one()
    assert threshold_flips(df, settings, 0.9, "access_low", settings["verdict"]["access_low"]) == 0
    assert threshold_flips(df, settings, 0.9, "access_low", -1.0) == 1   # nothing counts as low access
```

- [ ] **Step 3: Implement.**
- [ ] **Step 5: Commit** `feat: verdict stability under demand uncertainty and threshold changes`

---

### Task 19 [CODE, L4 with L5, 5–8 Dec]: Candidate sites, score, indicative configuration

**Files:** Create `evidence/sites/__init__.py`, `evidence/sites/candidates.py`, `evidence/sites/score.py`, `tests/test_sites.py`

**Interfaces:**
- Produces: `load_candidates(fuel, parking, government: GeoDataFrame, resolution: int) -> DataFrame[candidate_id, kind, name, lat, lon, cell]` (`kind` is fuel/parking/government; polygons use their centroid); `criteria(cands, verdicts, verdict_inputs, roads: GeoDataFrame | None, substations: GeoDataFrame | None, settings, charger_class, year) -> DataFrame` (adds `unmet_demand`, `coverage_gap`, `road_access`, `policy_priority`, `readiness`, `cost_risk`, each 0–1 or NaN; keeps only candidates whose cell verdict is `build` or `upgrade`); `score_candidates(crit, weights: dict) -> DataFrame` (adds `score`, one `contrib_<name>` per criterion, and `missing`, a "|"-joined list); `rank_stability(crit, weights, perturbation: float, top_n: int) -> float`; `indicative_config(unreached_p10, unreached_p90, charger_class, settings) -> dict` with `kw_per_port`, `ports_min`, `ports_max`.

Criteria: `unmet_demand` = min-max of the cell's `unreached_kwh`; `coverage_gap` = 1.0 / 0.5 / 0.0 for rule result fail / unknown / pass; `road_access` = 1 − min-max distance to the nearest major road; `policy_priority` and `readiness` from the settings tables by `kind`; `cost_risk` = min-max distance to the nearest substation. A criterion whose input layer is `None` or empty is NaN for every candidate.

Score: weights of NaN criteria are dropped and the rest renormalised to sum to 1; `cost_risk` enters negatively; a NaN criterion contributes NaN (not 0) to its `contrib_` column and is named in `missing`.
`rank_stability`: for each weight, scale it by `1 ± perturbation`, renormalise, re-rank; return the smallest top-`top_n` overlap share with the base ranking.
`indicative_config`: `kw_per_port = standard_kw[class]`; `ports = ceil(unreached ÷ (kw_per_port × operating_hours × target_use))`, at least 1, for P10 and P90.

- [ ] **Step 1: Write the failing test**

```python
import numpy as np, pandas as pd

def _crit():
    return pd.DataFrame({"candidate_id": ["a", "b"], "unmet_demand": [1.0, 0.0], "coverage_gap": [1.0, 1.0],
                         "road_access": [0.5, 0.5], "policy_priority": [0.7, 1.0], "readiness": [1.0, 0.6],
                         "cost_risk": [np.nan, np.nan]})

def test_missing_factor_is_not_zero(settings):
    s = score_candidates(_crit(), settings["sites"]["weights"]).set_index("candidate_id")
    assert s.loc["a", "missing"] == "cost_risk" and np.isnan(s.loc["a", "contrib_cost_risk"])
    w = settings["sites"]["weights"]; tot = 1 - w["cost_risk"]
    expected = (w["unmet_demand"] * 1 + w["coverage_gap"] * 1 + w["road_access"] * 0.5 + w["policy_priority"] * 0.7 + w["readiness"] * 1) / tot
    assert abs(s.loc["a", "score"] - expected) < 1e-9 and s.loc["a", "score"] > s.loc["b", "score"]

def test_rank_stability_is_a_share(settings):
    v = rank_stability(_crit(), settings["sites"]["weights"], 0.2, 10)
    assert 0.0 <= v <= 1.0

def test_indicative_config(settings):
    c = indicative_config(81.0, 400.0, "car", settings)   # 60 kW * 18 h * 0.15 = 162 kWh per port
    assert c == {"kw_per_port": 60, "ports_min": 1, "ports_max": 3}
```

- [ ] **Step 3: Implement.**
- [ ] **Step 5: Commit** `feat: candidate sites, explainable score, indicative configuration`

---

### Task 20 [CODE, L4, 8–9 Dec]: Proposal screener

**Files:** Create `config/pm_edrive.yaml`, `evidence/sites/screener.py`, `tests/test_screener.py`

**Interfaces:**
- Consumes: `cell_of`, `use_band`, `conflict_flag`, `VERDICT_LABELS`.
- Produces: `screen_proposal(lat, lon, site_category: str, charger_class: str, year: int, verdicts, verdict_inputs, settings, categories: dict) -> dict` with keys `in_pilot` (bool), `cell`, `verdict`, `verdict_label`, `expected_use_band`, `new_charger_use`, `rule_result`, `conflict`, `category_note`, `estimate_label` (always `"modelled estimate"`).

`expected_use_band` is `use_band` applied to `new_charger_use`, the modelled use of one new standard charger at that cell. A point whose cell is not in `verdicts` returns `in_pilot=False` and `None` for every result key. `config/pm_edrive.yaml` maps `government`, `fuel`, `parking`, `other` to a note string, each starting `"PLACEHOLDER: confirm against the official guidelines (Task 25)"`. The note is information only.

- [ ] **Step 1: Write the failing test**

```python
import pandas as pd, h3

def test_inside_and_outside(settings):
    cell = h3.latlng_to_cell(18.51, 73.85, 8)
    v = pd.DataFrame([{"cell": cell, "charger_class": "car", "year": 2026, "verdict": "build", "conflict": None}])
    vi = pd.DataFrame([{"cell": cell, "charger_class": "car", "year": 2026, "new_charger_use": 0.08, "rule_result": "fail_no_listed_station"}])
    cats = {"government": "note g", "fuel": "note f", "parking": "note p", "other": "note o"}
    r = screen_proposal(18.51, 73.85, "fuel", "car", 2026, v, vi, settings, cats)
    assert r["in_pilot"] and r["verdict_label"] == "Build" and r["expected_use_band"] == "moderate"
    assert r["estimate_label"] == "modelled estimate" and r["category_note"] == "note f"
    out = screen_proposal(28.61, 77.21, "fuel", "car", 2026, v, vi, settings, cats)
    assert out["in_pilot"] is False and out["verdict"] is None
```

- [ ] **Step 3: Implement.**
- [ ] **Step 5: Commit** `feat: proposal screener`

---

### Task 21 [CODE, L1, 28 Nov – 2 Dec]: National layer

**Files:** Create `config/state_names.csv`, `evidence/national/__init__.py`, `evidence/national/states.py`, `tests/test_national.py`

**Interfaces:**
- Produces: `canonical_state(names: Series, aliases: DataFrame[alias, canonical]) -> Series` (raises `ValueError` listing every unmatched name); `state_indicator(stations: DataFrame[state, stations, as_of], evs: DataFrame[state, ev_registered, as_of], aliases) -> DataFrame[state, stations, ev_registered, ev_per_station, stations_as_of, ev_as_of]` (`ev_per_station` is NaN when `stations` is 0 or missing); `national_points(records, settings) -> DataFrame[site_id, lat, lon, n_sources]` (valid coordinates, de-duplicated with Task 6, no tiers); `count_by_area(points, areas: GeoDataFrame, name_col: str) -> Series`; `district_indicator(points, districts, rto_evs: DataFrame[rto_code, ev_registered], rto_district: DataFrame[rto_code, district]) -> DataFrame[district, open_data_stations, ev_registered, ev_per_station]`; `official_vs_open(state_ind, open_counts: Series) -> DataFrame[state, stations, open_data_stations, ratio]`.

- [ ] **Step 1: Write the failing test**

```python
import numpy as np, pandas as pd, pytest

AL = pd.DataFrame({"alias": ["Maharashtra", "MAHARASHTRA", "Goa"], "canonical": ["Maharashtra", "Maharashtra", "Goa"]})

def test_zero_stations_is_missing_not_infinite():
    st = pd.DataFrame({"state": ["MAHARASHTRA", "Goa"], "stations": [100, 0], "as_of": ["2026-07-01"] * 2})
    ev = pd.DataFrame({"state": ["Maharashtra", "Goa"], "ev_registered": [50000, 900], "as_of": ["2026-10-31"] * 2})
    out = state_indicator(st, ev, AL).set_index("state")
    assert out.loc["Maharashtra", "ev_per_station"] == 500
    assert np.isnan(out.loc["Goa", "ev_per_station"])
    assert out.loc["Goa", "stations_as_of"] == "2026-07-01" and out.loc["Goa", "ev_as_of"] == "2026-10-31"

def test_unmatched_state_is_named():
    with pytest.raises(ValueError, match="Atlantis"):
        canonical_state(pd.Series(["Atlantis"]), AL)
```

- [ ] **Step 3: Implement.** `config/state_names.csv` covers every spelling found in the three real files (Task 3); `config/mh_rto_district.csv` is filled by L1 for Maharashtra RTOs.
- [ ] **Step 5: Commit** `feat: national state indicator and open-data points`

---

### Task 22 [CODE, L1 with all lanes, 2–6 Dec]: Pipeline and gate report

**Files:** Create `evidence/pipeline.py`, `evidence/gate.py`, `tests/test_pipeline.py`

**Interfaces:**
- Consumes: every function above.
- Produces: `run(settings: dict, raw_root="data/raw", out_root="data/processed", fixtures: dict | None = None) -> dict` (returns the measured numbers written to `metrics.json`); CLI `python -m evidence.pipeline`; `gate_report(out_root="data/processed", labels="data/labels/pairs.csv") -> dict` with booleans `register_tiered`, `pairs_labelled_150`, `demand_baseline_runs`, `passed`; CLI `python -m evidence.gate` printing each line and `GATE: PASS` or `GATE: FAIL`.

Files written to `out_root`: `sites.parquet`, `cells.geojson`, `squares.geojson`, `demand_cells.parquet`, `citywide_draws.parquet`, `verdict_inputs.parquet`, `verdicts.parquet`, `headline.parquet`, `candidates.parquet`, `national_states.parquet`, `national_points.parquet`, `mh_districts.parquet`, `boundary.geojson`, `major_roads.geojson`, `sources.csv` (a copy of the manifest), `assumptions.json` (settings plus parameters with their `is_placeholder` flags), `metrics.json`.

`metrics.json` keys: `tier_shares`, `coord_valid_rate`, `record_age_days_median`, `completeness` (the `capture_recapture` dict), `matching` (or `null` before Task 9), `backtest` (per segment), `sensitivity_top3`, `gini` (per class and year), `citywide_use_2026` (per class), `implied_public_share` (per class), `verdict_counts`, `stability_mean`, `flips` (per threshold, one step up and down), `rank_stability`, `normcheck_agreement` (or `null`), `n_synthetic_records`.

`run` refuses to start (`RuntimeError`) if `verify_manifest` reports problems, unless `fixtures` is given. With `fixtures` (a dict of in-memory frames from `conftest.py`) it skips file reading, so the whole chain is testable. `verdict_inputs` are built for each must-have class and each year: 2026 uses the active fleet as of the latest registration month; 2030 uses that fleet plus `forecast_registrations` to December 2030 with the same scrappage.

- [ ] **Step 1: Write the failing test**

```python
import json

def test_end_to_end_on_fixture_city(tmp_path, settings, fixture_bundle):
    m = run(settings, out_root=tmp_path, fixtures=fixture_bundle)
    for f in ("sites.parquet", "verdicts.parquet", "headline.parquet", "squares.geojson", "metrics.json", "assumptions.json"):
        assert (tmp_path / f).exists()
    assert set(m["verdict_counts"]) <= {"build", "upgrade", "verify_first", "relocate", "dont_build", "not_enough_evidence"}
    assert m["n_synthetic_records"] > 0           # the fixture city is synthetic and must say so
    assert json.loads((tmp_path / "metrics.json").read_text())["completeness"]["register_size"] >= 1

def test_gate_fails_without_labels(tmp_path, settings, fixture_bundle):
    run(settings, out_root=tmp_path, fixtures=fixture_bundle)
    g = gate_report(out_root=tmp_path, labels=tmp_path / "missing.csv")
    assert g["register_tiered"] and not g["pairs_labelled_150"] and not g["passed"]
```

Add a `fixture_bundle` fixture to `conftest.py`: `tiny_boundary`, `tiny_records`, a 36-month synthetic `registrations` frame for one RTO and three segments, a uniform population Series over `tiny_cells`, and empty candidate, road and substation layers.

- [ ] **Step 3: Implement.**
- [ ] **Step 4b: Run on real data.** `python -m evidence.pipeline`, then `python -m evidence.gate`. **30 Nov gate:** expected `GATE: PASS`. On `GATE: FAIL`, tell the team and apply the fallback in spec section 13.
- [ ] **Step 5: Commit** `feat: end-to-end pipeline and gate report`

---

### Task 23 [CODE, L5, 28 Nov – 6 Dec]: Dashboard core: Pune map and cell card

**Files:** Create `app/lib.py`, `app/pages/1_Pune_Map.py`, `evidence/brief.py`, `evidence/templates/brief.html.j2`, `tests/test_app_pune.py`, `tests/test_brief.py`

**Interfaces:**
- Consumes: files in `data/processed/` (Task 22); `decide`, `need_thresholds`, `headline`, `threshold_flips`, `VERDICT_LABELS`, `use_band`, `indicative_config`, `score_candidates`.
- Produces: `app.lib.load(name: str, root: str | None = None)` (cached reader; `root` defaults to env `EVIDENCE_PROCESSED` or `data/processed`); `app.lib.VERDICT_COLOURS: dict[str, list[int]]`; `app.lib.synthetic_banner(metrics)` (shows a warning when `n_synthetic_records > 0`); `render_brief(cell: str, year: int, verdict_rows, input_rows, candidates, metrics, settings) -> str` (self-contained HTML).

Page behaviour:
- Sidebar: charger class selector (default `car`), year selector (2026 / 2030), layer toggles (verdict, demand, chargers by tier, rule check), and sliders for `need_high_quantile`, `access_low` and the `very_low` use band. Moving a slider re-runs `decide` on `verdict_inputs` in memory and shows "N of M cells change verdict".
- Map: `pydeck.Deck(map_style=None)` with an `H3HexagonLayer` coloured by verdict, plus `GeoJsonLayer`s for the boundary and major roads so the map is readable with no basemap.
- Cell card (on selection): headline verdict, each class verdict, confidence, stability, need (P10–P50–P90), supply in reach by tier, expected-use band followed by the words "modelled estimate", rule result worded "No listed station" for `fail_no_listed_station`, conflict flag, unknowns, next action, ranked candidates with their contributions, and a download button for the brief.

- [ ] **Step 1: Write the failing test**

```python
import re, pathlib
from streamlit.testing.v1 import AppTest

def test_pune_page_renders_from_local_files(processed_fixture_dir, monkeypatch):
    monkeypatch.setenv("EVIDENCE_PROCESSED", str(processed_fixture_dir))
    at = AppTest.from_file("app/pages/1_Pune_Map.py", default_timeout=60).run()
    assert not at.exception
    assert any("synthetic" in w.value.lower() for w in at.warning)

def test_no_external_urls_or_forbidden_wording():
    text = "".join(p.read_text() for p in list(pathlib.Path("app").rglob("*.py")) + list(pathlib.Path("evidence/templates").glob("*")))
    assert not re.search(r"https?://", text)
    assert "no charger" not in text.lower()
    assert "map_style=None" in pathlib.Path("app/pages/1_Pune_Map.py").read_text()

def test_brief_is_self_contained_and_labelled(brief_fixture):
    html = render_brief(**brief_fixture)
    assert "modelled estimate" in html
    assert "Build" in html
    assert not re.search(r"https?://", html) and "no charger" not in html.lower()
```

Add `processed_fixture_dir` (runs `run(..., fixtures=fixture_bundle)` into a temp folder) and `brief_fixture` (keyword arguments for `render_brief` describing one cell whose headline verdict is `build`) to `conftest.py`.

When `settings["features"]["expected_use"]` is False, the page hides the expected-use band and the "use" slider (the Task 26 fallback).

- [ ] **Step 3: Implement.**
- [ ] **Step 4b: Offline check.** Turn the laptop's network off, run `streamlit run app/Home.py`, open the Pune page, move each slider, select a cell, download a brief. Expected: everything works; no missing map, icon or font.
- [ ] **Step 5: Commit** `feat: Pune verdict map, cell card and decision brief`

---

### Task 24 [CODE, L5, 6–10 Dec]: India overview, Evidence page, Screener page

**Files:** Create `app/Home.py`, `app/pages/2_Evidence.py`, `app/pages/3_Screener.py`, `tests/test_app_pages.py`

**Interfaces:**
- Consumes: `app.lib`, `screen_proposal`, `national_states.parquet`, `national_points.parquet`, `mh_districts.parquet`, `metrics.json`, `assumptions.json`, `sources.csv`, `config/rules.yaml`, `config/pm_edrive.yaml`.

Page behaviour:
- **Home (India overview):** states shaded by `ev_per_station` with both `as_of` dates in the caption and the words "official station counts"; states with NaN drawn in grey as "no listed stations"; open-data points as a separate layer captioned "open-data listings, not a census"; a table of official versus open-data counts per state; a Maharashtra district view.
- **Evidence:** the source table; tier shares; completeness with the words "upper bound"; matching precision and recall with `n_scored` and `n_disagreed`; backtest per segment against the naive baseline; top sensitivity drivers; Gini; city-wide expected use next to the published range, with the implied public-charging share; verdict stability and threshold flips; rank stability; NormCheck audit agreement; every default from `assumptions.json`; every parameter and rule marked placeholder or unverified shown in a highlighted list. A metric that is `null` is shown as "not measured" with the reason.
- **Screener:** inputs for latitude, longitude, site category, charger class and year; output from `screen_proposal`; a point outside the pilot shows "Outside pilot coverage".

- [ ] **Step 1: Write the failing test**

```python
import pytest
from streamlit.testing.v1 import AppTest

@pytest.mark.parametrize("page", ["app/Home.py", "app/pages/2_Evidence.py", "app/pages/3_Screener.py"])
def test_pages_render(page, processed_fixture_dir, monkeypatch):
    monkeypatch.setenv("EVIDENCE_PROCESSED", str(processed_fixture_dir))
    at = AppTest.from_file(page, default_timeout=60).run()
    assert not at.exception

def test_evidence_page_shows_unmeasured_and_placeholders(processed_fixture_dir, monkeypatch):
    monkeypatch.setenv("EVIDENCE_PROCESSED", str(processed_fixture_dir))
    at = AppTest.from_file("app/pages/2_Evidence.py", default_timeout=60).run()
    text = " ".join(m.value for m in at.markdown).lower()
    assert "not measured" in text        # matching accuracy is null on the fixture city
    assert "placeholder" in text and "upper bound" in text
```

- [ ] **Step 3: Implement.** Extend `test_no_external_urls_or_forbidden_wording` (Task 23) to cover the new files; it already globs `app/`.
- [ ] **Step 4b: Offline check** as in Task 23, for all three pages.
- [ ] **Step 5: Commit** `feat: India overview, evidence page and screener page`

---

### Task 25 [HUMAN, L3 + L4, due 2 Dec]: Parameters, rules and policy text

- [ ] For every row of `config/parameters.yaml`, replace the placeholder with a range taken from a citable source, set `source` to the citation and `is_placeholder: false`. Leave `is_placeholder: true` on any value that stays a team assumption; the Evidence page will show it.
- [ ] Read the official MoP 2024 guidelines and amendment. Fill `clause`, `effective_date` and exact `requirement` wording for `MOP-2024-URBAN-GRID` in `config/rules.yaml`; set `verified: true` only after reading the notification itself.
- [ ] Read the official PM E-DRIVE operational guidelines. Fill `config/pm_edrive.yaml` notes, and confirm or correct `low_power_max_kw` and `standard_kw` in `config/defaults.yaml`.
- [ ] Confirm against a primary source, or delete from all materials, each news figure in spec section 1.
- [ ] Re-run `python -m evidence.pipeline`; commit the config changes with message `data: cited parameters and verified rule text`.

---

### Task 26 [HUMAN, L4, due 4–8 Dec]: Expected-use checkpoint and NormCheck audit

- [ ] **4 Dec checkpoint.** Open `metrics.json`: compare `citywide_use_2026` with the published range. Decide as a team: keep expected use and Relocate, or apply the spec section 13 fallback. Write the decision and the numbers in `docs/decisions/2026-12-04-expected-use.md`. Do not change any parameter to move the number.
- [ ] If falling back: set `verdict.relocate_rings: 0` and hide the expected-use band and the Screener page behind a setting `features.expected_use: false`; re-run the tests.
- [ ] **NormCheck audit.** Draw 30 squares at random (seed recorded), inspect each against the register and a map by hand, record `square_id`, `manual_result` in `data/labels/normcheck_audit.csv`. Re-run the pipeline so `normcheck_agreement` is filled.

---

### Task 27 [HUMAN, L5 + leader, 7–15 Dec]: Documents, demo and rehearsal

- [ ] Ask in the portal's Doubts section: the length of the finale slot, and whether the video or the methodology document must be uploaded before 16 Dec.
- [ ] `docs/methodology.md`: spec section 7 rewritten as method, every number from `metrics.json`, every limitation, the full source table with licences, and the placeholder list. A number that was not measured is stated as not measured.
- [ ] Slides: problem; the Pune question; live demo; measured numbers; "Round 1 roadmap → what we built → what changed and why" (spec section 14); scalability roadmap (spec section 12); disclosure of every AI tool, library, dataset and framework.
- [ ] Demo script of about five minutes that still works cut to three: India overview → Pune map → one Build cell → one Relocate (review) or Don't build cell with a conflict flag → move a threshold → Evidence page → export a brief.
- [ ] **12 Dec freeze:** tag the commit `finale`. Only fixes after this.
- [ ] Record the Pune walkthrough video from the frozen build.
- [ ] Full rehearsal on the presentation laptop with the network off, from a cold start, twice. Copy the repository and `data/processed/` to a second laptop and a USB drive.
- [ ] Stretch goals, only if everything above is done: `heavy` class; highway spacing comparison (spec 7.7); road-network distance.

---

## Self-review notes

- **Spec coverage:** 7.1 → Tasks 4, 21. 7.2 → Tasks 2, 3. 7.3 → Tasks 5–9. 7.4 → Tasks 10–13, 25. 7.5 → Task 14. 7.6 → Tasks 15, 22, 26. 7.7 → Tasks 16, 25, 26. 7.8 → Tasks 17, 18. 7.9 → Tasks 19, 20. 7.10 → Task 21. 7.11 → Tasks 23, 24. Section 11 numbers → `metrics.json` in Task 22 plus Tasks 9 and 26. Section 12 deliverables → Tasks 23, 24, 27. Section 13 gates → Tasks 3, 22, 26, 27.
- **Deliberately not in the plan:** the spec's non-goals, and the stretch goals beyond the last line of Task 27.
- **Known soft spot:** `streamlit.testing.v1.AppTest` proves a page runs without an exception, not that the map draws. The offline checks in Tasks 23, 24 and 27 cover that by hand.
