"""Proposal screener: the verdict and modelled use for a proposed site's cell."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from evidence.gap.expected_use import use_band
from evidence.geo import cell_of
from evidence.verdict.engine import VERDICT_LABELS, conflict_flag

_ROOT = Path(__file__).resolve().parent.parent.parent
_RESULT_KEYS = ["verdict", "verdict_label", "expected_use_band", "new_charger_use",
                "rule_result", "conflict", "category_note"]


def load_categories(path: str = "config/pm_edrive.yaml") -> dict:
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = _ROOT / p
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def screen_proposal(lat: float, lon: float, site_category: str, charger_class: str, year: int,
                    verdicts: pd.DataFrame, verdict_inputs: pd.DataFrame, settings: dict,
                    categories: dict) -> dict:
    cell = cell_of(lat, lon, settings["pilot"]["h3_resolution"])
    out = {"in_pilot": False, "cell": None, "estimate_label": "modelled estimate"}
    out.update({k: None for k in _RESULT_KEYS})
    if cell not in set(verdicts["cell"]):
        return out
    out["in_pilot"] = True
    out["cell"] = cell

    def pick(df):
        m = (df["cell"] == cell) & (df["charger_class"] == charger_class) & (df["year"] == year)
        return df[m].iloc[0] if m.any() else None

    v, vi = pick(verdicts), pick(verdict_inputs)
    if v is None or vi is None:
        return out
    use = float(vi["new_charger_use"])
    out["verdict"] = v["verdict"]
    out["verdict_label"] = VERDICT_LABELS[v["verdict"]]
    out["new_charger_use"] = use
    out["expected_use_band"] = use_band(use, settings["expected_use"]["bands"])
    out["rule_result"] = vi["rule_result"]
    out["conflict"] = conflict_flag(v["verdict"], vi["rule_result"])
    out["category_note"] = categories.get(site_category)
    return out
