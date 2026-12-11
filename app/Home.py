"""India overview: state indicator, open-data points and Maharashtra districts. Reads only data/processed/."""
from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd
import pydeck as pdk
import streamlit as st

from app.lib import load, synthetic_banner

st.set_page_config(page_title="India overview", layout="wide")
st.title("India overview")

metrics = load("metrics.json")
synthetic_banner(metrics)
states = load("national_states.parquet")
points = load("national_points.parquet")
districts = load("mh_districts.parquet")

GREY = [200, 200, 200, 160]
OPEN_DATA = "open-data listings, not a census"
INDIA_CENTRE = (22.5, 79.0)  # map centre only, used when no layer has data


def _has_geometry(df: pd.DataFrame) -> bool:
    return isinstance(df, gpd.GeoDataFrame) and bool(df.geometry.notna().any())


def _ramp(values: pd.Series) -> list[list[int]]:
    """Linear colour ramp over 0..max; grey for missing."""
    low, high = [255, 247, 188], [204, 76, 2]
    v = values.astype(float)
    top = v.max()
    out = []
    for x in v:
        if pd.isna(x):
            out.append(GREY)
            continue
        t = x / top if top and top > 0 else 0.0
        out.append([round(a + (b - a) * t) for a, b in zip(low, high)] + [190])
    return out


def _area_layer(layer_id: str, gdf: gpd.GeoDataFrame, fills: list, labels: list[str]) -> pdk.Layer:
    g = gpd.GeoDataFrame({"fill": fills, "label": labels}, geometry=gdf.geometry.to_numpy(), crs=gdf.crs)
    g = g[g.geometry.notna()]
    if g.crs is not None:
        g = g.to_crs("EPSG:4326")
    return pdk.Layer("GeoJsonLayer", data=json.loads(g.to_json()), id=layer_id, stroked=True, filled=True,
                     get_fill_color="properties.fill", get_line_color=[80, 80, 80], line_width_min_pixels=1,
                     pickable=True)


def _missing_label(name: str, n_stations, what: str) -> str:
    """Why an indicator is missing: no listed stations, or the EV figure is not available."""
    if pd.isna(n_stations) or float(n_stations) == 0:
        return f"{name}: no listed stations"
    return f"{name}: {what} not available"


def _deck(layers: list[pdk.Layer], centre: tuple[float, float], zoom: float) -> None:
    # map_provider=None: no basemap tiles are fetched; the area outlines make the map readable.
    view = pdk.ViewState(latitude=centre[0], longitude=centre[1], zoom=zoom)
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view, map_provider=None,
                             tooltip={"text": "{label}"}))


def _centre(gdf, pts: pd.DataFrame) -> tuple[float, float]:
    if _has_geometry(gdf):
        minx, miny, maxx, maxy = gdf.to_crs("EPSG:4326").total_bounds
        return (miny + maxy) / 2, (minx + maxx) / 2
    if len(pts):
        return float(pts["lat"].mean()), float(pts["lon"].mean())
    return INDIA_CENTRE


def _dates(col: str) -> str:
    found = sorted({str(x) for x in states[col].dropna()}) if col in states else []
    return ", ".join(found) if found else "date not recorded"


# --- states and open-data points ------------------------------------------------------
st.header("States: registered EVs per public charging station")
layers = []
if states.empty:
    st.info("State indicator not available yet: official state-wise station counts and state EV "
            "registrations have not been loaded.")
else:
    st.caption(f"Shading: registered EVs per public charging station, from official station counts "
               f"(as of {_dates('stations_as_of')}) and registered EVs (as of {_dates('ev_as_of')}). "
               "A screening indicator, not used for sizing. Grey: no listed stations in the official counts.")
    if _has_geometry(states):
        labels = [f"{r.state}: {r.ev_per_station:,.0f} EVs per station" if pd.notna(r.ev_per_station)
                  else _missing_label(r.state, r.stations, "EV registrations")
                  for r in states.itertuples(index=False)]
        layers.append(_area_layer("states", states, _ramp(states["ev_per_station"]), labels))
    else:
        st.caption("No state boundaries loaded: the state indicator is shown in the table below only.")

if len(points):
    data = [{"position": [float(r.lon), float(r.lat)], "label": f"Open-data listing ({int(r.n_sources)} source(s))"}
            for r in points.itertuples(index=False)]
    layers.append(pdk.Layer("ScatterplotLayer", data=data, id="open_data_points", get_position="position",
                            get_fill_color=[49, 54, 149, 200], get_radius=800, radius_min_pixels=2, pickable=True))
if layers:
    _deck(layers, _centre(states, points), 3.6 if _has_geometry(states) else 10)
if len(points):
    st.caption(f"Points: {OPEN_DATA}. Coordinate-checked and de-duplicated, not tiered; "
               f"{len(points)} listing(s).")
else:
    st.info("Open-data listings not available yet.")

st.subheader("Official versus open-data station counts per state")
if states.empty:
    st.info("Comparison not available yet: official state-wise station counts have not been loaded.")
else:
    cols = ["state", "stations", "open_data_stations", "ratio", "ev_registered", "ev_per_station"]
    table = pd.DataFrame(states[[c for c in cols if c in states.columns]]).rename(
        columns={"stations": "stations (official)", "ratio": "open-data / official"})
    st.dataframe(table, hide_index=True)
    st.caption(f"Official station counts against {OPEN_DATA}. The gap between the two is the national "
               "version of the register problem."
               + (" An empty open-data count is not measured, not zero." if table.isna().any().any() else ""))

# --- Maharashtra districts --------------------------------------------------------------
st.header("Maharashtra districts")
if districts.empty:
    st.info("District view not available yet: Maharashtra district boundaries have not been loaded.")
else:
    st.caption("Registered EVs (VAHAN, all years to 10 Dec 2026) per public charging station by district. "
               "Station counts are the official BEE list (26 Oct 2025), placed in districts by coordinates; "
               f"the open-data column is {OPEN_DATA}.")
    if _has_geometry(districts):
        labels = [f"{r.district}: {r.ev_per_station:,.0f} EVs per public charging station" if pd.notna(r.ev_per_station)
                  else _missing_label(r.district, getattr(r, "stations", r.open_data_stations), "EV registrations")
                  for r in districts.itertuples(index=False)]
        _deck([_area_layer("districts", districts, _ramp(districts["ev_per_station"]), labels)],
              _centre(districts, points), 5.5)
    cols = ["district", "stations", "open_data_stations", "ratio", "ev_registered", "ev_per_station"]
    st.dataframe(pd.DataFrame(districts[[c for c in cols if c in districts.columns]]).rename(
        columns={"stations": "stations (BEE official)", "ratio": "open-data / official"}), hide_index=True)
    if districts[[c for c in ("ev_registered", "ev_per_station") if c in districts.columns]].isna().any().any():
        st.caption("An empty EV figure is not measured, not zero.")
