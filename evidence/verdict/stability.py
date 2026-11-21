"""Verdict stability under demand uncertainty and threshold changes (spec 7.8)."""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd

from evidence.verdict.engine import decide, need_thresholds

_SCALED_UP = ["kwh_p10", "kwh_p50", "kwh_p90", "unreached_kwh", "expected_use", "new_charger_use"]


def scale_inputs(inputs: pd.DataFrame, scale: float) -> pd.DataFrame:
    """Copy of `inputs` with demand scaled: kWh and use columns x scale, access / scale."""
    out = inputs.copy()
    for col in _SCALED_UP:
        out[col] = out[col].astype(float) * scale
    out["access"] = out["access"].astype(float) / scale
    return out


def demand_scales(citywide_draws: pd.DataFrame, n: int, seed: int) -> dict[tuple[str, int], np.ndarray]:
    """Per (class, year): `n` draws of kwh_day / median, sampled with replacement."""
    rng = np.random.default_rng(seed)
    out = {}
    for (cls, year), g in citywide_draws.groupby(["charger_class", "year"], sort=True):
        kwh = g["kwh_day"].to_numpy(dtype=float)
        median = float(np.median(kwh))
        if not median > 0:
            out[(cls, int(year))] = np.ones(n)
        else:
            out[(cls, int(year))] = rng.choice(kwh / median, size=n, replace=True)
    return out


def verdict_stability(inputs: pd.DataFrame, scales: dict, settings: dict, completeness: float | None,
                      thresholds: dict) -> pd.Series:
    """Share of demand scales giving the same verdict as scale 1.0 (thresholds stay fixed).

    A (class, year) with no scales gets NaN.
    """
    result = pd.Series(np.nan, index=inputs.index, dtype=float)
    for (cls, year), g in inputs.groupby(["charger_class", "year"], sort=False):
        draws = np.asarray(scales.get((cls, int(year)), []), dtype=float)
        if draws.size == 0:
            continue
        base = decide(g, settings, completeness, thresholds)["verdict"].to_numpy()
        same = np.zeros(len(g))
        for s in draws:
            same += decide(scale_inputs(g, float(s)), settings, completeness, thresholds)["verdict"].to_numpy() == base
        result.loc[g.index] = same / draws.size
    return result


def threshold_flips(inputs: pd.DataFrame, settings: dict, completeness: float | None, param: str,
                    new_value: float) -> int:
    """Rows (cell x class x year) whose verdict differs when `param` is set to `new_value`."""
    changed = copy.deepcopy(settings)
    if param in changed["verdict"]:
        changed["verdict"][param] = new_value
    elif param in changed["expected_use"]["bands"]:
        changed["expected_use"]["bands"][param] = new_value
    else:
        raise ValueError(f"unknown threshold parameter: {param}")
    before = decide(inputs, settings, completeness, need_thresholds(inputs, settings))["verdict"].to_numpy()
    after = decide(inputs, changed, completeness, need_thresholds(inputs, changed))["verdict"].to_numpy()
    return int((before != after).sum())
