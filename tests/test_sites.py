import copy

import h3
import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import LineString, Point, Polygon

from evidence.sites.candidates import criteria, load_candidates
from evidence.sites.score import indicative_config, rank_stability, score_candidates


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
    s = copy.deepcopy(settings)
    s["expected_use"]["standard_kw"]["car"] = 60
    c = indicative_config(81.0, 400.0, "car", s)   # 60 kW * 18 h * 0.15 = 162 kWh per port
    assert c == {"kw_per_port": 60, "ports_min": 1, "ports_max": 3}


def test_cost_risk_enters_negatively_and_missing_empty(settings):
    c = _crit().assign(cost_risk=[1.0, 0.0])
    s = score_candidates(c, settings["sites"]["weights"]).set_index("candidate_id")
    assert s.loc["a", "missing"] == "" and s.loc["a", "contrib_cost_risk"] < 0
    assert s.loc["b", "contrib_cost_risk"] == 0.0


def test_all_nan_candidate_scores_nan(settings):
    c = _crit()
    for col in c.columns[1:]:
        c[col] = np.nan
    s = score_candidates(c, settings["sites"]["weights"])
    assert s["score"].isna().all()


def test_rank_stability_detects_flip(settings):
    n = 6
    c = pd.DataFrame({"candidate_id": list("abcdef"),
                      "unmet_demand": np.linspace(1, 0, n), "coverage_gap": np.linspace(0, 1, n),
                      "road_access": 0.5, "policy_priority": 0.5, "readiness": 0.5, "cost_risk": 0.5})
    assert rank_stability(c, settings["sites"]["weights"], 0.0, 2) == 1.0
    assert rank_stability(c, settings["sites"]["weights"], 0.9, 2) < 1.0
    assert np.isnan(rank_stability(c.iloc[0:0], settings["sites"]["weights"], 0.2, 2))


def _points(coords, name_prefix):
    return gpd.GeoDataFrame({"name": [f"{name_prefix}{i}" for i in range(len(coords))]},
                            geometry=[Point(x, y) for x, y in coords], crs="EPSG:4326")


def test_load_candidates_kinds_centroid_and_cell():
    poly = Polygon([(73.850, 18.510), (73.852, 18.510), (73.852, 18.512), (73.850, 18.512)])
    gov = gpd.GeoDataFrame({"name": ["Office"]}, geometry=[poly], crs="EPSG:4326")
    c = load_candidates(_points([(73.86, 18.52)], "F"), None, gov, 8)
    assert list(c.columns) == ["candidate_id", "kind", "name", "lat", "lon", "cell"]
    assert set(c["kind"]) == {"fuel", "government"} and c["candidate_id"].is_unique
    g = c[c["kind"] == "government"].iloc[0]
    assert abs(g["lat"] - 18.511) < 1e-4 and abs(g["lon"] - 73.851) < 1e-4
    assert g["cell"] == h3.latlng_to_cell(g["lat"], g["lon"], 8)


def _verdicts(cell_verdicts, cls="car", year=2026):
    return pd.DataFrame({"cell": list(cell_verdicts), "charger_class": cls, "year": year,
                         "verdict": list(cell_verdicts.values()), "reasons": "", "confidence": "high",
                         "stability": 1.0, "conflict": False})


def _inputs(cells, unreached, rule, cls="car", year=2026):
    return pd.DataFrame({"cell": cells, "charger_class": cls, "year": year, "unreached_kwh": unreached,
                         "rule_result": rule})


