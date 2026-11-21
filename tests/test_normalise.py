import math

import pandas as pd
import pytest

from evidence.truecount.normalise import (
    combine, normalise_bee, normalise_ocm, normalise_osm, validate_coords,
)


def test_coord_issues(tiny_records, tiny_boundary):
    r = validate_coords(tiny_records, area=tiny_boundary).set_index("record_id")
    assert r.loc["ocm:1", "coord_issue"] == "none"
    assert r.loc["ocm:2", "coord_issue"] == "zero"
    assert r.loc["ocm:3", "coord_issue"] == "out_of_india"   # swapped lat/lon


def test_outside_area_and_nan_and_copy(tiny_records, tiny_boundary):
    far = tiny_records.iloc[[0]].copy()
    far["record_id"], far["lat"], far["lon"] = "ocm:9", 19.0, 75.0   # in India, outside area
    nan = tiny_records.iloc[[0]].copy()
    nan["record_id"], nan["lat"] = "ocm:10", float("nan")
    df = pd.concat([far, nan], ignore_index=True)
    r = validate_coords(df, area=tiny_boundary).set_index("record_id")
    assert r.loc["ocm:9", "coord_issue"] == "outside_area"
    assert r.loc["ocm:10", "coord_issue"] == "out_of_india"
    assert df["coord_issue"].isna().all()  # input untouched
    assert validate_coords(far)["coord_issue"].iloc[0] == "none"   # no area given


def test_ocm_status_and_connectors():
    raw = [{"ID": 7, "AddressInfo": {"Title": "X", "Latitude": 18.51, "Longitude": 73.85},
            "StatusType": None, "OperatorInfo": None,
            "Connections": [{"PowerKW": 30, "ConnectionType": {"Title": "CCS (Type 2)"}, "Quantity": 2}]}]
    r = normalise_ocm(raw, "ocm-x").iloc[0]
    assert r["record_id"] == "ocm:7" and r["state"] == "unknown"
    assert r["connectors"] == "ccs2" and r["power_kw"] == 30 and r["n_ports"] == 2


def test_ocm_state_mapping_never_operational():
    def item(i, status):
        return {"ID": i, "AddressInfo": {"Title": "X", "Latitude": 18.5, "Longitude": 73.8},
                "StatusType": status, "Connections": []}
    raw = [
        item(1, {"Title": "Operational", "IsOperational": True}),
        item(2, {"Title": "Temporarily Unavailable", "IsOperational": False}),
        item(3, {"Title": "Planned For Future Date", "IsOperational": None}),
        item(4, {"Title": "Under Construction", "IsOperational": None}),
    ]
    s = normalise_ocm(raw, "x").set_index("record_id")["state"]
    assert s.to_dict() == {"ocm:1": "reported_operational", "ocm:2": "not_operational",
                           "ocm:3": "planned", "ocm:4": "under_construction"}
    assert "operational" not in set(s)


def test_ocm_connector_mapping_and_ports():
    raw = [{"ID": 1, "AddressInfo": {"Latitude": 18.5, "Longitude": 73.8},
            "Connections": [
                {"PowerKW": 7, "ConnectionType": {"Title": "Type 2 (Socket Only)"}},
                {"PowerKW": 50, "ConnectionType": {"Title": "CHAdeMO"}, "Quantity": 2},
                {"PowerKW": 3, "ConnectionType": {"Title": "Weird Plug"}, "Quantity": 1}]}]
    r = normalise_ocm(raw, "x").iloc[0]
    assert r["connectors"] == "chademo|type2|weird plug"
    assert r["power_kw"] == 50 and r["n_ports"] == 4   # missing Quantity counts as 1


def test_osm_missing_power_is_nan():
    import geopandas as gpd
    from shapely.geometry import Point
    g = gpd.GeoDataFrame({"id": ["node/1"], "name": ["Y"]}, geometry=[Point(73.85, 18.51)], crs=4326)
    r = normalise_osm(g, "osm-x").iloc[0]
    assert math.isnan(r["power_kw"]) and r["source"] == "osm"


def test_osm_tags_state_and_polygon():
    import geopandas as gpd
    from shapely.geometry import Point, box
    g = gpd.GeoDataFrame({
        "id": ["node/1", "way/2"],
        "name": ["A", "B"],
        "socket:type2": ["2", None],
        "socket:type2:output": ["22 kW", None],
        "socket:chademo": [None, "0"],
        "capacity": ["4", None],
        "planned:amenity": [None, "charging_station"],
    }, geometry=[Point(73.85, 18.51), box(73.80, 18.50, 73.82, 18.52)], crs=4326)
    r = normalise_osm(g, "osm-x").set_index("record_id")
    assert r.loc["osm:node/1", "power_kw"] == 22 and r.loc["osm:node/1", "n_ports"] == 4
    assert r.loc["osm:node/1", "connectors"] == "type2" and r.loc["osm:node/1", "state"] == "unknown"
    assert r.loc["osm:way/2", "state"] == "planned" and r.loc["osm:way/2", "connectors"] == ""
    assert r.loc["osm:way/2", "lon"] == pytest.approx(73.81)


def test_bee_not_obtained():
    with pytest.raises(NotImplementedError, match="BEE list not obtained"):
        normalise_bee(pd.DataFrame(), "bee-x")


def test_combine_rejects_duplicates(tiny_records):
    assert len(combine(tiny_records.iloc[:3], tiny_records.iloc[3:])) == len(tiny_records)
    with pytest.raises(ValueError):
        combine(tiny_records, tiny_records)
