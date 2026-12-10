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

# Per-cell demand is not measured: citywide demand is spread to cells by population weight (spec 7.4).
DEMAND_LABEL = "modelled, spread to cells by population weight (an assumption)"

UNVERIFIED_RULE_NOTE = " (rule wording not yet verified against the official text)"

CLASS_LABELS = {"low_power": "Low power (e-2W / e-3W)", "car": "Car", "heavy": "Heavy (bus / goods)"}

RULE_WORDING = {"pass": "Pass", "unknown": "Unknown", "fail_no_listed_station": "No listed station"}

USE_BAND_WORDING = {"very_low": "very low", "low": "low", "moderate": "moderate", "high": "high",
                    "none": "not available"}

REASON_TEXT = {
    "no_demand_inputs": "Demand inputs are missing or the cell is outside data coverage",
    "unverified_supply_in_reach": "Unverified records in reach could change the verdict if they are real",
    "high_need": "High need for this class",
    "no_listed_supply_in_reach": "Low accessibility and no qualified site of any class in the cell",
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


def _get(row, key, default=None):
    try:
        value = row[key]
    except (KeyError, IndexError):
        return default
    return default if value is None or (not isinstance(value, str) and pd.isna(value)) else value


def cell_unknowns(row, completeness, use_on: bool) -> list[str]:
    """What the verdict for this cell and class does not know."""
    out = []
    if pd.isna(_num(row["kwh_p50"])):
        out.append("Demand inputs for this cell are missing.")
    if int(row["n_unverified_reach"]) > 0:
        out.append(f"{int(row['n_unverified_reach'])} unverified record(s) in reach.")
    if bool(_get(row, "unverified_site_in_cell", False)):
        out.append("A listed but unverified record (Tier C, planned, under construction or not operational) "
                   "lies in the cell; it is not counted as supply.")
    n_assumed = int(_get(row, "n_assumed_capacity_reach", 0))
    if n_assumed > 0:
        out.append(f"{n_assumed} qualified site(s) in reach have an assumed capacity (power or port count "
                   "not listed; a default is used).")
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


def new_use_text(value, reach_km: float) -> str:
    """Expected use of one new charger, worded for display.

    The stored value is demand in reach / one charger's daily output and can exceed 1. A charger
    cannot be used more than all day, so above 1 it is shown as 100% (fully used) with the multiple.
    """
    v = _num(value)
    if pd.isna(v):
        return "not available"
    reach = f"demand within {reach_km:g} km"
    if v <= 1:
        return f"{v:.0%} ({reach})"
    return f"100%, fully used: {reach} is {v:.1f}× one charger's daily output"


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


def _numbers(input_row, settings: dict, use_on: bool, need_cut) -> list[str]:
    """The numbers behind the reason codes, each next to the cut-off it was tested against (spec 7.8)."""
    v = settings["verdict"]
    bands = settings["expected_use"]["bands"]
    access = _num(input_row["access"])
    out = [("Accessibility: missing" if pd.isna(access) else f"Accessibility: {access:.3g}")
           + f" (low below {float(v['access_low']):g})"]
    low, high = need_cut if need_cut is not None else (None, None)
    p50 = _kwh(input_row["kwh_p50"])
    if low is None or high is None or pd.isna(_num(low)) or pd.isna(_num(high)):
        out.append(f"Need P50: {p50} kWh/day (need cut-offs not available: no covered cell with demand)")
    else:
        out.append(f"Need P50: {p50} kWh/day (high from {_kwh(high)}, low below {_kwh(low)} kWh/day; "
                   f"quantiles {v['need_high_quantile']:g} and {v['need_low_quantile']:g} over covered cells "
                   "of this class and year)")
    if use_on:
        out.append(f"Expected use: {_pct(input_row['expected_use'])} ({ESTIMATE_LABEL}; very low below "
                   f"{float(bands['very_low']):.1%}, high from {float(bands['moderate']):.0%})")
    return out


def class_summary(verdict_row, input_row, settings: dict, completeness, candidates=None,
                  use_rank: float | None = None, need_cut=None, thresholds_moved: bool = False,
                  rule_unverified: bool = False) -> dict:
    """Everything the card and the brief show for one cell, class and year.

    `need_cut` is the (low, high) need cut-off in kWh/day for this class and year; with
    `thresholds_moved` the stored stability (measured at the pipeline's cut-offs) is not shown.
    """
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
        "need_label": DEMAND_LABEL,
        "numbers": _numbers(input_row, settings, use_on, need_cut),
        "supply": supply_by_tier(input_row),
        "rule": RULE_WORDING.get(input_row["rule_result"], str(input_row["rule_result"]))
                + (UNVERIFIED_RULE_NOTE if rule_unverified else ""),
        "conflict": conflict if isinstance(conflict, str) and conflict else "None",
        "unknowns": cell_unknowns(input_row, completeness, use_on),
        "next_action": NEXT_ACTION[verdict],
        "use_on": use_on,
        "candidates": [],
        "config": None,
    }
    if thresholds_moved:
        out["stability_text"] = "not measured at these thresholds (stability is measured at the pipeline's cut-offs)"
    elif pd.isna(_num(verdict_row.get("stability"))):
        out["stability_text"] = "not measured"
    else:
        out["stability_text"] = f"same verdict in {out['stability']} of demand draws"
    if use_on:
        band = use_band(_num(input_row["expected_use"]), bands)
        out["use_band"] = USE_BAND_WORDING[band]
        out["use_text"] = out["use_band"] if band == "none" else f"{out['use_band']} ({_pct(input_row['expected_use'])})"
        out["use_rank"] = None if use_rank is None or pd.isna(use_rank) else f"{_ordinal(round(use_rank))} percentile"
        out["new_use"] = (new_use_text(input_row["new_charger_use"], settings["gap"]["catchment_km"][cls])
                          if verdict == "build" else None)
    if verdict in ("build", "upgrade"):
        sites = settings["sites"]
        out["candidates"] = ranked_candidates(candidates, verdict_row["cell"], cls, int(verdict_row["year"]),
                                              sites["weights"], int(sites["top_n"]))
        unreached, p10, p50, p90 = (_num(input_row[k]) for k in ("unreached_kwh", "kwh_p10", "kwh_p50", "kwh_p90"))
        if not pd.isna(unreached) and unreached > 0 and p50 > 0:
            # unreached_kwh is at P50 demand; P10 and P90 scale it as the stability check does.
            out["config"] = indicative_config(unreached * p10 / p50, unreached * p90 / p50, cls, settings)
    return out


