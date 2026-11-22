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

def test_ocm_mixed_connectors_capacity_is_per_connection():
    """Final review I1: 1x60 kW CCS2 + 4x3.3 kW Type 2 + 2x 15A (no power) -> 73.2 kW nameplate, not 420."""
    raw = [{"ID": 8, "AddressInfo": {"Title": "Mixed", "Latitude": 18.51, "Longitude": 73.85, "Town": "Pune",
                                     "StateOrProvince": "Maharashtra"},
            "Connections": [{"PowerKW": 60, "ConnectionType": {"Title": "CCS (Type 2)"}, "Quantity": 1},
                            {"PowerKW": 3.3, "ConnectionType": {"Title": "Type 2 (Socket Only)"}, "Quantity": 4},
                            {"ConnectionType": {"Title": "15A socket"}, "Quantity": 2}]}]
    r = normalise_ocm(raw, "ocm-x").iloc[0]
    assert r["power_kw"] == 60 and r["n_ports"] == 7          # fastest power classifies; all ports listed
    assert abs(r["record_capacity_kw"] - 73.2) < 1e-9
    assert r["locality"] == "Pune, Maharashtra"


def test_osm_reads_osmium_metadata_columns():
    """Final review I6: osmium export writes @id / @type / @timestamp."""
    import geopandas as gpd
    from shapely.geometry import Point
    g = gpd.GeoDataFrame({"@type": ["node"], "@id": [123], "@timestamp": ["2015-03-01T10:00:00Z"],
                          "name": ["Old"], "addr:city": ["Pune"]}, geometry=[Point(73.85, 18.51)], crs=4326)
    r = normalise_osm(g, "osm-x").iloc[0]
    assert r["record_id"] == "osm:node/123"
    assert r["last_updated"] == pd.Timestamp("2015-03-01 10:00:00") and r["locality"] == "Pune"
    g2 = gpd.GeoDataFrame({"id": ["n123"], "@id": ["123"], "@timestamp": ["2025-01-01"]},
                          geometry=[Point(73.85, 18.51)], crs=4326)
    assert normalise_osm(g2, "osm-x").iloc[0]["record_id"] == "osm:n123"


def test_osm_reads_osmium_epoch_second_timestamps():
    """osmium-tool 1.19 `export -a timestamp` writes @timestamp as integer Unix seconds
    (seen in the real 2026-11-20 Geofabrik India export), not as an ISO string."""
    import geopandas as gpd
    from shapely.geometry import Point
    g = gpd.GeoDataFrame({"id": ["n1", "n2"], "@timestamp": [1773550624, "1683027066"]},
                         geometry=[Point(73.85, 18.51), Point(73.86, 18.52)], crs=4326)
    r = normalise_osm(g, "osm-x")
    assert r.iloc[0]["last_updated"] == pd.Timestamp("2026-03-15 04:57:04")
    assert r.iloc[1]["last_updated"] == pd.Timestamp("2023-05-02 11:31:06")


def test_osm_without_any_id_column_is_refused():
    import geopandas as gpd
    from shapely.geometry import Point
    g = gpd.GeoDataFrame({"name": ["X"]}, geometry=[Point(73.85, 18.51)], crs=4326)
    with pytest.raises(ValueError, match="add-unique-id"):
        normalise_osm(g, "osm-x")


def test_bad_coordinates_are_attributed_only_when_they_belong_to_the_area(tiny_records, tiny_boundary):
    """Final review I4: swapped coordinates inside the area, or a Pune locality; others are national."""
    from evidence.truecount.normalise import attributable_to_area
    r = validate_coords(tiny_records, tiny_boundary).drop(columns=["locality"])
    att = attributable_to_area(r, tiny_boundary, ["pune"]).set_axis(r["record_id"])
    assert att["ocm:3"] and not att["ocm:2"]              # Delta swapped into the area; Gamma (0,0) unknown
    assert not att[["ocm:1", "osm:1", "osm:2", "osm:3"]].any()   # valid records are not "attributed"
    r["locality"] = ["", "", "", "Pune", "", ""]
    att = attributable_to_area(r, tiny_boundary, ["pune"]).set_axis(r["record_id"])
    assert att["ocm:2"]                                   # Gamma: the source names Pune
