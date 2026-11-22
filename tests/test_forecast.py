import pandas as pd

from evidence.wattneed.forecast import backtest, forecast_registrations


def _s(vals):
    return pd.Series(vals, index=pd.period_range("2023-01", periods=len(vals), freq="M"))


def test_trend_beats_naive_on_growth():
    r = backtest(_s([10 * i for i in range(1, 37)]), 6)
    assert r["method"] == "holt_damped" and r["wape_model"] < r["wape_naive"]


def test_all_zero_history_does_not_crash():
    r = backtest(_s([0] * 36), 6)
    assert r["wape_model"] is None and r["wape_naive"] is None
    assert (forecast_registrations(_s([0] * 36), 12) == 0).all()


def test_short_history_uses_naive():
    f = forecast_registrations(_s([5, 7, 9]), 4)
    assert f.attrs["method"] == "naive_mean" and len(f) == 4 and (f >= 0).all()


def test_forecast_continues_period_index():
    s = _s([10 * i for i in range(1, 37)])
    f = forecast_registrations(s, 12)
    assert f.index[0] == s.index[-1] + 1 and len(f) == 12
    assert f.attrs["method"] == "holt_damped" and (f >= 0).all()

def test_backtest_short_history_is_insufficient_not_a_crash():
    """Final review I7 (Review Focus 3): history no longer than the holdout."""
    for n in (3, 6):
        r = backtest(_s([5.0] * n), 6, 24)
        assert r == {"wape_model": None, "wape_naive": None, "method": "insufficient_history", "n_train": 0}
    r = backtest(_s([5.0] * 7), 6, 24)
    assert r["n_train"] == 1 and r["method"] == "naive_mean"


def test_backtest_refuses_zero_holdout():
    import pytest
    with pytest.raises(ValueError, match="holdout_months"):
        backtest(_s([5.0] * 36), 0)
