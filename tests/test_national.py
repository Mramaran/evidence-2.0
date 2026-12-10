import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

from evidence.national.states import (
    canonical_state, count_by_area, district_indicator, national_points,
    official_vs_open, state_indicator,
)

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


def test_canonical_state_strips_and_ignores_case():
    out = canonical_state(pd.Series([" goa ", "maharashtra"]), AL)
    assert list(out) == ["Goa", "Maharashtra"]


def test_all_unmatched_names_listed():
    with pytest.raises(ValueError) as e:
        canonical_state(pd.Series(["Atlantis", "Goa", "Narnia"]), AL)
    assert "Atlantis" in str(e.value) and "Narnia" in str(e.value)


def _records():
    return pd.DataFrame({
        "record_id": ["bee:1", "ocm:1", "osm:1", "osm:2"],
        "source": ["bee", "ocm", "osm", "osm"],
        "name": ["Mall", "Mall", "Far", "Bad"],
        "operator": ["", "", "", ""],
        "lat": [18.5000, 18.5001, 19.5, 0.0],
        "lon": [73.8000, 73.8001, 74.5, 0.0],
        "coord_issue": ["x"] * 4,
    })


def test_national_points_dedup_and_drop_invalid(settings):
    pts = national_points(_records(), settings)
    assert list(pts.columns) == ["site_id", "lat", "lon", "n_sources"]
    assert len(pts) == 2
    merged = pts.sort_values("lat").iloc[0]
    assert merged["n_sources"] == 2
    assert merged["lat"] == pytest.approx(18.50005)


def test_count_by_area_and_district_indicator():
    areas = gpd.GeoDataFrame({"district": ["A", "B"]}, geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)], crs="EPSG:4326")
    pts = pd.DataFrame({"site_id": ["s1", "s2", "s3"], "lat": [0.5, 0.6, 0.5], "lon": [0.5, 0.5, 1.5], "n_sources": 1})
    counts = count_by_area(pts, areas, "district")
    assert counts["A"] == 2 and counts["B"] == 1
    rto_evs = pd.DataFrame({"rto_code": ["MH01", "MH02", "MH99"], "ev_registered": [100, 50, 7]})
    rto_d = pd.DataFrame({"rto_code": ["MH01", "MH02"], "district": ["A", "B"]})
    out = district_indicator(pts, areas, rto_evs, rto_d).set_index("district")
    assert out.loc["A", "ev_per_station"] == 50
    assert out.loc["B", "open_data_stations"] == 1
    assert out.attrs["unmapped_rtos"] == ["MH99"]


def test_district_zero_stations_is_nan():
    areas = gpd.GeoDataFrame({"district": ["A", "B"]}, geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)], crs="EPSG:4326")
    pts = pd.DataFrame({"site_id": ["s1"], "lat": [0.5], "lon": [0.5], "n_sources": 1})
    rto_evs = pd.DataFrame({"rto_code": ["MH02"], "ev_registered": [50]})
    rto_d = pd.DataFrame({"rto_code": ["MH02"], "district": ["B"]})
    out = district_indicator(pts, areas, rto_evs, rto_d).set_index("district")
    assert np.isnan(out.loc["B", "ev_per_station"])


def test_official_vs_open_ratio():
    ind = pd.DataFrame({"state": ["Goa", "Kerala", "Assam"], "stations": [10, 0, 5]})
    open_counts = pd.Series({"Goa": 5, "Kerala": 3})
    out = official_vs_open(ind, open_counts).set_index("state")
    assert out.loc["Goa", "ratio"] == 0.5
    assert np.isnan(out.loc["Kerala", "ratio"])
    # Assam has no count at all (no polygon in the boundary file): missing, never 0 (final review I4/TI-3).
    assert pd.isna(out.loc["Assam", "open_data_stations"]) and np.isnan(out.loc["Assam", "ratio"])


