"""Gaussian two-step floating catchment accessibility and the Gini equity indicator."""
from __future__ import annotations

import numpy as np
import pandas as pd

from evidence.geo import haversine_km


def gaussian_weight(d_km, d0_km: float) -> np.ndarray:
    """(exp(-0.5 (d/d0)^2) - exp(-0.5)) / (1 - exp(-0.5)) for d <= d0, else 0."""
    d = np.asarray(d_km, dtype=float)
    floor = np.exp(-0.5)
    w = (np.exp(-0.5 * (d / d0_km) ** 2) - floor) / (1.0 - floor)
    return np.where(d <= d0_km, w, 0.0)


def site_supply_kwh(sites: pd.DataFrame, settings: dict) -> pd.Series:
    """site_id -> capacity_kw x operating_hours x availability (kWh/day)."""
    gap = settings["gap"]
    supply = sites["capacity_kw"].astype(float) * gap["operating_hours"] * gap["availability"]
    return pd.Series(supply.to_numpy(), index=sites["site_id"].to_numpy(), name="supply_kwh")


def distance_matrix(cells: pd.DataFrame, sites: pd.DataFrame, detour_factor: float) -> np.ndarray:
    """cells x sites road-distance estimate in km: haversine x detour factor."""
    return detour_factor * haversine_km(
        cells["lat"].to_numpy(dtype=float)[:, None],
        cells["lon"].to_numpy(dtype=float)[:, None],
        sites["lat"].to_numpy(dtype=float)[None, :],
        sites["lon"].to_numpy(dtype=float)[None, :],
    )


def accessibility(demand: pd.DataFrame, sites: pd.DataFrame, d0_km: float, detour_factor: float) -> pd.Series:
    """Two-step score per cell. R_j = S_j / sum_k D_k G(d_kj); A_i = sum_j R_j G(d_ij).

    Cells with NaN demand add nothing to the step-1 denominators but still get a score.
    A site with no demand in reach has R_j = 0; a cell with no site in reach scores 0.
    """
    if len(sites) == 0:
        return pd.Series(0.0, index=demand["cell"].to_numpy(), name="access")
    g = gaussian_weight(distance_matrix(demand, sites, detour_factor), d0_km)
    d = demand["kwh_p50"].to_numpy(dtype=float)
    d = np.where(np.isnan(d), 0.0, d)
    denom = d @ g
    supply = sites["supply_kwh"].to_numpy(dtype=float)
    ratio = np.divide(supply, denom, out=np.zeros_like(supply), where=denom > 0)
    return pd.Series(g @ ratio, index=demand["cell"].to_numpy(), name="access")


def weighted_gini(values, weights) -> float:
    """G = sum_ij w_i w_j |x_i - x_j| / (2 (sum w)^2 mu_w). NaN pairs ignored; NaN if mu_w is 0 or nothing valid."""
    x = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    ok = ~(np.isnan(x) | np.isnan(w))
    x, w = x[ok], w[ok]
    total = w.sum()
    if x.size == 0 or total == 0:
        return float("nan")
    mu = (w * x).sum() / total
    if mu == 0:
        return float("nan")
    diff = np.abs(x[:, None] - x[None, :])
    return float((w[:, None] * w[None, :] * diff).sum() / (2 * total**2 * mu))