def test_criteria_ring1_filter_target_cell_and_normalisation(settings):
    lat, lon = 18.52, 73.86
    home = h3.latlng_to_cell(lat, lon, 8)
    n1, n2 = h3.grid_disk(home, 1)[1:3]
    far = h3.latlng_to_cell(18.60, 73.95, 8)
    cands = pd.DataFrame({
        "candidate_id": ["near", "own", "far"], "kind": ["fuel", "parking", "government"],
        "name": ["", "", ""], "lat": [lat, lat, 18.60], "lon": [lon, lon, 73.95],
        "cell": [home, h3.latlng_to_cell(18.53, 73.86, 8), far]})
    own = cands.loc[1, "cell"]
    verdicts = _verdicts({n1: "build", n2: "upgrade", own: "build", far: "dont_build", home: "verify_first"})
    vi = _inputs(list(verdicts["cell"]), [100.0, 300.0, 200.0, 50.0, 10.0], ["fail_no_listed_station", "unknown", "pass", "pass", "pass"])
    out = criteria(cands, verdicts, vi, None, None, settings, "car", 2026)
    assert "far" not in set(out["candidate_id"])
    near = out[out["candidate_id"] == "near"]
    assert set(near["target_cell"]) == {n1, n2}           # one row per target cell
    assert own in set(out.loc[out["candidate_id"] == "own", "target_cell"])   # own cell counts too
    r1 = near.set_index("target_cell")
    assert r1.loc[n1, "coverage_gap"] == 1.0 and r1.loc[n2, "coverage_gap"] == 0.5
    assert out["unmet_demand"].min() == 0.0 and out["unmet_demand"].max() == 1.0
    assert out["road_access"].isna().all() and out["cost_risk"].isna().all()
    assert (near["policy_priority"] == 0.7).all() and (near["readiness"] == 1.0).all()


def test_criteria_distances_and_neutral_when_equal(settings):
    lat, lon = 18.52, 73.86
    home = h3.latlng_to_cell(lat, lon, 8)
    cands = pd.DataFrame({"candidate_id": ["p", "q"], "kind": ["fuel", "fuel"], "name": ["", ""],
                          "lat": [lat, lat], "lon": [lon, lon + 0.002], "cell": [home, home]})
    verdicts = _verdicts({home: "build"})
    vi = _inputs([home], [100.0], ["fail_no_listed_station"])
    road = gpd.GeoDataFrame(geometry=[LineString([(73.8601, 18.50), (73.8601, 18.54)])], crs="EPSG:4326")
    sub = gpd.GeoDataFrame(geometry=[Point(73.8601, 18.52)], crs="EPSG:4326")
    out = criteria(cands, verdicts, vi, road, sub, settings, "car", 2026).set_index("candidate_id")
    assert out.loc["p", "road_access"] > out.loc["q", "road_access"]
    assert out.loc["p", "cost_risk"] < out.loc["q", "cost_risk"]
    assert (out["unmet_demand"] == 0.5).all()              # max == min: neutral
    empty = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
    out2 = criteria(cands, verdicts, vi, empty, None, settings, "car", 2026)
    assert out2["road_access"].isna().all() and out2["cost_risk"].isna().all()


def test_criteria_no_target_cells(settings):
    cands = pd.DataFrame({"candidate_id": ["p"], "kind": ["fuel"], "name": [""], "lat": [18.5], "lon": [73.8],
                          "cell": [h3.latlng_to_cell(18.5, 73.8, 8)]})
    v = _verdicts({cands.loc[0, "cell"]: "dont_build"})
    out = criteria(cands, v, _inputs([cands.loc[0, "cell"]], [1.0], ["pass"]), None, None, settings, "car", 2026)
    assert out.empty and "unmet_demand" in out.columns

def test_coverage_gap_uses_the_rule_result_contract_values(settings):
    """Final review C1: rule_result is pass / unknown / fail_no_listed_station (the squares contract)."""
    lat, lon = 18.52, 73.86
    home = h3.latlng_to_cell(lat, lon, 8)
    n1, n2 = h3.grid_disk(home, 1)[1:3]
    cands = pd.DataFrame({"candidate_id": ["c"], "kind": ["fuel"], "name": [""], "lat": [lat], "lon": [lon],
                          "cell": [home]})
    verdicts = _verdicts({home: "build", n1: "build", n2: "upgrade"})
    vi = _inputs([home, n1, n2], [10.0, 10.0, 10.0], ["fail_no_listed_station", "unknown", "pass"])
    out = criteria(cands, verdicts, vi, None, None, settings, "car", 2026).set_index("target_cell")
    assert out.loc[home, "coverage_gap"] == 1.0
    assert out.loc[n1, "coverage_gap"] == 0.5 and out.loc[n2, "coverage_gap"] == 0.0
    bad = _inputs([home], [10.0], ["fail"])           # not a contract value: refused, never NaN
    with pytest.raises(ValueError, match="fail"):
        criteria(cands, _verdicts({home: "build"}), bad, None, None, settings, "car", 2026)
