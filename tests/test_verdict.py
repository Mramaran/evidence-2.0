import h3
import numpy as np
import pandas as pd

from evidence.verdict.engine import VERDICT_LABELS, conflict_flag, decide, headline, need_thresholds

BASE = dict(charger_class="car", year=2026, in_coverage=True, kwh_p10=80.0, kwh_p50=100.0, kwh_p90=120.0,
            access=0.0, n_qualified_reach=0, n_unverified_reach=0, site_in_cell=False,
            other_class_site_in_cell=False, any_unknown_state_reach=False, expected_use=np.nan,
            new_charger_use=0.1, unreached_kwh=100.0, rule_result="fail_no_listed_station")
TH = {("car", 2026): (30.0, 90.0)}


def _run(settings, rows, completeness=0.9):
    c0 = h3.latlng_to_cell(18.51, 73.85, 8)
    ring = [c for c in h3.grid_disk(c0, 1) if c != c0]  # h3 4.x returns a list (ruling R2)
    cells = [c0] + ring
    df = pd.DataFrame([{**BASE, **r, "cell": cells[i]} for i, r in enumerate(rows)])
    return decide(df, settings, completeness, thresholds=TH)


def test_each_verdict(settings):
    out = _run(settings, [
        {},                                                                    # build
        {"in_coverage": False},                                                # not enough evidence
        {"n_unverified_reach": 2},                                             # verify first
        {"other_class_site_in_cell": True},                                    # upgrade
        {"access": 40.0, "n_qualified_reach": 3, "expected_use": 0.01, "kwh_p50": 20.0},  # relocate (next to a build)
        {"kwh_p50": 20.0},                                                     # don't build
    ])
    assert list(out["verdict"]) == ["build", "not_enough_evidence", "verify_first", "upgrade", "relocate", "dont_build"]
    assert list(out["reasons"]) == [
        "high_need|no_listed_supply_in_reach", "no_demand_inputs", "unverified_supply_in_reach",
        "extend_existing_site", "very_low_expected_use|build_cell_nearby", "low_need",
    ]
    assert list(out.columns) == ["cell", "charger_class", "year", "verdict", "reasons", "confidence", "conflict"]


def test_relocate_needs_a_build_neighbour(settings):
    out = _run(settings, [{"kwh_p50": 20.0}, {"access": 40.0, "n_qualified_reach": 3, "expected_use": 0.01, "kwh_p50": 20.0}])
    assert list(out["verdict"]) == ["dont_build", "dont_build"]


def test_relocate_rings_zero_disables_relocate(settings):
    settings["verdict"]["relocate_rings"] = 0
    out = _run(settings, [{}, {"access": 40.0, "n_qualified_reach": 3, "expected_use": 0.01, "kwh_p50": 20.0}])
    assert list(out["verdict"]) == ["build", "dont_build"]


def test_missing_demand_is_not_enough_evidence(settings):
    out = _run(settings, [{"kwh_p50": np.nan}])
    assert out["verdict"].iloc[0] == "not_enough_evidence"


def test_verify_first_skipped_when_need_low(settings):
    out = _run(settings, [{"n_unverified_reach": 2, "kwh_p50": 20.0}])
    assert out["verdict"].iloc[0] == "dont_build"


def test_upgrade_on_high_expected_use(settings):
    out = _run(settings, [{"access": 40.0, "n_qualified_reach": 3, "expected_use": 0.2, "kwh_p50": 20.0}])
    assert out["verdict"].iloc[0] == "upgrade" and out["reasons"].iloc[0] == "high_expected_use"


def test_dont_build_reasons(settings):
    out = _run(settings, [
        {"kwh_p50": 20.0},                                        # low need
        {"access": 40.0, "n_qualified_reach": 3},                 # high need, served
        {"kwh_p50": 50.0},                                        # medium need, low access, no site
    ])
    assert list(out["verdict"]) == ["dont_build", "dont_build", "dont_build"]
    assert list(out["reasons"]) == ["low_need", "need_served", "need_below_build_threshold"]


def test_build_confidence_capped_by_completeness(settings):
    assert _run(settings, [{}], completeness=0.9)["confidence"].iloc[0] == "high"
    assert _run(settings, [{}], completeness=0.4)["confidence"].iloc[0] == "low"
    assert _run(settings, [{}], completeness=None)["confidence"].iloc[0] == "low"


