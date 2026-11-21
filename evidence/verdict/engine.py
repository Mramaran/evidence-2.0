"""Deterministic verdict decision table (spec 7.8), with confidence and conflict flag.

A verdict describes a cell for one charger class and year. No output here
carries a site identity.
"""
from __future__ import annotations

import h3
import numpy as np
import pandas as pd

from evidence.config import load_settings
from evidence.normcheck.urban_grid import completeness_cap

VERDICT_LABELS: dict[str, str] = {
    "build": "Build",
    "upgrade": "Upgrade",
    "verify_first": "Verify first",
    "relocate": "Relocate (review)",
    "dont_build": "Don't build",
    "not_enough_evidence": "Not enough evidence",
}

HEADLINE_ORDER = ["build", "upgrade", "verify_first", "relocate", "dont_build", "not_enough_evidence"]

_CONF_RANK = {"low": 0, "medium": 1, "high": 2}
_COLUMNS = ["cell", "charger_class", "year", "verdict", "reasons", "confidence", "conflict"]


def need_thresholds(inputs: pd.DataFrame, settings: dict) -> dict[tuple[str, int], tuple[float, float]]:
    """(class, year) -> (low_kwh, high_kwh): quantiles of kwh_p50 over covered cells with demand > 0.

    A (class, year) with no covered cell with demand > 0 gets (nan, nan); every
    covered row of it then has `medium` need, since comparisons with NaN are false.
    """
    v = settings["verdict"]
    q = [v["need_low_quantile"], v["need_high_quantile"]]
    out = {}
    for (cls, year), g in inputs.groupby(["charger_class", "year"], sort=False):
        p50 = g["kwh_p50"].to_numpy(dtype=float)
        keep = _flag(g["in_coverage"]).to_numpy() & (p50 > 0)  # NaN > 0 is False
        if keep.any():
            low, high = np.quantile(p50[keep], q)
            out[(cls, int(year))] = (float(low), float(high))
        else:
            out[(cls, int(year))] = (np.nan, np.nan)
    return out


def conflict_flag(verdict: str, rule_result: str) -> str | None:
    """Disagreement between the demand verdict and the NormCheck rule result."""
    if verdict == "dont_build" and rule_result == "fail_no_listed_station":
        return "Rule requires a station, demand does not justify one"
    if verdict == "build" and rule_result == "pass":
        return "Rule met, demand unmet"
    return None


def headline(verdicts: pd.DataFrame, classes: list[str] | None = None) -> pd.DataFrame:
    """Per cell and year, the most action-demanding verdict over the must-have classes."""
    if classes is None:
        classes = load_settings()["classes"]["must_have"]
    v = verdicts[verdicts["charger_class"].isin(classes)]
    rank = v["verdict"].map({name: i for i, name in enumerate(HEADLINE_ORDER)})
    best = v.assign(_rank=rank).sort_values("_rank", kind="stable")
    best = best.drop_duplicates(["cell", "year"], keep="first")
    # Back to the order cells first appear in the input.
    first_seen = v.drop_duplicates(["cell", "year"])[["cell", "year"]]
    out = first_seen.merge(best[["cell", "year", "verdict"]], on=["cell", "year"], how="left")
    return out.reset_index(drop=True)


def _flag(s: pd.Series) -> pd.Series:
    """Boolean column with missing values read as False."""
    return s.astype("boolean").fillna(False).astype(bool)


def _spread_confidence(p10: float, p90: float, conf: dict) -> str:
    if np.isnan(p10) or np.isnan(p90):
        return "low"  # the range cannot be judged
    if p10 <= 0:
        spread = np.inf if p90 > 0 else 1.0
    else:
        spread = p90 / p10
    if spread > conf["spread_low"]:
        return "low"
    if spread > conf["spread_medium"]:
        return "medium"
    return "high"


def _cap(level: str, ceiling: str) -> str:
    """A cap only lowers."""
    return level if _CONF_RANK[level] <= _CONF_RANK[ceiling] else ceiling


