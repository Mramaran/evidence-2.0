"""Explainable site score, rank stability and indicative configuration."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

_NEGATIVE = {"cost_risk"}


def _contributions(crit: pd.DataFrame, weights: dict) -> pd.DataFrame:
    """Per-criterion contribution; weights of NaN criteria are dropped and the rest renormalised per row."""
    names = list(weights)
    vals = crit.reindex(columns=names).astype(float)
    w = pd.DataFrame({n: np.where(vals[n].isna(), 0.0, weights[n]) for n in names}, index=crit.index)
    total = w.sum(axis=1).replace(0.0, np.nan)
    w = w.div(total, axis=0)
    sign = pd.Series({n: -1.0 if n in _NEGATIVE else 1.0 for n in names})
    return (vals * w * sign).astype(float)


def score_candidates(crit: pd.DataFrame, weights: dict) -> pd.DataFrame:
    out = crit.copy()
    contrib = _contributions(crit, weights)
    for n in weights:
        out[f"contrib_{n}"] = contrib[n]
    out["score"] = contrib.sum(axis=1, min_count=1)
    names = list(weights)
    missing = crit.reindex(columns=names).isna()
    out["missing"] = ["|".join(n for n in names if row[n]) for _, row in missing.iterrows()]
    return out


def _top(scores: pd.Series, top_n: int) -> set:
    order = (-scores).sort_values(kind="mergesort", na_position="last")
    return set(order.index[:top_n])


def rank_stability(crit: pd.DataFrame, weights: dict, perturbation: float, top_n: int) -> float:
    """Smallest top-n overlap share with the base ranking when each weight is scaled by 1 +/- perturbation."""
    if len(crit) == 0:
        return float("nan")
    crit = crit.reset_index(drop=True)
    base = _top(score_candidates(crit, weights)["score"], top_n)
    if not base:
        return float("nan")
    worst = 1.0
    for name in weights:
        for factor in (1 + perturbation, 1 - perturbation):
            w = dict(weights)
            w[name] = weights[name] * factor
            total = sum(w.values())
            w = {k: x / total for k, x in w.items()}
            top = _top(score_candidates(crit, w)["score"], top_n)
            worst = min(worst, len(base & top) / len(base))
    return worst


def indicative_config(unreached_p10: float, unreached_p90: float, charger_class: str, settings: dict) -> dict:
    kw = settings["expected_use"]["standard_kw"][charger_class]
    per_port = kw * settings["gap"]["operating_hours"] * settings["sites"]["target_use"]

    def ports(unreached: float) -> int:
        return max(1, math.ceil(round(unreached / per_port, 9)))

    return {"kw_per_port": kw, "ports_min": ports(unreached_p10), "ports_max": ports(unreached_p90)}
