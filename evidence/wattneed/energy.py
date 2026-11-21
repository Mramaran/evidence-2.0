"""Monte Carlo public-charging energy model with percentile summaries."""
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

_SEGMENT_PARAMS = ["km_day", "kwh_km", "public_share"]
_SHARED_PARAMS = ["efficiency", "pilot_share"]


def _entries(params: dict):
    for seg, entries in params.get("segments", {}).items():
        for name, spec in entries.items():
            yield f"{seg}.{name}", spec
    for name, spec in params.get("shared", {}).items():
        yield f"shared.{name}", spec


def load_parameters(path="config/parameters.yaml") -> dict:
    """Load the parameter ranges; refuse empty sources and unordered ranges."""
    with open(Path(path), encoding="utf-8") as fh:
        params = yaml.safe_load(fh)
    missing = [n for n, s in _entries(params) if not str(s.get("source") or "").strip()]
    if missing:
        raise ValueError("parameters with an empty source: " + ", ".join(missing))
    unordered = [n for n, s in _entries(params) if not s["low"] <= s["mode"] <= s["high"]]
    if unordered:
        raise ValueError("parameters not ordered low <= mode <= high: " + ", ".join(unordered))
    return params


def _draw(rng: np.random.Generator, spec: dict, n: int) -> np.ndarray:
    low, mode, high = float(spec["low"]), float(spec["mode"]), float(spec["high"])
    if low == high:
        return np.full(n, low)
    return rng.triangular(low, mode, high, size=n)


def simulate_daily_kwh(fleet: dict, params: dict, n_draws: int, seed: int) -> pd.DataFrame:
    """kwh_day = fleet x km_day x kwh_km x public_share x pilot_share / efficiency.

    Shared parameters are drawn once per draw and apply to every segment.
    """
    rng = np.random.default_rng(seed)
    shared = {k: _draw(rng, params["shared"][k], n_draws) for k in _SHARED_PARAMS}
    frames = []
    for seg in sorted(fleet):
        own = {k: _draw(rng, params["segments"][seg][k], n_draws) for k in _SEGMENT_PARAMS}
        kwh_day = (
            fleet[seg] * own["km_day"] * own["kwh_km"] * own["public_share"]
            * shared["pilot_share"] / shared["efficiency"]
        )
        frames.append(pd.DataFrame({
            "segment": seg,
            "draw": np.arange(n_draws),
            "kwh_day": kwh_day,
            "km_day": own["km_day"],
            "kwh_km": own["kwh_km"],
            "public_share": own["public_share"],
            "efficiency": shared["efficiency"],
            "pilot_share": shared["pilot_share"],
        }))
    return pd.concat(frames, ignore_index=True)


def to_class_draws(sim: pd.DataFrame, segment_class: dict, year: int) -> pd.DataFrame:
    """Sum segment energy by charger class per draw (the citywide_draws contract)."""
    unmapped = sorted(set(sim["segment"]) - set(segment_class))
    if unmapped:
        raise ValueError(f"segments with no charger class mapping: {unmapped}")
    df = sim.assign(charger_class=sim["segment"].map(segment_class))
    out = df.groupby(["charger_class", "draw"], as_index=False)["kwh_day"].sum()
    out.insert(1, "year", year)
    return out[["charger_class", "year", "draw", "kwh_day"]]


def summarise(class_draws: pd.DataFrame) -> pd.DataFrame:
    g = class_draws.groupby(["charger_class", "year"])["kwh_day"]
    out = pd.DataFrame({
        "kwh_p10": g.quantile(0.10),
        "kwh_p50": g.quantile(0.50),
        "kwh_p90": g.quantile(0.90),
    })
    return out.reset_index()


def sensitivity(sim: pd.DataFrame) -> pd.DataFrame:
    """Absolute Spearman correlation of each varying parameter with segment kwh_day."""
    rows = []
    for seg, grp in sim.groupby("segment"):
        for param in _SEGMENT_PARAMS + _SHARED_PARAMS:
            if grp[param].nunique() < 2:
                continue  # constant: correlation undefined
            rho = grp[param].corr(grp["kwh_day"], method="spearman")
            rows.append({"segment": seg, "parameter": param, "abs_spearman": abs(rho)})
    out = pd.DataFrame(rows, columns=["segment", "parameter", "abs_spearman"])
    return out.sort_values("abs_spearman", ascending=False, kind="stable").reset_index(drop=True)
