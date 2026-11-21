"""Cell card content and the one-page decision brief (spec 7.11, cell card and export).

The same card content feeds the Pune page and the exported brief. A verdict
describes a cell: nothing here carries a site identity or a station name.
"""
from __future__ import annotations

from pathlib import Path

import jinja2
import pandas as pd

from evidence.gap.expected_use import use_band
from evidence.sites.score import indicative_config
from evidence.verdict.engine import VERDICT_LABELS, headline

ESTIMATE_LABEL = "modelled estimate"

CLASS_LABELS = {"low_power": "Low power (e-2W / e-3W)", "car": "Car", "heavy": "Heavy (bus / goods)"}

RULE_WORDING = {"pass": "Pass", "unknown": "Unknown", "fail_no_listed_station": "No listed station"}

USE_BAND_WORDING = {"very_low": "very low", "low": "low", "moderate": "moderate", "high": "high",
                    "none": "not available"}

REASON_TEXT = {
    "no_demand_inputs": "Demand inputs are missing or the cell is outside data coverage",
    "unverified_supply_in_reach": "Unverified records in reach could change the verdict if they are real",
    "high_need": "High need for this class",
    "no_listed_supply_in_reach": "Low accessibility and no listed site of any class in the cell",
    "extend_existing_site": "A listed site of another class in the cell could be extended",
    "high_expected_use": "Expected use of supply in reach is high (modelled estimate)",
    "low_need": "Low need for this class",
    "need_served": "Need already served by supply in reach",
    "need_below_build_threshold": "Need is below the Build threshold",
    "very_low_expected_use": "Expected use of supply in reach is very low (modelled estimate)",
    "build_cell_nearby": "A nearby cell is Build",
}

NEXT_ACTION = {
    "build": "Shortlist the ranked candidate sites and check land and grid connection on site.",
    "upgrade": "Check whether the listed site in or near the cell can take more ports or more power.",
    "verify_first": "Verify the unverified records in reach (site visit or operator call), then re-run.",
    "relocate": "Review the low-use supply in reach for relocation toward the nearby Build cell.",
    "dont_build": "No investment indicated now; re-check when demand inputs are updated.",
    "not_enough_evidence": "Collect the missing demand inputs for this cell, then re-run.",
}

_TEMPLATES = Path(__file__).resolve().parent / "templates"


def _num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def supply_by_tier(row) -> dict[str, int]:
    """Supply in reach of the cell for its class: qualified Tier A, qualified Tier B, unverified records.

    Tier D records have no location and are never in reach.
    """
    n_qual = int(row["n_qualified_reach"])
    n_a = int(row["n_tier_a_reach"]) if "n_tier_a_reach" in row and not pd.isna(row["n_tier_a_reach"]) else None
    out = {}
    if n_a is None:
        out["Qualified (Tier A or B)"] = n_qual
    else:
        out["Tier A"] = n_a
        out["Tier B"] = n_qual - n_a
    out["Unverified (Tier C, or not operational)"] = int(row["n_unverified_reach"])
    return out


def cell_unknowns(row, completeness, use_on: bool) -> list[str]:
    """What the verdict for this cell and class does not know."""
    out = []
    if pd.isna(_num(row["kwh_p50"])):
        out.append("Demand inputs for this cell are missing.")
    if int(row["n_unverified_reach"]) > 0:
        out.append(f"{int(row['n_unverified_reach'])} unverified record(s) in reach.")
    if bool(row["any_unknown_state_reach"]):
        out.append("The operating state of a qualified site in reach is unknown.")
    if row["rule_result"] == "unknown":
        out.append("Rule check unknown: the square holds only unverified records.")
    if use_on and pd.isna(_num(row["expected_use"])):
        out.append("Expected use of supply in reach is not available (no qualified supply in reach).")
    if completeness is None or pd.isna(completeness):
        out.append("Register completeness could not be estimated.")
    return out


def _pct(value) -> str:
    v = _num(value)
    return "not available" if pd.isna(v) else f"{v:.0%}"


def _ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _kwh(value) -> str:
    v = _num(value)
    return "missing" if pd.isna(v) else f"{v:,.0f}"


def ranked_candidates(candidates: pd.DataFrame, cell: str, charger_class: str, year: int,
                      weights: dict, top_n: int) -> list[dict]:
    """Candidates for this target cell, class and year, best score first, with each contribution."""
    if candidates is None or len(candidates) == 0:
        return []
    c = candidates[(candidates["target_cell"] == cell) & (candidates["charger_class"] == charger_class)
                   & (candidates["year"].astype(int) == int(year))]
    c = c.sort_values("score", ascending=False, kind="mergesort", na_position="last").head(top_n)
    out = []
    for _, r in c.iterrows():
        missing = [m for m in str(r.get("missing") or "").split("|") if m and m != "nan"]
        out.append({
            "kind": r["kind"],
            "name": r["name"] if isinstance(r["name"], str) and r["name"] else "(unnamed)",
            "score": _num(r["score"]),
            "contributions": [{"criterion": n, "value": _num(r.get(f"contrib_{n}")), "missing": n in missing}
                              for n in weights],
        })
    return out


