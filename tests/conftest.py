"""Shared fixtures: the synthetic fixture city. Everything here is synthetic."""
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

from evidence.config import load_settings

_RECORD_COLUMNS = [
    "record_id", "source", "name", "operator", "lat", "lon", "power_kw",
    "connectors", "n_ports", "state", "last_updated", "snapshot_id",
    "is_synthetic", "coord_issue",
]


@pytest.fixture
def settings():
    return load_settings()


@pytest.fixture
def tiny_boundary():
    return box(73.84, 18.50, 73.87, 18.53)


@pytest.fixture
def tiny_records():
    nan = np.nan
    # (record_id, name, lat, lon, power_kw, connectors, n_ports, state)
    rows = [
        ("ocm:1", "Alpha Charge Hub", 18.5100, 73.8500, 30.0, "ccs2", 1, "reported_operational"),
        ("osm:1", "Alpha Charge Hub", 18.5102, 73.8501, nan, "", nan, "unknown"),
        ("osm:2", "Beta Point", 18.5250, 73.8650, 3.3, "", 1, "unknown"),
        ("ocm:2", "Gamma", 0.0, 0.0, nan, "", nan, "unknown"),
        ("ocm:3", "Delta", 73.86, 18.52, nan, "", nan, "unknown"),  # swapped lat/lon
        ("osm:3", "Epsilon", 18.5200, 73.8600, nan, "", nan, "planned"),
    ]
    df = pd.DataFrame(
        rows,
        columns=["record_id", "name", "lat", "lon", "power_kw", "connectors", "n_ports", "state"],
    )
    df["source"] = df["record_id"].str.split(":").str[0]
    df["operator"] = ""
    df["last_updated"] = pd.Timestamp("2026-10-01")
    df["snapshot_id"] = "fixture-synthetic"
    df["is_synthetic"] = True
    df["coord_issue"] = None
    return df[_RECORD_COLUMNS]


@pytest.fixture
def tiny_cells():
    # Temporary hand-built frame; Task 4 switches to cells_for_boundary.
    return pd.DataFrame({
        "cell": ["cell_a", "cell_b", "cell_c", "cell_d"],
        "lat": [18.505, 18.505, 18.520, 18.520],
        "lon": [73.845, 73.860, 73.845, 73.860],
    })


@pytest.fixture
def tiny_sites(tiny_cells):
    # Temporary hand-built frame matching the `sites` contract; Task 7 switches
    # to the real consolidation.
    return pd.DataFrame({
        "site_id": ["s1", "s2"],
        "lat": [18.5100, 18.5250],
        "lon": [73.8500, 73.8650],
        "name": ["Alpha Charge Hub", "Beta Point"],
        "operator": ["", ""],
        "sources": ["ocm|osm", "osm"],
        "n_sources": [2, 1],
        "tier": ["A", "C"],
        "state": ["reported_operational", "unknown"],
        "charger_class": ["car", "low_power"],
        "capacity_kw": [30.0, 3.3],
        "capacity_assumed": [False, False],
        "qualified": [True, False],
        "cell": [tiny_cells["cell"][0], tiny_cells["cell"][3]],
        "is_synthetic": [True, True],
    })


@pytest.fixture
def tiny_demand(tiny_cells):
    # Temporary hand-built frame matching `demand_cells`; Task 13 switches to
    # allocate(). 1000 kWh/day (car) and 200 kWh/day (low_power), equal weights.
    rows = []
    for cls, total in (("car", 1000.0), ("low_power", 200.0)):
        for year in (2026, 2030):
            for c in tiny_cells["cell"]:
                v = total / len(tiny_cells)
                rows.append((c, cls, year, v * 0.8, v, v * 1.2, True))
    return pd.DataFrame(
        rows,
        columns=["cell", "charger_class", "year", "kwh_p10", "kwh_p50", "kwh_p90", "in_coverage"],
    )
