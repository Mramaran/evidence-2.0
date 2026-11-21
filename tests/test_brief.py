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
