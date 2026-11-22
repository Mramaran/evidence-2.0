import numpy as np
import pandas as pd

from evidence.gap.expected_use import (
    allocate_demand_to_sites,
    cell_expected_use,
    citywide_use,
    implied_public_share,
    new_charger_use,
    unmet_demand,
    use_band,
)


def _d(): return pd.DataFrame({"cell": ["c1", "far"], "lat": [18.51, 18.90], "lon": [73.85, 73.85], "kwh_p50": [100.0, 40.0]})
def _s(n=1): return pd.DataFrame({"site_id": [f"s{i}" for i in range(n)], "lat": [18.51] * n, "lon": [73.85] * n, "supply_kwh": [500.0] * n})


def test_load_split_and_conservation():
    load, unreached = allocate_demand_to_sites(_d(), _s(2), 3.0, 1.3)
    assert abs(load["s0"] - 50) < 1e-9 and abs(load["s1"] - 50) < 1e-9
    assert unreached["far"] == 40 and abs(load.sum() + unreached.sum() - 140) < 1e-9


def test_cell_use_and_missing():
    u = cell_expected_use(_d(), _s(1), 3.0, 1.3)
    assert abs(u["c1"] - 0.2) < 1e-9 and np.isnan(u["far"])


def test_bands(settings):
    b = settings["expected_use"]["bands"]
    assert [use_band(x, b) for x in (0.019, 0.02, 0.05, 0.15, float("nan"))] == ["very_low", "low", "moderate", "high", "none"]
    assert use_band(None, b) == "none"


def test_citywide_and_reverse_calculation():
    assert citywide_use(100, 0) is None and citywide_use(30, 1000) == 0.03
    lo, hi = implied_public_share(0.30, 0.20, [0.01, 0.05])
    assert abs(lo - 0.20 * 0.01 / 0.30) < 1e-12 and abs(hi - 0.20 * 0.05 / 0.30) < 1e-12


def test_nan_demand_counts_zero_load_and_nan_unreached():
    d = pd.DataFrame({"cell": ["a", "b"], "lat": [18.51, 18.90], "lon": [73.85, 73.85], "kwh_p50": [np.nan, np.nan]})
    load, unreached = allocate_demand_to_sites(d, _s(1), 3.0, 1.3)
    assert load["s0"] == 0 and np.isnan(unreached["a"]) and np.isnan(unreached["b"])


def test_new_charger_use_shares_demand_with_existing_site(settings):
    row = _d().iloc[0]
    supply = 3.3 * settings["gap"]["operating_hours"] * settings["gap"]["availability"]
    u = new_charger_use(_d(), _s(1), row, 3.3, settings, 3.0)
    assert abs(u - 50.0 / supply) < 1e-9
    assert abs(new_charger_use(_d(), _s(0), row, 3.3, settings, 3.0) - 100.0 / supply) < 1e-9

def test_unmet_demand_is_limited_by_site_capacity():
    """Final review I2: a site in reach takes only what its daily supply allows."""
    d = _d()                                               # c1: 100 kWh/day in reach; far: 40, none in reach
    ample = unmet_demand(d, _s(1), 3.0, 1.3)               # 500 kWh/day of supply
    assert ample["c1"] == 0.0 and ample["far"] == 40.0
    tight = unmet_demand(d, _s(1).assign(supply_kwh=10.0), 3.0, 1.3)   # 10% of c1's demand
    assert abs(tight["c1"] - 90.0) < 1e-9 and tight["far"] == 40.0
    # Conservation: served (min of load and supply per site) + unmet = total demand.
    load, _ = allocate_demand_to_sites(d, _s(1), 3.0, 1.3)
    served = np.minimum(load.to_numpy(), 10.0).sum()
    assert abs(served + tight.sum() - 140.0) < 1e-9
    assert unmet_demand(d, _s(0), 3.0, 1.3).to_dict() == {"c1": 100.0, "far": 40.0}


def test_unmet_demand_missing_stays_missing():
    d = _d()
    d.loc[0, "kwh_p50"] = np.nan
    out = unmet_demand(d, _s(1), 3.0, 1.3)
    assert np.isnan(out["c1"]) and out["far"] == 40.0
    unknown_supply = unmet_demand(_d(), _s(1).assign(supply_kwh=np.nan), 3.0, 1.3)
    assert np.isnan(unknown_supply["c1"]) and unknown_supply["far"] == 40.0   # never scored as all served