_CUT_OFFS = [("verdict", "need_high_quantile"), ("verdict", "need_low_quantile"), ("verdict", "access_low"),
             ("expected_use.bands", "very_low"), ("expected_use.bands", "low"), ("expected_use.bands", "moderate")]


def _cut_off(settings: dict, path: str, name: str):
    node = settings
    for part in path.split("."):
        node = node.get(part, {}) if isinstance(node, dict) else {}
    return node.get(name) if isinstance(node, dict) else None


def moved_cut_offs(settings: dict, baseline: dict | None) -> list[dict]:
    """Cut-offs that differ from the pipeline's (`baseline`): name, pipeline value, value now."""
    if baseline is None:
        return []
    out = []
    for path, name in _CUT_OFFS:
        now, then = _cut_off(settings, path, name), _cut_off(baseline, path, name)
        if now != then:
            out.append({"name": name, "pipeline": then, "now": now})
    return out


def _need_cut(thresholds, metrics: dict, cls: str, year: int):
    if thresholds is not None:
        return thresholds.get((cls, int(year)))
    stored = ((metrics.get("need_thresholds") or {}).get(cls) or {}).get(str(int(year)))
    return tuple(stored) if stored else None


def card(cell: str, year: int, verdict_rows: pd.DataFrame, input_rows: pd.DataFrame, candidates,
         metrics: dict, settings: dict, baseline: dict | None = None, thresholds: dict | None = None) -> dict:
    """Headline and per-class summaries for one cell and year. `input_rows` may carry a `use_rank` column.

    `baseline` is the settings the pipeline ran with: when `settings` moves a cut-off away from it, the
    card lists the moved cut-offs and does not quote the stored stability. `thresholds` is the
    (class, year) -> (low, high) need cut-off at `settings`; by default the pipeline's from metrics.
    """
    classes = list(settings["classes"]["must_have"])
    moved = moved_cut_offs(settings, baseline)
    n_unverified_rules = int(metrics.get("n_unverified_rules") or 0)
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
        per_class.append(class_summary(rows.iloc[0], irow, settings, completeness, candidates, rank,
                                       need_cut=_need_cut(thresholds, metrics, cls, year),
                                       thresholds_moved=bool(moved), rule_unverified=n_unverified_rules > 0))
    return {
        "cell": cell,
        "year": int(year),
        "year_label": f"{year} (today)" if int(year) == int(settings["pilot"]["years"][0]) else str(year),
        "headline": head_verdict,
        "headline_label": VERDICT_LABELS.get(head_verdict, "Not available"),
        "classes": per_class,
        "estimate_label": ESTIMATE_LABEL,
        "n_synthetic": int(metrics.get("n_synthetic_records") or 0),
        "n_placeholder_params": int(metrics.get("n_placeholder_params") or 0),
        "n_unverified_rules": n_unverified_rules,
        "thresholds_moved": moved,
        "pilot_name": settings["pilot"]["name"],
    }


