"""End-to-end pipeline: raw snapshots -> every file the dashboard reads in data/processed/.

    python -m evidence.pipeline [--raw-root data/raw] [--out-root data/processed] [--settings config/defaults.yaml]

Real-data layout (plan Task 3). Each source lives under ``data/raw/<source>/<YYYY-MM-DD>/``; a file may also
sit directly in ``data/raw/<source>/``. Each named file is read from the newest dated folder
that holds it (the source folder itself counts as the oldest), so a layer re-exported on a later
day does not hide the others; a wildcard (``*.json``) is read from the newest folder with any
match. ``metrics.json`` lists the file used for each input (``input_files``). Every file must be
registered in ``data/manifest.csv``, otherwise ``run`` refuses to start.

- ``ocm/<date>/*.json``: Open Charge Map POI lists (required unless OSM is present).
- ``osm/<date>/charging_station.geojson`` (required unless OCM is present). Export it with
  ``osmium export --add-unique-id=type_id -a type,id,timestamp`` so each feature has an id and
  its last-edit time (``@timestamp``); a file without an id column is refused. Optional
  ``fuel.geojson``, ``parking.geojson``, ``government.geojson``,
  ``substation.geojson``, ``major_roads.geojson``.
- ``bee/<date>/*.csv``: BEE list (``normalise_bee`` is not implemented; see Task 5).
- ``boundaries/<date>/pmc.geojson`` and ``pcmc.geojson`` (required; their union is the
  pilot boundary); optional ``india_states.geojson`` with a ``state`` column and
  ``maharashtra_districts.geojson`` with a ``district`` column.
- ``population/<date>/*.tif``: gridded population raster (required). A raster coarser than
  the H3 cells is split evenly into sub-pixels before the zonal sum (see ``population_per_cell``).
- ``vahan/<date>/registrations.csv`` in the ``registrations`` contract (required);
  optional ``state_ev_registrations.csv`` (state, ev_registered, as_of) and
  ``mh_rto_ev_registrations.csv`` (rto_code, ev_registered, as_of).
- ``national/<date>/state_station_counts.csv`` (state, stations, as_of, source_ref), optional.

Hand labels are read from ``data/labels/pairs.csv`` and ``data/labels/normcheck_audit.csv``
when present (the folder beside ``raw_root``).

With ``fixtures`` (in-memory frames, see ``tests/conftest.py``) nothing is read from
``data/raw`` or ``data/labels`` and the manifest is not checked. Optional fixture keys
``pairs_labels`` and ``normcheck_audit`` stand in for the label files.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
from datetime import date, datetime
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from evidence.config import load_connectors, load_settings
from evidence.gap.accessibility import accessibility, distance_matrix, site_supply_kwh, weighted_gini
from evidence.gap.expected_use import (
    cell_expected_use, citywide_use, implied_public_share, new_charger_use, unmet_demand,
)
from evidence.geo import cells_for_boundary, square_grid
from evidence.national.states import (
    canonical_state, count_by_area, district_indicator, national_points, official_vs_open, state_indicator,
)
from evidence.normcheck.registry import load_rules
from evidence.normcheck.urban_grid import audit_agreement, evaluate_urban_grid, inherit_to_cells
from evidence.provenance import COLUMNS as MANIFEST_COLUMNS
from evidence.provenance import verify_manifest
from evidence.sites.candidates import criteria, load_candidates
from evidence.sites.score import rank_stability, score_candidates
from evidence.sites.screener import load_categories
from evidence.truecount.completeness import register_completeness
from evidence.truecount.dedup import candidate_pairs, cluster_sites, match_pairs
from evidence.truecount.metrics import matching_metrics
from evidence.truecount.normalise import (
    attributable_to_area, combine, normalise_bee, normalise_ocm, normalise_osm, validate_coords,
)
from evidence.truecount.tiers import SITE_COLUMNS, build_sites
from evidence.verdict.engine import decide, headline, need_thresholds
from evidence.verdict.stability import demand_scales, threshold_flips, verdict_stability
from evidence.wattneed.allocate import allocate, cell_weights, population_per_cell
from evidence.wattneed.energy import load_parameters, sensitivity, simulate_daily_kwh, summarise, to_class_draws
from evidence.wattneed.fleet import active_fleet, validate_registrations
from evidence.wattneed.forecast import backtest, forecast_registrations

_ROOT = Path(__file__).resolve().parent.parent
_TIERS = ["A", "B", "C", "D"]
_FLIP_PARAMS = ["need_high_quantile", "need_low_quantile", "access_low", "very_low", "moderate"]
_VERDICT_COLUMNS = ["cell", "charger_class", "year", "verdict", "reasons", "confidence", "stability", "conflict"]
_STATE_COLUMNS = ["state", "stations", "ev_registered", "ev_per_station", "stations_as_of", "ev_as_of",
                  "open_data_stations", "ratio"]
_DISTRICT_COLUMNS = ["district", "stations", "open_data_stations", "ratio", "ev_registered", "ev_per_station"]
_PAIR_FIELDS = ["name", "operator", "lat", "lon", "power_kw"]


# --- reading real data ------------------------------------------------------------

def _source_dirs(raw_root: Path, source: str) -> list[Path]:
    """Dated folders of a source, newest first, then the source folder itself."""
    base = raw_root / source
    if not base.exists():
        return []
    dated = sorted((p for p in base.glob("????-??-??") if p.is_dir()), reverse=True)
    return dated + [base]


def _find(raw_root: Path, source: str, pattern: str) -> list[Path]:
    """Files for `pattern`: a plain name from the newest folder that holds it; a wildcard from the
    newest folder with any match (one snapshot, never mixed across dates)."""
    for d in _source_dirs(raw_root, source):
        found = sorted(p for p in d.glob(pattern) if p.is_file())
        if found:
            return found
    return []


def _optional(raw_root: Path, source: str, name: str) -> Path | None:
    found = _find(raw_root, source, name)
    return found[0] if found else None


def _required(raw_root: Path, source: str, pattern: str) -> list[Path]:
    found = _find(raw_root, source, pattern)
    if not found:
        raise FileNotFoundError(f"no {pattern} under {raw_root / source} (see plan Task 3)")
    return found


def _snapshot_ids(manifest: Path) -> dict[Path, str]:
    if not manifest.exists():
        return {}
    base = manifest.resolve().parent
    with manifest.open(newline="", encoding="utf-8") as fh:
        return {(base / r["path"]).resolve(): r["snapshot_id"] for r in csv.DictReader(fh)}


def _read_geo(path: Path | None):
    return None if path is None else gpd.read_file(path)


def _load_raw(raw_root: Path) -> dict:
    """The same keys as the test fixture bundle, read from data/raw (plus optional national inputs)."""
    sid = _snapshot_ids(raw_root.parent / "manifest.csv")

    def snap(p: Path) -> str:
        return sid.get(p.resolve(), "unregistered")

    frames = []
    for p in _find(raw_root, "ocm", "*.json"):
        with p.open(encoding="utf-8") as fh:
            frames.append(normalise_ocm(json.load(fh), snap(p)))
    osm_chargers = _optional(raw_root, "osm", "charging_station.geojson")
    if osm_chargers is not None:
        frames.append(normalise_osm(gpd.read_file(osm_chargers), snap(osm_chargers)))
    for p in _find(raw_root, "bee", "*.csv"):
        if p.name == "bee_pcs_locations.csv":
            continue  # station locations for the district layer only; not records for the supply register
        frames.append(normalise_bee(pd.read_csv(p), snap(p)))
    if not frames:
        raise FileNotFoundError(f"no charger records under {raw_root} (ocm/*.json or osm/charging_station.geojson)")

    bounds = [gpd.read_file(_required(raw_root, "boundaries", name)[0]).to_crs("EPSG:4326")
              for name in ("pmc.geojson", "pcmc.geojson")]
    boundary = shapely.union_all([g.geometry.union_all() for g in bounds])

    def table(source: str, name: str, **kw):
        p = _optional(raw_root, source, name)
        return None if p is None else pd.read_csv(p, **kw)

    raw_parent = raw_root.resolve().parent

    def rel(p) -> str:
        p = Path(p).resolve()
        return str(p.relative_to(raw_parent)) if p.is_relative_to(raw_parent) else str(p)

    used = {
        "ocm": [rel(p) for p in _find(raw_root, "ocm", "*.json")],
        "osm_chargers": rel(osm_chargers) if osm_chargers is not None else None,
        "bee": [rel(p) for p in _find(raw_root, "bee", "*.csv") if p.name != "bee_pcs_locations.csv"],
        "boundaries": [rel(_required(raw_root, "boundaries", n)[0]) for n in ("pmc.geojson", "pcmc.geojson")],
        "registrations": rel(_required(raw_root, "vahan", "registrations.csv")[0]),
        "population": rel(_required(raw_root, "population", "*.tif")[0]),
    }
    for source, name in (("osm", "fuel.geojson"), ("osm", "parking.geojson"), ("osm", "government.geojson"),
                         ("osm", "major_roads.geojson"), ("osm", "substation.geojson"),
                         ("national", "state_station_counts.csv"), ("vahan", "state_ev_registrations.csv"),
                         ("vahan", "mh_rto_ev_registrations.csv"), ("boundaries", "india_states.geojson"),
                         ("boundaries", "maharashtra_districts.geojson")):
        p = _optional(raw_root, source, name)
        used[f"{source}/{name}"] = rel(p) if p is not None else None

    return {
        "input_files": used,
        "boundary": boundary,
        "records": combine(*frames),
        "registrations": pd.read_csv(_required(raw_root, "vahan", "registrations.csv")[0],
                                     dtype={"month": str, "rto_code": str}),
        "population_raster": _required(raw_root, "population", "*.tif")[0],
        "candidates": {k: _read_geo(_optional(raw_root, "osm", f"{k}.geojson"))
                       for k in ("fuel", "parking", "government")},
        "roads": _read_geo(_optional(raw_root, "osm", "major_roads.geojson")),
        "substations": _read_geo(_optional(raw_root, "osm", "substation.geojson")),
        "state_stations": table("national", "state_station_counts.csv"),
        "state_evs": table("vahan", "state_ev_registrations.csv"),
        "mh_rto_evs": table("vahan", "mh_rto_ev_registrations.csv", dtype={"rto_code": str}),
        # BEE public charging station list, one row per station location (scripts/prepare_bee.py)
        "bee_locations": table("bee", "bee_pcs_locations.csv"),
        "india_states": _read_geo(_optional(raw_root, "boundaries", "india_states.geojson")),
        "mh_district_bounds": _read_geo(_optional(raw_root, "boundaries", "maharashtra_districts.geojson")),
    }


def _read_labels(labels_dir: Path) -> dict:
    out = {}
    for key, name in (("pairs_labels", "pairs.csv"), ("normcheck_audit", "normcheck_audit.csv")):
        p = labels_dir / name
        if p.exists():
            out[key] = pd.read_csv(p)
    return out


# --- JSON and file helpers --------------------------------------------------------

def _clean(value):
    """JSON-safe copy: NaN/inf -> None, numpy scalars -> Python, dates -> ISO strings."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    if value is not None and not isinstance(value, (str, int)) and pd.isna(value):
        return None
    return value