def test_district_without_rto_mapping_stays_missing():
    areas = gpd.GeoDataFrame({"district": ["A", "B"]}, geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)], crs="EPSG:4326")
    pts = pd.DataFrame({"site_id": ["s1"], "lat": [0.5], "lon": [0.5], "n_sources": 1})
    rto_evs = pd.DataFrame({"rto_code": ["MH01"], "ev_registered": [100]})
    rto_d = pd.DataFrame({"rto_code": pd.Series(dtype=str), "district": pd.Series(dtype=str)})
    out = district_indicator(pts, areas, rto_evs, rto_d).set_index("district")
    assert out["ev_registered"].isna().all()
    assert out["ev_per_station"].isna().all()
    assert out.attrs["unmapped_rtos"] == ["MH01"]
    # a mapped district keeps its real count; an unmapped one is not reported as zero
    rto_d2 = pd.DataFrame({"rto_code": ["MH01"], "district": ["A"]})
    out2 = district_indicator(pts, areas, rto_evs, rto_d2).set_index("district")
    assert out2.loc["A", "ev_registered"] == 100
    assert np.isnan(out2.loc["B", "ev_registered"])

def test_state_without_polygon_is_not_measured_but_empty_polygon_is_zero():
    """A polygon with no points is a real 0; a state missing from the boundary file is not measured."""
    bounds = gpd.GeoDataFrame({"state": ["Maharashtra", "Goa"]}, geometry=[box(72.6, 15.9, 80.9, 22.1),
                              box(73.6, 14.9, 74.3, 15.8)], crs="EPSG:4326")
    pts = pd.DataFrame({"site_id": ["s1", "s2"], "lat": [18.5, 34.15], "lon": [73.85, 77.58], "n_sources": 1})
    ind = pd.DataFrame({"state": ["Maharashtra", "Goa", "Ladakh"], "stations": [100, 5, 10]})
    out = official_vs_open(ind, count_by_area(pts, bounds, "state")).set_index("state")
    assert out.loc["Maharashtra", "open_data_stations"] == 1 and out.loc["Maharashtra", "ratio"] == 0.01
    assert out.loc["Goa", "open_data_stations"] == 0 and out.loc["Goa", "ratio"] == 0
    assert pd.isna(out.loc["Ladakh", "open_data_stations"]) and np.isnan(out.loc["Ladakh", "ratio"])


def test_district_indicator_uses_official_stations_when_given():
    """With the BEE official station list, each district gets an official count (distinct locations), the
    open-data share of it, and EVs per official station; a district with no open-data station still gets a
    ratio. Without the list the old open-data behaviour stays (see the tests above)."""
    areas = gpd.GeoDataFrame({"district": ["A", "B"]}, geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)], crs="EPSG:4326")
    open_pts = pd.DataFrame({"site_id": ["s1"], "lat": [0.5], "lon": [0.5], "n_sources": 1})
    official = pd.DataFrame({"lat": [0.2, 0.3, 0.4, 0.5, 0.5], "lon": [0.2, 0.3, 0.4, 1.5, 1.6]})
    rto_evs = pd.DataFrame({"rto_code": ["MH01", "MH02"], "ev_registered": [300, 100]})
    rto_d = pd.DataFrame({"rto_code": ["MH01", "MH02"], "district": ["A", "B"]})
    out = district_indicator(open_pts, areas, rto_evs, rto_d, official=official).set_index("district")
    assert out.loc["A", "stations"] == 3 and out.loc["B", "stations"] == 2
    assert out.loc["B", "open_data_stations"] == 0
    assert out.loc["A", "ratio"] == pytest.approx(1 / 3) and out.loc["B", "ratio"] == 0
    assert out.loc["A", "ev_per_station"] == 100 and out.loc["B", "ev_per_station"] == 50
    assert list(out.reset_index().columns[:6]) == ["district", "stations", "open_data_stations", "ratio",
                                                   "ev_registered", "ev_per_station"]
