import math

import h3
import pandas as pd

from evidence.sites.screener import load_categories, screen_proposal

_KEYS = ["cell", "verdict", "verdict_label", "expected_use_band", "new_charger_use",
         "rule_result", "conflict", "category_note"]


def _frames(cell, verdict="build", use=0.08, rule="fail_no_listed_station"):
    v = pd.DataFrame([{"cell": cell, "charger_class": "car", "year": 2026, "verdict": verdict, "conflict": None}])
    vi = pd.DataFrame([{"cell": cell, "charger_class": "car", "year": 2026,
                        "new_charger_use": use, "rule_result": rule}])
    return v, vi


CATS = {"government": "note g", "fuel": "note f", "parking": "note p", "other": "note o"}


def test_inside_and_outside(settings):
    cell = h3.latlng_to_cell(18.51, 73.85, 8)
    v, vi = _frames(cell)
    r = screen_proposal(18.51, 73.85, "fuel", "car", 2026, v, vi, settings, CATS)
    assert r["in_pilot"] and r["verdict_label"] == "Build" and r["expected_use_band"] == "moderate"
    assert r["estimate_label"] == "modelled estimate" and r["category_note"] == "note f"
    out = screen_proposal(28.61, 77.21, "fuel", "car", 2026, v, vi, settings, CATS)
    assert out["in_pilot"] is False and out["verdict"] is None
    assert all(out[k] is None for k in _KEYS)


def test_in_pilot_is_python_bool(settings):
    cell = h3.latlng_to_cell(18.51, 73.85, 8)
    v, vi = _frames(cell)
    r = screen_proposal(18.51, 73.85, "fuel", "car", 2026, v, vi, settings, CATS)
    assert type(r["in_pilot"]) is bool


def test_missing_class_year_row_is_in_pilot_with_none_results(settings):
    cell = h3.latlng_to_cell(18.51, 73.85, 8)
    v, vi = _frames(cell)
    r = screen_proposal(18.51, 73.85, "fuel", "car", 2030, v, vi, settings, CATS)
    assert r["in_pilot"] is True and r["cell"] == cell
    assert all(r[k] is None for k in _KEYS if k != "cell")


def test_nan_use_gives_none_band_and_conflict_flag(settings):
    cell = h3.latlng_to_cell(18.51, 73.85, 8)
    v, vi = _frames(cell, verdict="dont_build", use=float("nan"))
    r = screen_proposal(18.51, 73.85, "fuel", "car", 2026, v, vi, settings, CATS)
    assert r["expected_use_band"] == "none"
    assert r["conflict"] == "Rule requires a station, demand does not justify one"


def test_unknown_category_has_no_note(settings):
    cell = h3.latlng_to_cell(18.51, 73.85, 8)
    v, vi = _frames(cell)
    r = screen_proposal(18.51, 73.85, "mall", "car", 2026, v, vi, settings, CATS)
    assert r["category_note"] is None


def test_load_categories_carry_official_category_notes():
    cats = load_categories()
    assert set(cats) == {"government", "fuel", "parking", "other"}
    assert all("PLACEHOLDER" not in n and "Category" in n for n in cats.values())
    assert cats["government"].startswith("Category A")