def _write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(_clean(obj), indent=2, allow_nan=False), encoding="utf-8")


def _write_geojson(path: Path, gdf, keep: tuple[str, ...] = ()) -> None:
    if gdf is None or len(gdf) == 0:
        path.write_text(json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")
        return
    g = gdf.to_crs("EPSG:4326") if gdf.crs is not None else gdf.set_crs("EPSG:4326")
    cols = [c for c in keep if c in g.columns]
    path.write_text(g[cols + [g.geometry.name]].to_json(), encoding="utf-8")


def _write_table(path: Path, df: pd.DataFrame) -> None:
    if isinstance(df, gpd.GeoDataFrame):
        df.to_parquet(path, index=False)
    else:
        pd.DataFrame(df).to_parquet(path, index=False)


# --- pipeline stages --------------------------------------------------------------

def _flag(s: pd.Series) -> pd.Series:
    """Boolean column with missing values read as False (missing is never confirmed)."""
    return s.astype("boolean").fillna(False).astype(bool)


def _pilot_area(boundary, settings):
    """Pilot boundary buffered by the largest must-have catchment, so border supply serves border cells."""
    km = max(settings["gap"]["catchment_km"][c] for c in settings["classes"]["must_have"])
    s = gpd.GeoSeries([boundary], crs="EPSG:4326").to_crs(epsg=settings["pilot"]["utm_epsg"])
    return s.buffer(km * 1000.0).to_crs("EPSG:4326").iloc[0]


def _pairs_table(pairs: pd.DataFrame, records: pd.DataFrame) -> pd.DataFrame:
    """Candidate pairs with both records' fields (for scripts/make_label_sheet.py)."""
    info = records.set_index(records["record_id"].astype(str))[_PAIR_FIELDS]
    out = pairs.copy()
    for side in ("a", "b"):
        part = info.reindex(out[f"record_id_{side}"].astype(str).to_numpy())
        for f in _PAIR_FIELDS:
            out[f"{f}_{side}"] = part[f].to_numpy()
    return out


def _monthly(reg: pd.DataFrame, segment: str) -> pd.Series:
    s = reg[reg["segment"] == segment].groupby("month")["registrations"].sum()
    s.index = pd.PeriodIndex(s.index, freq="M")
    full = pd.period_range(s.index.min(), s.index.max(), freq="M")
    return s.reindex(full, fill_value=0.0).astype(float)


def _fleets(reg: pd.DataFrame, years: list[int], scrappage: float, min_history: int) -> dict[int, dict]:
    """Active fleet per year: the first year as of the latest month; later years add the forecast to December."""
    latest = reg["month"].max()
    fleets = {years[0]: active_fleet(reg, latest, scrappage).to_dict()}
    for year in years[1:]:
        end = f"{year}-12"
        horizon = (pd.Period(end, freq="M") - pd.Period(latest, freq="M")).n
        parts = [reg[["month", "segment", "registrations"]]]
        if horizon > 0:
            for seg in sorted(reg["segment"].unique()):
                f = forecast_registrations(_monthly(reg, seg), horizon, min_history)
                parts.append(pd.DataFrame({"month": f.index.strftime("%Y-%m"), "segment": seg,
                                           "registrations": f.to_numpy()}))
        ext = pd.concat(parts, ignore_index=True)
        fleets[year] = active_fleet(ext, end, scrappage).to_dict()
    return fleets


def _verdict_inputs(cells, demand_cells, sites, rule, settings) -> pd.DataFrame:
    gap = settings["gap"]
    det = gap["detour_factor"]
    use_on = bool(settings["features"]["expected_use"])
    located = sites[sites["lat"].notna() & sites["lon"].notna()]
    is_qualified = _flag(located["qualified"])  # an unknown qualification is not qualified supply
    qualified = located[is_qualified]
    unverified = located[~is_qualified]
    centres = cells[["cell", "lat", "lon"]]
    frames = []
    for (cls, year), dem in demand_cells.groupby(["charger_class", "year"], sort=False):
        dem = dem.merge(centres, on="cell", how="left").reset_index(drop=True)
        own = qualified[qualified["charger_class"] == cls].reset_index(drop=True)
        others = qualified[qualified["charger_class"] != cls]
        d0 = gap["catchment_km"][cls]
        reach = distance_matrix(dem, own, det) <= d0
        unv_reach = distance_matrix(dem, unverified, det) <= d0
        out = dem[["cell", "charger_class", "year", "in_coverage", "kwh_p10", "kwh_p50", "kwh_p90"]].copy()
        out["access"] = accessibility(dem, own, d0, det).to_numpy()
        out["n_qualified_reach"] = reach.sum(axis=1).astype(int)
        out["n_unverified_reach"] = unv_reach.sum(axis=1).astype(int)
        out["site_in_cell"] = dem["cell"].isin(set(own["cell"])).to_numpy()
        out["other_class_site_in_cell"] = dem["cell"].isin(set(others["cell"])).to_numpy()
        out["any_unknown_state_reach"] = (reach & (own["state"] == "unknown").to_numpy()[None, :]).any(axis=1)
        if use_on:
            out["expected_use"] = cell_expected_use(dem, own, d0, det).to_numpy()
            kw = settings["expected_use"]["standard_kw"][cls]
            out["new_charger_use"] = [new_charger_use(dem, own, row, kw, settings, d0)
                                      for _, row in dem.iterrows()]
        else:
            out["expected_use"] = np.nan
            out["new_charger_use"] = np.nan
        # Demand that no site in reach can take, limited by each site's daily supply.
        out["unreached_kwh"] = unmet_demand(dem, own, d0, det).to_numpy()
        out["rule_result"] = dem["cell"].map(rule).fillna("unknown").to_numpy()
        out["n_tier_a_reach"] = (reach & (own["tier"] == "A").to_numpy()[None, :]).sum(axis=1).astype(int)
        # Extra columns after the contract: a listed but unverified record in the cell (Tier C,
        # planned, under construction or not operational), and qualified sites in reach whose
        # capacity is a default or rests on an assumed port count.
        out["unverified_site_in_cell"] = dem["cell"].isin(set(unverified["cell"])).to_numpy()
        assumed = _flag(own["capacity_assumed"]).to_numpy()
        out["n_assumed_capacity_reach"] = (reach & assumed[None, :]).sum(axis=1).astype(int)
        frames.append(out)
    vi = pd.concat(frames, ignore_index=True)
    vi["year"] = vi["year"].astype(int)
    return vi


def _candidates(inputs, verdicts, vi, settings) -> tuple[pd.DataFrame, float | None]:
    c = inputs.get("candidates") or {}
    cands = load_candidates(c.get("fuel"), c.get("parking"), c.get("government"),
                            settings["pilot"]["h3_resolution"])
    cfg = settings["sites"]
    frames, stabilities = [], []
    for cls in settings["classes"]["must_have"]:
        for year in settings["pilot"]["years"]:
            crit = criteria(cands, verdicts, vi, inputs.get("roads"), inputs.get("substations"), settings, cls, year)
            scored = score_candidates(crit, cfg["weights"])
            scored["charger_class"] = cls
            scored["year"] = year
            frames.append(scored)
            if len(crit):
                stabilities.append(rank_stability(crit, cfg["weights"], cfg["rank_perturbation"], cfg["top_n"]))
    nonempty = [f for f in frames if len(f)]
    table = pd.concat(nonempty, ignore_index=True) if nonempty else frames[0]
    stabilities = [s for s in stabilities if not pd.isna(s)]
    return table, (min(stabilities) if stabilities else None)


def _national(inputs, records, settings):
    points = national_points(records, settings)
    states = pd.DataFrame({c: pd.Series(dtype=object) for c in _STATE_COLUMNS})
    if inputs.get("state_stations") is not None and inputs.get("state_evs") is not None:
        aliases = pd.read_csv(_ROOT / "config" / "state_names.csv")
        ind = state_indicator(inputs["state_stations"], inputs["state_evs"], aliases)
        bounds = inputs.get("india_states")
        if bounds is not None and len(bounds):
            bounds = bounds.assign(state=canonical_state(bounds["state"], aliases).to_numpy())
            ovo = official_vs_open(ind, count_by_area(points, bounds, "state"))
            ind = ind.merge(ovo[["state", "open_data_stations", "ratio"]], on="state", how="left")
            geo = bounds[["state", "geometry"]].to_crs("EPSG:4326").dissolve(by="state").reset_index()
            states = gpd.GeoDataFrame(ind.merge(geo, on="state", how="left"), geometry="geometry", crs="EPSG:4326")
        else:
            ind["open_data_stations"] = np.nan  # no state boundaries: open-data counts not measured
            ind["ratio"] = np.nan
            states = ind[_STATE_COLUMNS]
    districts = pd.DataFrame({c: pd.Series(dtype=object) for c in _DISTRICT_COLUMNS})
    dbounds = inputs.get("mh_district_bounds")
    if dbounds is not None and len(dbounds):
        rto_evs = inputs.get("mh_rto_evs")
        if rto_evs is None:
            rto_evs = pd.DataFrame({"rto_code": pd.Series(dtype=str), "ev_registered": pd.Series(dtype=float)})
        rto_district = pd.read_csv(_ROOT / "config" / "mh_rto_district.csv", dtype=str)
        ind = district_indicator(points, dbounds, rto_evs[["rto_code", "ev_registered"]], rto_district,
                                 official=inputs.get("bee_locations"))
        geo = dbounds[["district", "geometry"]].to_crs("EPSG:4326").dissolve(by="district").reset_index()
        districts = gpd.GeoDataFrame(ind.merge(geo, on="district", how="left"), geometry="geometry",
                                     crs="EPSG:4326")
    return states, points, districts


def _flips(vi, settings, completeness) -> dict:
    step = settings["verdict"]["flip_step_relative"]
    covered = int(_flag(vi["in_coverage"]).sum())
    out = {}
    for param in _FLIP_PARAMS:
        base = settings["verdict"].get(param, settings["expected_use"]["bands"].get(param))
        up = threshold_flips(vi, settings, completeness, param, base * (1 + step))
        down = threshold_flips(vi, settings, completeness, param, base * (1 - step))
        out[param] = {
            "up": up, "down": down,
            "share_kept_up": 1 - up / covered if covered else None,
            "share_kept_down": 1 - down / covered if covered else None,
        }
    return out


def _placeholder_counts(params: dict, rules: list) -> tuple[int, int]:
    """(parameters marked placeholder, rules not verified or with placeholder wording)."""
    def is_ph(p) -> bool:
        return bool(p.get("is_placeholder")) or "PLACEHOLDER" in str(p.get("source") or "")
    n_params = 0
    for scope, block in (params or {}).items():
        groups = block.values() if scope == "segments" else [block]
        n_params += sum(is_ph(p) for g in groups for p in g.values() if isinstance(p, dict))
    n_rules = sum(1 for r in rules or [] if not r.get("verified")
                  or any(isinstance(v, str) and "PLACEHOLDER" in v for v in r.values()))
    return n_params, n_rules


def _missing_class_rows(cells: pd.DataFrame, cls: str, years: list[int]) -> pd.DataFrame:
    """demand_cells rows for a must-have class with no registrations: demand missing, out of coverage."""
    n = len(cells)
    return pd.concat([pd.DataFrame({
        "cell": cells["cell"].to_numpy(), "charger_class": cls, "year": year,
        "kwh_p10": np.full(n, np.nan), "kwh_p50": np.full(n, np.nan), "kwh_p90": np.full(n, np.nan),
        "in_coverage": False}) for year in years], ignore_index=True)


def _public_share_p50(sim: pd.DataFrame, segment_class: dict, cls: str) -> float | None:
    s = sim[sim["segment"].map(segment_class) == cls]
    if s.empty:
        return None
    g = s.assign(w=s["kwh_day"] * s["public_share"]).groupby("draw")[["w", "kwh_day"]].sum()
    share = (g["w"] / g["kwh_day"].where(g["kwh_day"] > 0)).dropna()
    return float(share.median()) if len(share) else None


# --- the run ----------------------------------------------------------------------

def run(settings: dict, raw_root="data/raw", out_root="data/processed", fixtures: dict | None = None) -> dict:
    """Build every processed file; return the measured numbers written to metrics.json."""
    raw_root, out = Path(raw_root), Path(out_root)
    manifest = raw_root.parent / "manifest.csv"
    if fixtures is None:
        problems = verify_manifest(manifest, raw_root)
        if problems:
            raise RuntimeError("data/raw does not match the manifest: " + "; ".join(problems))
        inputs = _load_raw(raw_root)
        inputs.update(_read_labels(raw_root.parent / "labels"))
    else:
        inputs = fixtures
    out.mkdir(parents=True, exist_ok=True)

    params = load_parameters(_ROOT / "config" / "parameters.yaml")
    must = list(settings["classes"]["must_have"])
    years = [int(y) for y in settings["pilot"]["years"]]
    res = settings["pilot"]["h3_resolution"]
    tc, wn, vcfg = settings["truecount"], settings["wattneed"], settings["verdict"]
    seg_class = {s: c for s, c in settings["segment_class"].items() if c in must}
    today = date.today()

    # TrueCount: pilot register (records outside the buffered pilot area are left out).
    boundary = inputs["boundary"]
    records = inputs["records"].copy()
    area = _pilot_area(boundary, settings)
    checked = validate_coords(records, area)
    n_outside = int((checked["coord_issue"] == "outside_area").sum())
    # A record with unusable coordinates stays in the pilot register (as Tier D) only when it can be
    # attributed to the pilot: swapped coordinates inside the area, or a Pune locality in the source.
    # The inputs are all-India, so the others are national records and are counted separately.
    invalid = checked["coord_issue"].isin(["zero", "out_of_india"])
    attributed = attributable_to_area(checked, area, settings["pilot"].get("locality_keywords"))
    n_invalid_unattributed = int((invalid & ~attributed).sum())
    pilot = checked[(checked["coord_issue"] == "none") | (invalid & attributed)].reset_index(drop=True)
    pairs = match_pairs(candidate_pairs(pilot, tc["sample_distance_m"]), settings)
    # Candidate pairs across all of India, same distance and rules, for hand labelling (Task 9): the
    # pilot alone holds too few pairs. Pilot pairs are a subset and are flagged in_pilot.
    india = validate_coords(records, None)
    india = india[india["coord_issue"] == "none"].reset_index(drop=True)
    india_pairs = match_pairs(candidate_pairs(india, tc["sample_distance_m"]), settings)
    pilot_keys = set(zip(pairs["record_id_a"].astype(str), pairs["record_id_b"].astype(str)))
    india_pairs["in_pilot"] = [(a, b) in pilot_keys for a, b in
                               zip(india_pairs["record_id_a"].astype(str), india_pairs["record_id_b"].astype(str))]
    sites = build_sites(pilot, cluster_sites(pilot, pairs[pairs["is_match"].astype(bool)]), settings, today)
    completeness = register_completeness(sites, "ocm", "osm")
    comp = completeness["completeness_upper"]

    # Geography and NormCheck.
    cells = cells_for_boundary(boundary, res)
    squares = evaluate_urban_grid(square_grid(boundary, settings["pilot"]["utm_epsg"], 1000), sites, comp, settings)
    rule = inherit_to_cells(cells, squares)

    # WattNeed: fleet, forecast, Monte Carlo energy, spread to cells.
    reg = validate_registrations(inputs["registrations"])
    reg = reg[reg["segment"].isin(seg_class)].reset_index(drop=True)
    classes_with_data = set(reg["segment"].map(seg_class))
    missing_classes = [c for c in must if c not in classes_with_data]
    if len(missing_classes) == len(must):
        raise ValueError(f"no registrations for any must-have class {must}: check the segment names "
                         f"against segment_class in config/defaults.yaml ({sorted(seg_class)})")
    # Months missing inside a segment's series were added as 0 (imputed): that lowers demand.
    imputed_months = {seg: int(_flag(reg.loc[reg["segment"] == seg, "imputed"]).sum())
                      for seg in sorted(reg["segment"].unique())}
    scrappage = float(params["shared"]["scrappage_rate"]["mode"])
    fleets = _fleets(reg, years, scrappage, wn["min_history_months"])
    sims = {y: simulate_daily_kwh(fleets[y], params, wn["mc_draws"], wn["seed"]) for y in years}
    citywide_draws = pd.concat([to_class_draws(sims[y], seg_class, y) for y in years], ignore_index=True)
    if "population" in inputs:
        population = inputs["population"]
    else:
        population = population_per_cell(inputs["population_raster"], cells)
    weights = cell_weights(population.reindex(cells["cell"].to_numpy()))
    demand_cells = allocate(summarise(citywide_draws), weights)
    # A must-have class with no registrations gets every cell as Not enough evidence, never zero demand.
    for cls in missing_classes:
        demand_cells = pd.concat([demand_cells, _missing_class_rows(cells, cls, years)], ignore_index=True)
    demand_cells["year"] = demand_cells["year"].astype(int)

    # Gap, expected use, verdicts.
    sites_s = sites.assign(supply_kwh=site_supply_kwh(sites, settings).to_numpy())
    vi = _verdict_inputs(cells, demand_cells, sites_s, rule, settings)
    thresholds = need_thresholds(vi, settings)
    verdicts = decide(vi, settings, comp, thresholds)
    scales = demand_scales(citywide_draws, vcfg["stability_draws"], wn["seed"])
    verdicts["stability"] = verdict_stability(vi, scales, settings, comp, thresholds)
    verdicts = verdicts[_VERDICT_COLUMNS]
    head = headline(verdicts, must)
    candidates, rank_stab = _candidates(inputs, verdicts, vi, settings)
    states, points, districts = _national(inputs, records, settings)

    # Metrics.
    in_pilot = sites_s[sites_s["lat"].notna()]
    in_pilot = in_pilot[shapely.covers(boundary, shapely.points(in_pilot["lon"], in_pilot["lat"]))]
    in_pilot_qualified = in_pilot[_flag(in_pilot["qualified"])]
    first = years[0]
    citywide, implied = {}, {}
    for cls in must:
        dem = demand_cells[(demand_cells["charger_class"] == cls) & (demand_cells["year"] == first)]
        sup = in_pilot_qualified[in_pilot_qualified["charger_class"] == cls]["supply_kwh"]
        # No demand rows (no registrations for this class) is not measured, never 0% use.
        no_demand = dem.empty or dem["kwh_p50"].isna().all()
        cw = None if no_demand else citywide_use(float(dem["kwh_p50"].sum(skipna=True)), float(sup.sum()))
        citywide[cls] = cw
        share = _public_share_p50(sims[first], seg_class, cls)
        implied[cls] = (list(implied_public_share(cw, share, settings["expected_use"]["published_range"]))
                        if cw and share is not None else None)
    gini = {}
    for cls in must:
        gini[cls] = {}
        for year in years:
            g = vi[(vi["charger_class"] == cls) & (vi["year"] == year) & _flag(vi["in_coverage"])]
            gini[cls][str(year)] = weighted_gini(g["access"], g["kwh_p50"])
    all_ages = (pd.Timestamp(today) - pd.to_datetime(pilot["last_updated"])).dt.days
    ages = all_ages.dropna()
    matching = matching_pilot = None
    if inputs.get("pairs_labels") is not None:
        lab = inputs["pairs_labels"].drop(columns=["is_match", "in_pilot"], errors="ignore")
        lab = lab.astype({"record_id_a": str, "record_id_b": str})
        cur = india_pairs[["record_id_a", "record_id_b", "is_match", "in_pilot"]].astype(
            {"record_id_a": str, "record_id_b": str})
        lab = lab.merge(cur, on=["record_id_a", "record_id_b"], how="left")
        # A labelled pair that is no longer a candidate pair is not matched by the current rules.
        lab["is_match"] = lab["is_match"].astype("boolean").fillna(False).astype(bool)
        lab["in_pilot"] = lab["in_pilot"].astype("boolean").fillna(False).astype(bool)
        # Scored on India-wide pairs (the matcher's rules are the same everywhere); Pune pairs also alone.
        matching = matching_metrics(lab)
        pilot_lab = lab[lab["in_pilot"]]
        matching_pilot = matching_metrics(pilot_lab) if len(pilot_lab) else None
        matching["n_scored_pilot"] = matching_pilot["n_scored"] if matching_pilot else 0
    audit = inputs.get("normcheck_audit")
    # Stability over rows that have demand in coverage only: a Not-enough-evidence row is the same
    # under every draw because its demand is missing, which is not evidence of a stable verdict.
    has_demand = (_flag(vi["in_coverage"]) & vi["kwh_p50"].notna()).to_numpy()
    stab = verdicts["stability"].to_numpy(dtype=float)[has_demand]
    stab = stab[~np.isnan(stab)]
    n_params_ph, n_rules_unverified = _placeholder_counts(params, load_rules())
    raster_info = getattr(population, "attrs", {}) or {}
    metrics = {
        "tier_shares": (sites["tier"].value_counts(normalize=True).reindex(_TIERS, fill_value=0.0).to_dict()
                        if len(sites) else None),
        "coord_valid_rate": float((pilot["coord_issue"] == "none").mean()) if len(pilot) else None,
        "record_age_days_median": float(ages.median()) if len(ages) else None,
        "completeness": completeness,
        "matching": matching,
        "matching_pilot": matching_pilot,
        "backtest": {seg: backtest(_monthly(reg, seg), wn["holdout_months"], wn["min_history_months"])
                     for seg in sorted(reg["segment"].unique())},
        "sensitivity_top3": sensitivity(sims[first]).head(3).to_dict("records"),
        "gini": gini,
        "citywide_use_2026": citywide,
        "implied_public_share": implied,
        "verdict_counts": verdicts["verdict"].value_counts().to_dict(),
        "stability_mean": float(stab.mean()) if len(stab) else None,
        "flips": _flips(vi, settings, comp),
        "rank_stability": rank_stab,
        "normcheck_agreement": audit_agreement(squares, audit) if audit is not None else None,
        "n_synthetic_records": int(records["is_synthetic"].astype(bool).sum()),
        "n_outside_area": n_outside,
        # Records with unusable coordinates that cannot be attributed to the pilot (national inputs).
        "n_invalid_unattributed": n_invalid_unattributed,
        "n_records_undated": int(all_ages.isna().sum()),
        "n_capacity_assumed": int(_flag(in_pilot_qualified["capacity_assumed"]).sum()),
        "imputed_months": imputed_months,
        "classes_without_registrations": missing_classes,
        "n_placeholder_params": n_params_ph,
        "n_unverified_rules": n_rules_unverified,
        "need_thresholds": {cls: {str(y): list(thresholds.get((cls, y), (None, None))) for y in years}
                            for cls in must},
        "population_raster": ({"pixel_m": raster_info.get("pixel_m"), "upsample": raster_info.get("upsample")}
                              if raster_info else None),
        "input_files": inputs.get("input_files"),
    }
    metrics = _clean(metrics)

    # Write.
    _write_table(out / "sites.parquet", sites[SITE_COLUMNS])
    _write_table(out / "pairs.parquet", _pairs_table(pairs, pilot))
    _write_table(out / "pairs_india.parquet", _pairs_table(india_pairs, india))
    _write_geojson(out / "cells.geojson", cells, ("cell", "lat", "lon"))
    _write_geojson(out / "squares.geojson", squares, ("square_id", "result", "confidence"))
    _write_geojson(out / "boundary.geojson",
                   gpd.GeoDataFrame({"name": [settings["pilot"]["name"]]}, geometry=[boundary], crs="EPSG:4326"),
                   ("name",))
    _write_geojson(out / "major_roads.geojson", inputs.get("roads"), ("name", "highway"))
    _write_table(out / "demand_cells.parquet", demand_cells)
    _write_table(out / "citywide_draws.parquet", citywide_draws)
    _write_table(out / "verdict_inputs.parquet", vi)
    _write_table(out / "verdicts.parquet", verdicts)
    _write_table(out / "headline.parquet", head)
    _write_table(out / "candidates.parquet", candidates)
    _write_table(out / "national_states.parquet", states)
    _write_table(out / "national_points.parquet", points)
    _write_table(out / "mh_districts.parquet", districts)
    if fixtures is None and manifest.exists():
        shutil.copyfile(manifest, out / "sources.csv")
    else:
        (out / "sources.csv").write_text(",".join(MANIFEST_COLUMNS) + "\n", encoding="utf-8")
    _write_json(out / "assumptions.json", {
        "settings": settings,
        "parameters": params,
        "rules": load_rules(),
        "pm_edrive": load_categories(),
        "connectors": load_connectors(),
        "fixture_run": fixtures is not None,
    })
    _write_json(out / "metrics.json", metrics)
    return metrics


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Run the EVidence pipeline on data/raw")
    ap.add_argument("--raw-root", default="data/raw")
    ap.add_argument("--out-root", default="data/processed")
    ap.add_argument("--settings", default="config/defaults.yaml")
    args = ap.parse_args(argv)
    metrics = run(load_settings(args.settings), args.raw_root, args.out_root)
    print(json.dumps(metrics["verdict_counts"], indent=2))


if __name__ == "__main__":
    main()