def test_confidence_from_spread(settings):
    out = _run(settings, [
        {"kwh_p10": 20.0, "kwh_p90": 120.0},   # spread 6.0 -> medium (not above spread_low)
        {"kwh_p10": 10.0, "kwh_p90": 120.0},   # spread 12 -> low
        {"kwh_p10": 0.0, "kwh_p90": 120.0},    # p10 = 0 with p90 > 0 -> inf -> low
        {"kwh_p10": 0.0, "kwh_p90": 0.0},      # 0 / 0 -> 1.0 -> high
    ])
    assert list(out["confidence"]) == ["medium", "low", "low", "high"]


def test_unknown_state_caps_upgrade_and_served_at_medium(settings):
    out = _run(settings, [
        {"other_class_site_in_cell": True, "any_unknown_state_reach": True},                   # upgrade
        {"access": 40.0, "n_qualified_reach": 3, "any_unknown_state_reach": True},             # need_served
        {"kwh_p50": 20.0, "any_unknown_state_reach": True},                                    # low_need: no cap
    ])
    assert list(out["verdict"]) == ["upgrade", "dont_build", "dont_build"]
    assert list(out["confidence"]) == ["medium", "medium", "high"]


def test_no_tier_a_in_reach_caps_at_medium(settings):
    served = {"access": 40.0, "n_qualified_reach": 3}
    out = _run(settings, [{**served, "n_tier_a_reach": 0}, {**served, "n_tier_a_reach": 2}])
    assert list(out["reasons"]) == ["need_served", "need_served"]
    assert list(out["confidence"]) == ["medium", "high"]
    # Without the column the cap is skipped.
    assert _run(settings, [served])["confidence"].iloc[0] == "high"


def test_conflicts_labels_and_no_station_identity(settings):
    assert conflict_flag("dont_build", "fail_no_listed_station").startswith("Rule requires")
    assert conflict_flag("build", "pass") == "Rule met, demand unmet"
    assert conflict_flag("build", "fail_no_listed_station") is None
    assert VERDICT_LABELS["relocate"] == "Relocate (review)"
    assert "site_id" not in _run(settings, [{}]).columns


def test_conflict_column(settings):
    out = _run(settings, [{"rule_result": "pass"}, {"kwh_p50": 20.0}])
    assert out["conflict"].iloc[0] == "Rule met, demand unmet"
    assert out["conflict"].iloc[1] == "Rule requires a station, demand does not justify one"


def test_headline_takes_most_demanding():
    v = pd.DataFrame({"cell": ["x", "x"], "year": [2026, 2026], "charger_class": ["car", "low_power"], "verdict": ["dont_build", "upgrade"]})
    assert headline(v)["verdict"].iloc[0] == "upgrade"


def test_headline_ignores_stretch_class():
    v = pd.DataFrame({"cell": ["x", "x", "x"], "year": [2026] * 3,
                      "charger_class": ["car", "low_power", "heavy"], "verdict": ["dont_build", "relocate", "build"]})
    h = headline(v)
    assert list(h.columns) == ["cell", "year", "verdict"]
    assert h["verdict"].iloc[0] == "relocate"


def test_need_thresholds(settings):
    df = pd.DataFrame({
        "charger_class": ["car"] * 5 + ["low_power"] * 2,
        "year": [2026] * 7,
        "in_coverage": [True, True, True, True, False, True, False],
        "kwh_p50": [0.0, 10.0, 20.0, 30.0, 1000.0, 0.0, 5.0],
    })
    th = need_thresholds(df, settings)
    lo, hi = th[("car", 2026)]
    expected = np.quantile([10.0, 20.0, 30.0], [settings["verdict"]["need_low_quantile"], settings["verdict"]["need_high_quantile"]])
    assert np.allclose([lo, hi], expected)
    assert all(np.isnan(th[("low_power", 2026)]))


def test_no_thresholds_means_medium_need(settings):
    df = pd.DataFrame([{**BASE, "cell": h3.latlng_to_cell(18.51, 73.85, 8)}])
    out = decide(df, settings, 0.9, thresholds={})
    assert out["verdict"].iloc[0] == "dont_build"
    assert out["reasons"].iloc[0] == "need_below_build_threshold"