PARAMETER_LABELS = {
    "e2w.public_share": "e-2W public-charging share",
    "e3w.public_share": "e-3W public-charging share",
    "ecar.public_share": "e-car public-charging share",
    "ebus.public_share": "e-bus public-charging share",
    "egoods.public_share": "e-goods public-charging share",
    "shared.scrappage_rate": "Annual scrappage rate",
    "shared.pilot_share": "Pilot-area share of RTO demand",
    "shared.efficiency": "Charging efficiency",
}


def parameter_rows(assumptions: dict) -> list[dict]:
    """One row per demand parameter, with `team_range` True where an edge is a team-set range, not a citation."""
    rows = []
    for scope, block in (assumptions.get("parameters") or {}).items():
        groups = block.items() if scope == "segments" else [("shared", block)]
        for group, params in groups:
            for name, p in params.items():
                rows.append({"group": group, "parameter": name, "low": p.get("low"), "mode": p.get("mode"),
                             "high": p.get("high"), "source": p.get("source"),
                             "team_range": bool(p.get("is_placeholder"))
                             or (isinstance(p.get("source"), str) and "PLACEHOLDER" in p["source"])})
    return rows


def team_range_items(assumptions: dict) -> list[tuple[str, str]]:
    """(label, detail) for each parameter whose range is set by the team, for the Modelling assumptions list."""
    out = []
    for r in parameter_rows(assumptions):
        if r["team_range"]:
            key = f"{r['group']}.{r['parameter']}"
            out.append((PARAMETER_LABELS.get(key, key),
                        f"Range {r['low']:g} / {r['mode']:g} / {r['high']:g} (low / most likely / high), sampled in "
                        f"the Monte Carlo run. Basis: {r['source']}."))
    return out


def placeholder_notice(metrics: dict) -> str | None:
    """One warning sentence when a NormCheck rule is unverified; None otherwise. Demand parameters with a
    team-set range are modelling assumptions, disclosed on the Evidence page, not a warning."""
    n_rule = int(metrics.get("n_unverified_rules") or 0)
    if not n_rule:
        return None
    return (f"Unverified rule: {n_rule} NormCheck rule(s) are not yet verified against the official text. "
            "The rule check rests on them; the Evidence page lists each one.")


def assumption_note(metrics: dict) -> str | None:
    """Neutral footnote naming how many demand parameters use a team-set range; None when there are none."""
    n_par = int(metrics.get("n_placeholder_params") or 0)
    if not n_par:
        return None
    return (f"Demand is modelled: {n_par} of its parameters use a team-set range rather than a published figure, "
            "and all parameters are sampled across their ranges (P10 / P50 / P90). The Evidence page lists each "
            "range and its basis under Modelling assumptions.")


def render_brief(cell: str, year: int, verdict_rows, input_rows, candidates, metrics, settings,
                 baseline: dict | None = None, thresholds: dict | None = None) -> str:
    """One-page decision brief for a cell as self-contained HTML (no external resource)."""
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(_TEMPLATES), autoescape=True,
                             trim_blocks=True, lstrip_blocks=True)
    return env.get_template("brief.html.j2").render(
        placeholder_notice=placeholder_notice(metrics),
        assumption_note=assumption_note(metrics),
        **card(cell, year, verdict_rows, input_rows, candidates, metrics, settings, baseline, thresholds))
