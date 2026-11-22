"""Modelled expected use of sites: demand allocation by Gaussian weight, bands and reverse calculation."""
from __future__ import annotations

import numpy as np
import pandas as pd

from evidence.gap.accessibility import distance_matrix, gaussian_weight


def _weights(demand: pd.DataFrame, sites: pd.DataFrame, d0_km: float, detour_factor: float) -> np.ndarray:
    return gaussian_weight(distance_matrix(demand, sites, detour_factor), d0_km)


def allocate_demand_to_sites(demand: pd.DataFrame, sites: pd.DataFrame, d0_km: float, detour_factor: float):
    """Split each cell's demand across reachable sites in proportion to G(d).

    Returns (site_id -> load kWh/day, cell -> unreached kWh/day). NaN demand adds 0 to load; its unreached is NaN.
    """
    cells = demand["cell"].to_numpy()
    d = demand["kwh_p50"].to_numpy(dtype=float)
    d0 = np.where(np.isnan(d), 0.0, d)
    if len(sites) == 0:
        return pd.Series(dtype=float, name="load_kwh"), pd.Series(np.where(np.isnan(d), np.nan, d0), index=cells, name="unreached_kwh")
    g = _weights(demand, sites, d0_km, detour_factor)
    tot = g.sum(axis=1)
    reached = tot > 0
    share = np.divide(g, tot[:, None], out=np.zeros_like(g), where=reached[:, None])
    load = pd.Series(d0 @ share, index=sites["site_id"].to_numpy(), name="load_kwh")
    unreached = pd.Series(np.where(reached, 0.0, d0), index=cells, name="unreached_kwh")
    unreached[np.isnan(d)] = np.nan
    return load, unreached


def unmet_demand(demand: pd.DataFrame, sites: pd.DataFrame, d0_km: float, detour_factor: float) -> pd.Series:
    """Cell -> demand that no site in reach can take (kWh/day), limited by site capacity.

    Each cell's demand is split across reachable sites by G(d) as in `allocate_demand_to_sites`.
    A site j with load L_j and daily supply S_j serves the share min(1, S_j / L_j) of what it is
    sent, so unmet_i = D_i x (1 - sum_j share_ij x min(1, S_j / L_j)). A cell with no site in reach
    keeps all its demand. Served plus unmet equals total demand. NaN demand stays NaN; a site in
    reach with unknown supply makes the cell's unmet demand NaN (never zero).
    """
    cells = demand["cell"].to_numpy()
    d = demand["kwh_p50"].to_numpy(dtype=float)
    d0 = np.where(np.isnan(d), 0.0, d)
    if len(sites) == 0:
        return pd.Series(np.where(np.isnan(d), np.nan, d0), index=cells, name="unmet_kwh")
    g = _weights(demand, sites, d0_km, detour_factor)
    tot = g.sum(axis=1)
    reached = tot > 0
    share = np.divide(g, tot[:, None], out=np.zeros_like(g), where=reached[:, None])
    load = d0 @ share
    supply = sites["supply_kwh"].to_numpy(dtype=float)
    served = np.where(load > 0, np.minimum(1.0, np.divide(supply, load, out=np.ones_like(load), where=load > 0)), 1.0)
    served = np.where(np.isnan(supply), np.nan, served)
    taken = np.where(share > 0, share * served[None, :], 0.0).sum(axis=1)
    out = pd.Series(d0 * (1.0 - taken), index=cells, name="unmet_kwh")
    out[np.isnan(d)] = np.nan
    return out.clip(lower=0.0)


def cell_expected_use(demand: pd.DataFrame, sites: pd.DataFrame, d0_km: float, detour_factor: float) -> pd.Series:
    """Cell -> mean of load / supply over reachable sites, weighted by G(d) x supply. NaN when none in reach."""
    cells = demand["cell"].to_numpy()
    if len(sites) == 0:
        return pd.Series(np.nan, index=cells, name="expected_use")
    load, _ = allocate_demand_to_sites(demand, sites, d0_km, detour_factor)
    supply = sites["supply_kwh"].to_numpy(dtype=float)
    use = np.divide(load.to_numpy(), supply, out=np.zeros_like(supply), where=supply > 0)
    w = _weights(demand, sites, d0_km, detour_factor) * supply[None, :]
    tot = w.sum(axis=1)
    mean = np.divide(w @ use, tot, out=np.full(len(cells), np.nan), where=tot > 0)
    return pd.Series(mean, index=cells, name="expected_use")


def new_charger_use(demand, sites, cell_row, standard_kw: float, settings: dict, d0_km: float) -> float:
    """Load / supply of one extra standard charger placed at the cell centre."""
    gap = settings["gap"]
    supply = standard_kw * gap["operating_hours"] * gap["availability"]
    extra = pd.DataFrame({"site_id": ["__new__"], "lat": [cell_row["lat"]], "lon": [cell_row["lon"]], "supply_kwh": [supply]})
    base = sites[["site_id", "lat", "lon", "supply_kwh"]] if len(sites) else sites.reindex(columns=extra.columns)
    both = pd.concat([base, extra], ignore_index=True)
    load, _ = allocate_demand_to_sites(demand, both, d0_km, gap["detour_factor"])
    return float(load["__new__"] / supply)


def citywide_use(total_demand_kwh: float, total_supply_kwh: float):
    """Citywide demand / supply; None when supply is 0."""
    if not total_supply_kwh:
        return None
    return total_demand_kwh / total_supply_kwh


def use_band(u, bands: dict) -> str:
    if u is None or pd.isna(u):
        return "none"
    if u < bands["very_low"]:
        return "very_low"
    if u < bands["low"]:
        return "low"
    if u < bands["moderate"]:
        return "moderate"
    return "high"


def implied_public_share(citywide_now: float, share_p50: float, published_range) -> tuple[float, float]:
    """Public-charging share implied if use matched the published range: share_p50 x published / citywide_now."""
    lo, hi = published_range
    return share_p50 * lo / citywide_now, share_p50 * hi / citywide_now