def _first_pass(r, need: str, has_demand: bool, any_site: bool, access_low: float, bands: dict) -> tuple[str, str]:
    """Rules 1-4 and 6 of the decision table; relocate is a second pass over dont_build."""
    access = float(r.access)
    if not has_demand:
        return "not_enough_evidence", "no_demand_inputs"
    if r.n_qualified_reach == 0 and r.n_unverified_reach > 0 and need != "low":
        return "verify_first", "unverified_supply_in_reach"
    if need == "high" and access < access_low and not any_site:
        return "build", "high_need|no_listed_supply_in_reach"
    extend = need in ("high", "medium") and access < access_low and any_site
    busy = float(r.expected_use) >= bands["moderate"]  # NaN is never busy
    if extend or busy:
        codes = (["extend_existing_site"] if extend else []) + (["high_expected_use"] if busy else [])
        return "upgrade", "|".join(codes)
    if need == "low":
        return "dont_build", "low_need"
    if access >= access_low:
        return "dont_build", "need_served"
    return "dont_build", "need_below_build_threshold"


def decide(inputs: pd.DataFrame, settings: dict, completeness: float | None, thresholds: dict | None = None) -> pd.DataFrame:
    """Verdict per row of `verdict_inputs`, in input order (the `verdicts` contract without `stability`)."""
    if thresholds is None:
        thresholds = need_thresholds(inputs, settings)
    v = settings["verdict"]
    bands = settings["expected_use"]["bands"]
    access_low = v["access_low"]
    rings = int(v["relocate_rings"])
    comp_cap = completeness_cap(completeness, settings)
    has_tier_a = "n_tier_a_reach" in inputs.columns

    covered = _flag(inputs["in_coverage"]).to_numpy()
    site_in_cell = _flag(inputs["site_in_cell"]).to_numpy()
    other_site = _flag(inputs["other_class_site_in_cell"]).to_numpy()
    unknown_state = _flag(inputs["any_unknown_state_reach"]).to_numpy()

    verdicts, reasons = [], []
    rows = list(inputs.itertuples(index=False))
    for i, r in enumerate(rows):
        low_kwh, high_kwh = thresholds.get((r.charger_class, int(r.year)), (np.nan, np.nan))
        p50 = float(r.kwh_p50)
        need = "high" if p50 >= high_kwh else "low" if p50 < low_kwh else "medium"
        verdict, reason = _first_pass(
            r, need, covered[i] and not np.isnan(p50), site_in_cell[i] or other_site[i], access_low, bands
        )
        verdicts.append(verdict)
        reasons.append(reason)

    # Second pass: a would-be dont_build becomes relocate when a nearby cell is build.
    builds = {(r.cell, r.charger_class, r.year) for r, verdict in zip(rows, verdicts) if verdict == "build"}
    for i, r in enumerate(rows):
        if verdicts[i] != "dont_build" or not (r.n_qualified_reach > 0 and float(r.expected_use) < bands["very_low"]):
            continue
        if any((c, r.charger_class, r.year) in builds for c in h3.grid_disk(r.cell, rings)):
            verdicts[i] = "relocate"
            reasons[i] = "very_low_expected_use|build_cell_nearby"

    conf = v["confidence"]
    confidence, conflict = [], []
    for i, r in enumerate(rows):
        level = _spread_confidence(float(r.kwh_p10), float(r.kwh_p90), conf)
        supply_based = verdicts[i] in ("upgrade", "relocate") or reasons[i] == "need_served"
        if verdicts[i] == "build":
            level = _cap(level, comp_cap)
        if supply_based and unknown_state[i]:
            level = _cap(level, "medium")
        if supply_based and has_tier_a and r.n_qualified_reach > 0 and r.n_tier_a_reach == 0:
            level = _cap(level, "medium")
        confidence.append(level)
        conflict.append(conflict_flag(verdicts[i], r.rule_result))

    out = pd.DataFrame(
        {
            "cell": inputs["cell"].to_numpy(),
            "charger_class": inputs["charger_class"].to_numpy(),
            "year": inputs["year"].to_numpy(),
            "verdict": verdicts,
            "reasons": reasons,
            "confidence": confidence,
            "conflict": pd.Series(conflict, dtype=object).to_numpy(),
        },
        index=inputs.index,
    )
    return out[_COLUMNS]
