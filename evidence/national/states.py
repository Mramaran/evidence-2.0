"""State and district indicators from official and open data."""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd

from evidence.truecount.dedup import candidate_pairs, cluster_sites, match_pairs
from evidence.truecount.normalise import validate_coords


def canonical_state(names: pd.Series, aliases: pd.DataFrame) -> pd.Series:
    """Map each name to its canonical state; raise listing every unmatched name."""
    exact = dict(zip(aliases["alias"].astype(str).str.strip(), aliases["canonical"]))
    folded = {k.casefold(): v for k, v in exact.items()}
    out, missing = [], []
    for name in names:
        key = "" if pd.isna(name) else str(name).strip()
        hit = exact.get(key, folded.get(key.casefold()))
        if hit is None:
            missing.append(name)
        out.append(hit)
    if missing:
        unique = list(dict.fromkeys(str(m) for m in missing))
        raise ValueError(f"unmatched state names: {unique}")
    return pd.Series(out, index=names.index, name=names.name)


def _ratio(num: pd.Series, den: pd.Series) -> pd.Series:
    den = den.astype(float).where(den.astype(float) > 0)
    return num.astype(float) / den


def state_indicator(stations: pd.DataFrame, evs: pd.DataFrame, aliases: pd.DataFrame) -> pd.DataFrame:
    s = stations.assign(state=canonical_state(stations["state"], aliases))
    s = s.groupby("state", as_index=False).agg(stations=("stations", "sum"), stations_as_of=("as_of", "max"))
    e = evs.assign(state=canonical_state(evs["state"], aliases))
    e = e.groupby("state", as_index=False).agg(ev_registered=("ev_registered", "sum"), ev_as_of=("as_of", "max"))
    out = s.merge(e, on="state", how="outer")
    out["ev_per_station"] = _ratio(out["ev_registered"], out["stations"])
    return out[["state", "stations", "ev_registered", "ev_per_station", "stations_as_of", "ev_as_of"]]


def national_points(records: pd.DataFrame, settings: dict) -> pd.DataFrame:
    """Located, de-duplicated open-data points; no tiers."""
    cols = ["site_id", "lat", "lon", "n_sources"]
    r = validate_coords(records, None)
    r = r[r["coord_issue"] == "none"].reset_index(drop=True)
    if r.empty:
        return pd.DataFrame(columns=cols)
    pairs = match_pairs(candidate_pairs(r, settings["truecount"]["dedup_distance_m"]), settings)
    sid = cluster_sites(r, pairs[pairs["is_match"]])
    r = r.assign(site_id=sid.loc[r["record_id"].astype(str)].to_numpy())
    out = r.groupby("site_id", as_index=False).agg(
        lat=("lat", "mean"), lon=("lon", "mean"), n_sources=("source", "nunique"))
    return out[cols]


def count_by_area(points: pd.DataFrame, areas: gpd.GeoDataFrame, name_col: str) -> pd.Series:
    """Points per area (zero for areas with none)."""
    areas = areas.reset_index(drop=True)
    gp = gpd.GeoDataFrame(points[["site_id"]].copy(),
                          geometry=gpd.points_from_xy(points["lon"], points["lat"]), crs="EPSG:4326")
    if areas.crs is not None:
        gp = gp.to_crs(areas.crs)
    joined = gpd.sjoin(gp, areas[[name_col, "geometry"]], how="inner", predicate="within")
    # a point on a shared border can match two areas; count it once
    joined = joined[~joined.index.duplicated(keep="first")]
    counts = joined[name_col].value_counts()
    return counts.reindex(areas[name_col], fill_value=0).astype(int).rename("open_data_stations")


def district_indicator(points: pd.DataFrame, districts: gpd.GeoDataFrame,
                       rto_evs: pd.DataFrame, rto_district: pd.DataFrame,
                       official: pd.DataFrame | None = None) -> pd.DataFrame:
    """Per district: open-data stations and registered EVs. With `official` (one row per official station
    location, columns lat/lon, from the BEE public charging station list) the district also gets the official
    station count, the open-data share of it (`ratio`), and EVs per official station; without it, EVs per
    open-data station as before and `stations` / `ratio` are missing."""
    counts = count_by_area(points, districts, "district")
    mapped = rto_evs.merge(rto_district, on="rto_code", how="left")
    unmapped = sorted(mapped.loc[mapped["district"].isna(), "rto_code"].astype(str))
    ev = mapped.dropna(subset=["district"]).groupby("district")["ev_registered"].sum()
    out = pd.DataFrame({"district": counts.index, "open_data_stations": counts.to_numpy()})
    if official is not None and len(official):
        off = official[["lat", "lon"]].assign(site_id=range(len(official)))
        out.insert(1, "stations", count_by_area(off, districts, "district").to_numpy())
        out["ratio"] = _ratio(out["open_data_stations"], out["stations"])
        base = "stations"
    else:
        out.insert(1, "stations", np.nan)
        out["ratio"] = np.nan
        base = "open_data_stations"
    out["ev_registered"] = out["district"].map(ev)
    out["ev_per_station"] = _ratio(out["ev_registered"], out[base])
    out.attrs["unmapped_rtos"] = unmapped
    return out


def official_vs_open(state_ind: pd.DataFrame, open_counts: pd.Series) -> pd.DataFrame:
    out = state_ind[["state", "stations"]].copy()
    # A state with no polygon in the boundary file was not counted: missing (NA), never 0.
    # count_by_area already gives a real 0 to a polygon with no points.
    out["open_data_stations"] = out["state"].map(open_counts).astype("Int64")
    out["ratio"] = _ratio(out["open_data_stations"], out["stations"])
    return out[["state", "stations", "open_data_stations", "ratio"]]
