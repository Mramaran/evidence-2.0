import re

import pandas as pd

from evidence.brief import render_brief
from evidence.sites.score import score_candidates


def test_brief_is_self_contained_and_labelled(brief_fixture):
    html = render_brief(**brief_fixture)
    assert "modelled estimate" in html
    assert "Build" in html
    assert not re.search(r"https?://", html) and "no charger" not in html.lower()


def test_brief_words_rule_result_and_flags_synthetic(brief_fixture):
    html = render_brief(**brief_fixture)
    assert "No listed station" in html
    assert "synthetic" in html.lower()
    assert "fail_no_listed_station" not in html


def test_brief_lists_ranked_candidates_with_contributions(brief_fixture):
    """A synthetic candidate in the brief's cell: its score and each contribution are listed."""
    cell, year = brief_fixture["cell"], brief_fixture["year"]
    crit = pd.DataFrame([
        {"candidate_id": "fuel:0", "kind": "fuel", "name": "Synthetic fuel stop", "lat": 18.51, "lon": 73.85,
         "cell": cell, "target_cell": cell, "unmet_demand": 1.0, "coverage_gap": 1.0, "road_access": None,
         "policy_priority": 0.7, "readiness": 1.0, "cost_risk": 0.0},
    ])
    scored = score_candidates(crit, brief_fixture["settings"]["sites"]["weights"])
    scored["charger_class"] = "car"
    scored["year"] = year
    html = render_brief(**{**brief_fixture, "candidates": scored})
    assert "Synthetic fuel stop" in html
    assert "road_access" in html and "missing" in html.lower()   # missing factor shown, not scored as zero
    assert f"{scored['score'].iloc[0]:.2f}" in html

def test_brief_warns_on_unverified_rule_and_notes_team_ranges(brief_fixture):
    """The exported brief stands alone: it warns on an unverified rule and footnotes team-set ranges."""
    dirty = {**brief_fixture["metrics"], "n_unverified_rules": 1, "n_placeholder_params": 4}
    html = render_brief(**{**brief_fixture, "metrics": dirty})
    assert "Unverified rule" in html and "not yet verified against the official text" in html
    assert "4 of its parameters use a team-set range" in html and "Placeholder" not in html
    clean = {**brief_fixture["metrics"], "n_placeholder_params": 0, "n_unverified_rules": 0}
    html = render_brief(**{**brief_fixture, "metrics": clean})
    assert "Unverified rule" not in html and "team-set range" not in html


def test_brief_gives_the_numbers_behind_the_reasons(brief_fixture):
    """Final review D4 (spec 7.8): accessibility, need and use next to the cut-offs they were tested against."""
    html = render_brief(**brief_fixture)
    access_low = brief_fixture["settings"]["verdict"]["access_low"]
    assert "Numbers behind it" in html and f"(low below {access_low:g})" in html
    assert "Need P50:" in html and "high from" in html and "low below" in html
    assert "very low below 2.0%, high from 15%" in html
    assert "spread to cells by population weight" in html            # final review I6


def test_brief_build_reason_says_qualified(brief_fixture):
    """Final review I5: Build tests qualified sites in the cell, and says so."""
    html = render_brief(**brief_fixture)
    assert "no qualified site of any class in the cell" in html
    assert "no listed site of any class" not in html


def test_brief_marks_moved_thresholds_and_drops_stored_stability(brief_fixture):
    """Final review D1: a brief exported after a slider move says so and does not quote stability."""
    import copy

    live = copy.deepcopy(brief_fixture["settings"])
    live["verdict"]["access_low"] = 0.5
    html = render_brief(**{**brief_fixture, "settings": live}, baseline=brief_fixture["settings"])
    assert "Thresholds moved" in html and "access_low 1.0 → 0.5" in html
    assert "not measured at these thresholds" in html and "of demand draws" not in html
    same = render_brief(**brief_fixture, baseline=brief_fixture["settings"])
    assert "Thresholds moved" not in same and "of demand draws" in same


def test_unknowns_name_unverified_records_in_cell_and_assumed_capacity():
    from evidence.brief import cell_unknowns
    row = {"kwh_p50": 10.0, "n_unverified_reach": 1, "any_unknown_state_reach": False, "rule_result": "pass",
           "expected_use": 0.1, "unverified_site_in_cell": True, "n_assumed_capacity_reach": 2}
    text = " ".join(cell_unknowns(pd.Series(row), 0.9, True))
    assert "listed but unverified record" in text and "2 qualified site(s) in reach have an assumed capacity" in text
    row.update(unverified_site_in_cell=False, n_assumed_capacity_reach=0)
    assert cell_unknowns(pd.Series(row), 0.9, True) == ["1 unverified record(s) in reach."]


def test_new_charger_use_text_caps_at_full_use_and_names_the_reach():
    """Load / supply above 1 is not a utilisation: show 100% (fully used) and the demand multiple."""
    from evidence.brief import new_use_text

    assert new_use_text(0.25, 3.0) == "25% (demand within 3 km)"
    assert new_use_text(1.0, 1.5) == "100% (demand within 1.5 km)"
    assert new_use_text(3.0912, 1.5) == (
        "100%, fully used: demand within 1.5 km is 3.1× one charger's daily output")
    assert new_use_text(float("nan"), 3.0) == "not available"
    assert new_use_text(None, 3.0) == "not available"


def test_brief_shows_oversubscribed_new_charger_as_fully_used(brief_fixture):
    rows = brief_fixture["input_rows"].copy()
    rows["new_charger_use"] = 3.0912
    html = render_brief(**{**brief_fixture, "input_rows": rows})
    assert "fully used" in html and "309%" not in html


def test_brief_uses_palette_colours(brief_fixture):
    """The brief stands alone on any laptop, so it carries the EV-plate-green palette in its own CSS."""
    html = render_brief(**brief_fixture).lower()
    for hex_ in ("#0e1513", "#4f5a56", "#d6dcd8", "#fbefd9", "#7a4205"):
        assert hex_ in html
    assert "#fff8c5" not in html and "#d4a72c" not in html
