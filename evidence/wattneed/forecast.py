"""Monthly registration forecast (damped Holt trend) and holdout backtest."""
import warnings

import numpy as np
import pandas as pd
from statsmodels.tools.sm_exceptions import ConvergenceWarning, ValueWarning
from statsmodels.tsa.holtwinters import ExponentialSmoothing


def _future_index(series: pd.Series, horizon_months: int):
    if isinstance(series.index, pd.PeriodIndex) and len(series):
        return pd.period_range(series.index[-1] + 1, periods=horizon_months, freq=series.index.freq)
    return pd.RangeIndex(len(series), len(series) + horizon_months)


def _naive_mean(values: np.ndarray, horizon_months: int) -> np.ndarray:
    base = float(np.mean(values[-12:])) if len(values) else 0.0
    return np.full(horizon_months, base)


def forecast_registrations(series: pd.Series, horizon_months: int, min_history: int = 24) -> pd.Series:
    """Forecast monthly values, clipped at 0.

    Method is ``holt_damped`` (additive damped trend) unless the series has fewer
    than ``min_history`` points or is all zero, in which case it is ``naive_mean``
    (mean of the last 12 points). If the Holt fit raises, it falls back to
    ``naive_mean`` and ``attrs["method"]`` says so.
    """
    values = np.asarray(series, dtype=float)
    method = "naive_mean"
    out = None
    if len(values) >= min_history and np.any(values != 0):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ConvergenceWarning)
                warnings.simplefilter("ignore", ValueWarning)
                warnings.simplefilter("ignore", RuntimeWarning)
                fit = ExponentialSmoothing(values, trend="add", damped_trend=True).fit()
                out = np.asarray(fit.forecast(horizon_months), dtype=float)
            if not np.all(np.isfinite(out)):
                out = None
            else:
                method = "holt_damped"
        except Exception:
            out = None
    if out is None:
        out = _naive_mean(values, horizon_months)
    result = pd.Series(np.clip(out, 0, None), index=_future_index(series, horizon_months))
    result.attrs["method"] = method
    return result


def _wape(actual: np.ndarray, pred: np.ndarray):
    total = float(np.sum(actual))
    if total == 0:
        return None
    return float(np.sum(np.abs(actual - pred)) / total)


def backtest(series: pd.Series, holdout_months: int, min_history: int = 24) -> dict:
    """Hold back the last ``holdout_months``; compare model and naive (last training value) by WAPE.

    A series no longer than the holdout leaves nothing to train on: both WAPEs are ``None`` and
    ``method`` is ``insufficient_history`` (never a WAPE computed from zero training points).
    """
    if int(holdout_months) < 1:
        raise ValueError(f"holdout_months must be at least 1, got {holdout_months!r}")
    holdout_months = int(holdout_months)
    if len(series) <= holdout_months:
        return {"wape_model": None, "wape_naive": None, "method": "insufficient_history", "n_train": 0}
    train = series.iloc[:-holdout_months]
    actual = np.asarray(series.iloc[-holdout_months:], dtype=float)
    f = forecast_registrations(train, holdout_months, min_history)
    naive = np.full(holdout_months, float(train.iloc[-1]) if len(train) else 0.0)
    return {
        "wape_model": _wape(actual, f.to_numpy()),
        "wape_naive": _wape(actual, naive),
        "method": f.attrs["method"],
        "n_train": int(len(train)),
    }
