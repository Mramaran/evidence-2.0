import numpy as np
import pandas as pd

from evidence.gap.accessibility import accessibility, gaussian_weight, weighted_gini


def test_gaussian_weight_ends():
    w = gaussian_weight(np.array([0.0, 3.0, 3.1]), 3.0)
    assert w[0] == 1.0 and abs(w[1]) < 1e-12 and w[2] == 0.0


def test_one_cell_one_site_ratio():
    d = pd.DataFrame({"cell": ["c1", "c2"], "lat": [18.51, 18.80], "lon": [73.85, 73.85], "kwh_p50": [100.0, 100.0]})
    s = pd.DataFrame({"site_id": ["s1"], "lat": [18.51], "lon": [73.85], "supply_kwh": [500.0]})
    a = accessibility(d, s, 3.0, 1.3)
    assert abs(a["c1"] - 5.0) < 1e-9 and a["c2"] == 0.0


def test_gini():
    assert weighted_gini([2, 2, 2, 2], [1, 1, 1, 1]) == 0
    assert abs(weighted_gini([0, 0, 0, 1], [1, 1, 1, 1]) - 0.75) < 1e-9


def test_supply_and_nan_demand_and_gini_edges():
    from evidence.gap.accessibility import site_supply_kwh

    s = pd.DataFrame({"site_id": ["s1"], "capacity_kw": [10.0]})
    assert abs(site_supply_kwh(s, {"gap": {"operating_hours": 18, "availability": 0.9}})["s1"] - 162.0) < 1e-9
    d = pd.DataFrame({"cell": ["c1", "c2"], "lat": [18.51, 18.51], "lon": [73.85, 73.85], "kwh_p50": [100.0, np.nan]})
    sites = pd.DataFrame({"site_id": ["s1"], "lat": [18.51], "lon": [73.85], "supply_kwh": [500.0]})
    a = accessibility(d, sites, 3.0, 1.3)
    assert a["c1"] == a["c2"] == 5.0
    assert np.isnan(weighted_gini([0, 0], [1, 1])) and np.isnan(weighted_gini([np.nan], [1]))