def class_summary(verdict_row, input_row, settings: dict, completeness, candidates=None,
                  use_rank: float | None = None) -> dict:
    """Everything the card and the brief show for one cell, class and year."""
    cls = verdict_row["charger_class"]
    verdict = verdict_row["verdict"]
    use_on = bool(settings["features"]["expected_use"])
    bands = settings["expected_use"]["bands"]
    reasons = [c for c in str(verdict_row["reasons"] or "").split("|") if c]
    conflict = verdict_row.get("conflict")
    out = {
        "charger_class": cls,
        "class_label": CLASS_LABELS.get(cls, cls),
        "verdict": verdict,
        "verdict_label": VERDICT_LABELS[verdict],
        "reasons": [REASON_TEXT.get(c, c) for c in reasons],
        "confidence": verdict_row["confidence"],
        "stability": _pct(verdict_row.get("stability")),
        "need": f"{_kwh(input_row['kwh_p10'])} – {_kwh(input_row['kwh_p50'])} – {_kwh(input_row['kwh_p90'])} kWh/day",
        "supply": supply_by_tier(input_row),
        "rule": RULE_WORDING.get(input_row["rule_result"], str(input_row["rule_result"])),
        "conflict": conflict if isinstance(conflict, str) and conflict else "None",
        "unknowns": cell_unknowns(input_row, completeness, use_on),
        "next_action": NEXT_ACTION[verdict],
        "use_on": use_on,
        "candidates": [],
        "config": None,
    }
    if use_on:
        band = use_band(_num(input_row["expected_use"]), bands)
        out["use_band"] = USE_BAND_WORDING[band]
        out["use_text"] = out["use_band"] if band == "none" else f"{out['use_band']} ({_pct(input_row['expected_use'])})"
        out["use_rank"] = None if use_rank is None or pd.isna(use_rank) else f"{_ordinal(round(use_rank))} percentile"
        out["new_use"] = _pct(input_row["new_charger_use"]) if verdict == "build" else None
    if verdict in ("build", "upgrade"):
        sites = settings["sites"]
        out["candidates"] = ranked_candidates(candidates, verdict_row["cell"], cls, int(verdict_row["year"]),
                                              sites["weights"], int(sites["top_n"]))
        unreached, p10, p50, p90 = (_num(input_row[k]) for k in ("unreached_kwh", "kwh_p10", "kwh_p50", "kwh_p90"))
        if not pd.isna(unreached) and unreached > 0 and p50 > 0:
            # unreached_kwh is at P50 demand; P10 and P90 scale it as the stability check does.
            out["config"] = indicative_config(unreached * p10 / p50, unreached * p90 / p50, cls, settings)
    return out


def card(cell: str, year: int, verdict_rows: pd.DataFrame, input_rows: pd.DataFrame, candidates,
         metrics: dict, settings: dict) -> dict:
    """Headline and per-class summaries for one cell and year. `input_rows` may carry a `use_rank` column."""
    classes = list(settings["classes"]["must_have"])
    v = verdict_rows[(verdict_rows["cell"] == cell) & (verdict_rows["year"].astype(int) == int(year))]
    vi = input_rows[(input_rows["cell"] == cell) & (input_rows["year"].astype(int) == int(year))]
    vi = vi.drop_duplicates("charger_class").set_index("charger_class")
    completeness = (metrics.get("completeness") or {}).get("completeness_upper")
    head = headline(v, classes)
    head_verdict = head["verdict"].iloc[0] if len(head) else None
    per_class = []
    for cls in classes + [c for c in v["charger_class"].unique() if c not in classes]:
        rows = v[v["charger_class"] == cls]
        if rows.empty or cls not in vi.index:
            continue
        irow = vi.loc[cls]
        rank = irow["use_rank"] if "use_rank" in irow.index else None
        per_class.append(class_summary(rows.iloc[0], irow, settings, completeness, candidates, rank))
    return {
        "cell": cell,
        "year": int(year),
        "year_label": f"{year} (today)" if int(year) == int(settings["pilot"]["years"][0]) else str(year),
        "headline": head_verdict,
        "headline_label": VERDICT_LABELS.get(head_verdict, "Not available"),
        "classes": per_class,
        "estimate_label": ESTIMATE_LABEL,
        "n_synthetic": int(metrics.get("n_synthetic_records") or 0),
        "pilot_name": settings["pilot"]["name"],
    }


def render_brief(cell: str, year: int, verdict_rows, input_rows, candidates, metrics, settings) -> str:
    """One-page decision brief for a cell as self-contained HTML (no external resource)."""
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(_TEMPLATES), autoescape=True,
                             trim_blocks=True, lstrip_blocks=True)
    return env.get_template("brief.html.j2").render(
        **card(cell, year, verdict_rows, input_rows, candidates, metrics, settings))
