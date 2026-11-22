"""Candidate sites and the 0-1 criteria used to score them."""
from __future__ import annotations

import geopandas as gpd
import h3
import numpy as np
import pandas as pd

_CANDIDATE_COLUMNS = ["candidate_id", "kind", "name", "lat", "lon", "cell"]
_CRITERIA = ["unmet_demand", "coverage_gap", "road_access", "policy_priority", "readiness", "cost_risk"]
# Keyed on the `squares` / `verdict_inputs.rule_result` contract values.
_COVERAGE_GAP = {"fail_no_listed_station": 1.0, "unknown": 0.5, "pass": 0.0}


def load_candidates(fuel, parking, government, resolution: int) -> pd.DataFrame:
    """Fuel stations, public parking and government premises as points (polygons use their centroid)."""
    frames = []
    for kind, gdf in (("fuel", fuel), ("parking", parking), ("government", government)):
        if gdf is None or len(gdf) == 0:
            continue
        g = gdf.to_crs("EPSG:4326") if gdf.crs is not None else gdf.set_crs("EPSG:4326")
        g = g[~g.geometry.is_empty & g.geometry.notna()]
        if g.empty:
            continue
        utm = g.estimate_utm_crs()
        pts = g.geometry.to_crs(utm).centroid.to_crs("EPSG:4326")
        names = g["name"].fillna("").astype(str).to_numpy() if "name" in g.columns else [""] * len(g)
        frames.append(pd.DataFrame({
            "candidate_id": [f"{kind}:{i}" for i in range(len(g))],
            "kind": kind,
            "name": names,
            "lat": pts.y.to_numpy(),
            "lon": pts.x.to_numpy(),
        }))
    if not frames:
        return pd.DataFrame(columns=_CANDIDATE_COLUMNS)
    out = pd.concat(frames, ignore_index=True)
    out["cell"] = [h3.latlng_to_cell(la, lo, resolution) for la, lo in zip(out["lat"], out["lon"])]
    return out[_CANDIDATE_COLUMNS]


def _minmax(values: pd.Series) -> pd.Series:
    """Min-max to 0-1; every value is 0.5 (neutral) when max == min. NaN stays NaN."""
    lo, hi = values.min(), values.max()
    if pd.isna(lo) or hi == lo:
        return values.where(values.isna(), 0.5)
    return (values - lo) / (hi - lo)


def _nearest_distance_m(lat: pd.Series, lon: pd.Series, layer, utm_epsg: int) -> pd.Series:
    """Distance in metres to the nearest geometry of layer; NaN when the layer is None or empty."""
    if layer is None or len(layer) == 0:
        return pd.Series(np.nan, index=lat.index)
    geoms = layer.to_crs(epsg=utm_epsg).geometry
    geoms = geoms[~geoms.is_empty & geoms.notna()]
    if geoms.empty:
        return pd.Series(np.nan, index=lat.index)
    pts = gpd.GeoSeries(gpd.points_from_xy(lon, lat), index=lat.index, crs="EPSG:4326").to_crs(epsg=utm_epsg)
    dist = geoms.sindex.nearest(pts.to_numpy(), return_all=False, return_distance=True)[1]
    return pd.Series(dist, index=lat.index)


def criteria(cands, verdicts, verdict_inputs, roads, substations, settings, charger_class, year) -> pd.DataFrame:
    """Criteria per candidate and target cell (own cell or a ring-1 neighbour with verdict build/upgrade)."""
    v = verdicts[(verdicts["charger_class"] == charger_class) & (verdicts["year"] == year)
                 & verdicts["verdict"].isin(["build", "upgrade"])]
    targets = set(v["cell"])
    rows = []
    for rec in cands.to_dict("records"):
        for t in h3.grid_disk(rec["cell"], 1):
            if t in targets:
                rows.append({**rec, "target_cell": t})
    cols = list(cands.columns) + ["target_cell"] + _CRITERIA
    if not rows:
        return pd.DataFrame(columns=cols)
    out = pd.DataFrame(rows)
    vi = verdict_inputs[(verdict_inputs["charger_class"] == charger_class) & (verdict_inputs["year"] == year)]
    vi = vi.drop_duplicates("cell").set_index("cell")
    out["unmet_demand"] = _minmax(out["target_cell"].map(vi["unreached_kwh"]).astype(float))
    rule = out["target_cell"].map(vi["rule_result"])
    unmapped = sorted(set(rule.dropna().astype(str)) - set(_COVERAGE_GAP))
    if unmapped:
        raise ValueError(f"rule_result values with no coverage_gap mapping: {unmapped}")
    out["coverage_gap"] = rule.map(_COVERAGE_GAP).astype(float)  # a missing rule result stays NaN
    epsg = settings["pilot"]["utm_epsg"]
    road_d = _nearest_distance_m(out["lat"], out["lon"], roads, epsg)
    out["road_access"] = 1.0 - _minmax(road_d)
    out["policy_priority"] = out["kind"].map(settings["sites"]["policy_priority"]).astype(float)
    out["readiness"] = out["kind"].map(settings["sites"]["readiness"]).astype(float)
    out["cost_risk"] = _minmax(_nearest_distance_m(out["lat"], out["lon"], substations, epsg))
    return out[cols].reset_index(drop=True)
