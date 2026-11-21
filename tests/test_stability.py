import h3
import numpy as np
import pandas as pd

from evidence.verdict.stability import demand_scales, scale_inputs, threshold_flips, verdict_stability
from tests.test_verdict import BASE, TH


def _one(**kw):
    return pd.DataFrame([{**BASE, **kw, "cell": h3.latlng_to_cell(18.51, 73.85, 8)}])


def test_stable_when_scales_are_one(settings):
    s = verdict_stability(_one(), {("car", 2026): np.ones(10)}, settings, 0.9, TH)
    assert s.iloc[0] == 1.0


def test_partial_stability(settings):
    # p50=100 is 'high' (>= 90); scaling by 0.5 makes it 50 -> 'medium' -> not build
    s = verdict_stability(_one(), {("car", 2026): np.array([0.5, 1, 1, 1])}, settings, 0.9, TH)
    assert s.iloc[0] == 0.75


def test_flips(settings):
    df = _one()
    assert threshold_flips(df, settings, 0.9, "access_low", settings["verdict"]["access_low"]) == 0
    assert threshold_flips(df, settings, 0.9, "access_low", -1.0) == 1   # nothing counts as low access


def test_scale_inputs_directions():
    df = _one(access=2.0, expected_use=0.1)
    out = scale_inputs(df, 2.0)
    assert out["kwh_p50"].iloc[0] == 200.0 and out["unreached_kwh"].iloc[0] == 200.0
    assert out["new_charger_use"].iloc[0] == 0.2 and out["expected_use"].iloc[0] == 0.2
    assert out["access"].iloc[0] == 1.0
    assert df["kwh_p50"].iloc[0] == 100.0  # input untouched


def test_demand_scales_median_normalised_and_seeded():
    d = pd.DataFrame({"charger_class": "car", "year": 2026, "draw": range(5), "kwh_day": [10, 20, 30, 40, 50.0]})
    a = demand_scales(d, 100, 1)
    b = demand_scales(d, 100, 1)
    assert set(a) == {("car", 2026)} and len(a[("car", 2026)]) == 100
    assert np.array_equal(a[("car", 2026)], b[("car", 2026)])
    assert set(np.unique(a[("car", 2026)])) <= {1 / 3, 2 / 3, 1.0, 4 / 3, 5 / 3}
    z = demand_scales(d.assign(kwh_day=0.0), 4, 1)
    assert (z[("car", 2026)] == 1.0).all()


def test_flips_unknown_param_and_band_param(settings):
    import pytest
    with pytest.raises(ValueError):
        threshold_flips(_one(), settings, 0.9, "nope", 1.0)
    assert threshold_flips(_one(expected_use=0.1, access=2.0, n_qualified_reach=1, site_in_cell=True, rule_result="pass"), settings, 0.9, "moderate", 0.05) == 1
