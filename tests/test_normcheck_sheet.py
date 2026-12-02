import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from scripts.make_normcheck_sheet import audit_sheet, to_kml


def _squares(n=12):
    # 1 km squares in UTM 43N near Pune, written out in EPSG:4326 as the pipeline does.
    geoms = [box(370_000 + i * 1000, 2_045_000, 371_000 + i * 1000, 2_046_000) for i in range(n)]
    sq = gpd.GeoDataFrame({"square_id": [f"E{370 + i}_N2045" for i in range(n)],
                           "result": ["pass", "unknown"] + ["fail_no_listed_station"] * (n - 2),
                           "confidence": "low"}, geometry=geoms, crs=32643)
    return sq.to_crs(4326)


def _sites(squares):
    c = squares.geometry.iloc[0].centroid
    return pd.DataFrame({"site_id": ["S1", "S2"], "name": ["Hotel Alpha", ""], "operator": ["OpX", "OpY"],
                         "lat": [c.y, float("nan")], "lon": [c.x, float("nan")]})


def test_sheet_is_seeded_blind_and_lists_register_entries():
    sq = _squares()
    a = audit_sheet(sq, _sites(sq), n=5, seed=7)
    assert len(a) == 5 and a["square_id"].is_unique
    assert a.equals(audit_sheet(sq, _sites(sq), n=5, seed=7))
    assert "result" not in a.columns and "confidence" not in a.columns      # the auditor never sees the rule's answer
    assert a["manual_result"].isna().all() and a["notes"].isna().all()
    full = audit_sheet(sq, _sites(sq), n=12, seed=7).set_index("square_id")
    assert full.loc["E370_N2045", "listed_in_register"] == "Hotel Alpha (OpX)"
    assert full.loc["E370_N2045", "n_listed"] == 1
    assert full.loc["E371_N2045", "n_listed"] == 0                          # a site without coordinates is in no square
    row = full.loc["E370_N2045"]
    assert row["sw_lat"] < row["centre_lat"] < row["ne_lat"] and row["sw_lon"] < row["centre_lon"] < row["ne_lon"]
    assert f"{row['centre_lat']:.6f},{row['centre_lon']:.6f}" in row["map_link"]


def test_sheet_refuses_more_squares_than_exist():
    sq = _squares(3)
    with pytest.raises(ValueError, match="only 3 squares"):
        audit_sheet(sq, _sites(sq), n=4, seed=1)


def test_kml_has_one_closed_outline_per_sampled_square():
    sq = _squares()
    a = audit_sheet(sq, _sites(sq), n=4, seed=3)
    kml = to_kml(a, sq)
    assert kml.count("<Placemark>") == 4
    for sid in a["square_id"]:
        assert f"<name>{sid}</name>" in kml
    assert "fail_no_listed_station" not in kml and "<name>pass</name>" not in kml
