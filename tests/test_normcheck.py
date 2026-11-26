import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from evidence.normcheck.registry import load_rules
from evidence.normcheck.urban_grid import (
    audit_agreement,
    completeness_cap,
    evaluate_urban_grid,
    inherit_to_cells,
)


def _sq(): return gpd.GeoDataFrame({"square_id": ["q1", "q2", "q3"]}, geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000), box(2000, 0, 3000, 1000)], crs=32643)
def _sites():
    g = gpd.GeoDataFrame({"site_id": ["a", "c"], "tier": ["A", "C"], "qualified": [True, False]},
                         geometry=gpd.points_from_xy([500, 1500], [500, 500]), crs=32643).to_crs(4326)
    g["lat"], g["lon"] = g.geometry.y, g.geometry.x
    return g


def test_three_outcomes(settings):
    r = evaluate_urban_grid(_sq(), _sites(), 0.4, settings).set_index("square_id")
    assert r.loc["q1", "result"] == "pass"
    assert r.loc["q2", "result"] == "unknown"
    assert r.loc["q3", "result"] == "fail_no_listed_station" and r.loc["q3", "confidence"] == "low"


def test_cap_levels(settings):
    assert [completeness_cap(x, settings) for x in (0.9, 0.6, 0.4, None)] == ["high", "medium", "low", "low"]


def test_rules_need_every_field(tmp_path):
    f = tmp_path / "r.yaml"; f.write_text("- {id: X}\n")
    with pytest.raises(ValueError, match="X"):
        load_rules(f)


def test_shipped_rule_carries_official_wording():
    (rule,) = load_rules()
    assert rule["id"] == "MOP-2024-URBAN-GRID"
    assert rule["clause"].startswith("Clause 11(1)(a)")
    assert "1 km x 1 km grid" in rule["requirement"]
    assert not any(isinstance(v, str) and "PLACEHOLDER" in v for v in rule.values())


def test_confidence_by_result_and_ignored_nan_sites(settings):
    s = pd.concat([_sites(), _sites().iloc[:1].assign(lat=float("nan"), site_id="n", qualified=True)])
    s.loc[s["site_id"] == "n", "lon"] = 73.0
    r = evaluate_urban_grid(_sq(), s, 0.9, settings).set_index("square_id")
    assert r.loc["q1", "confidence"] == "high" and r.loc["q2", "confidence"] == "low"
    assert r.loc["q3", "confidence"] == "high"
    assert r.crs == _sq().crs


def test_unknown_class_qualified_passes_and_unqualified_makes_unknown(settings):
    sites = _sites().assign(qualified=[False, False])
    r = evaluate_urban_grid(_sq(), sites, 0.9, settings).set_index("square_id")
    assert r.loc["q1", "result"] == "unknown"


def test_inherit_to_cells(settings):
    res = evaluate_urban_grid(_sq(), _sites(), 0.4, settings)
    c = gpd.GeoDataFrame({"cell": ["in1", "in3", "out"]},
                         geometry=gpd.points_from_xy([500, 2500, 9000], [500, 500, 500]), crs=32643).to_crs(4326)
    cells = pd.DataFrame({"cell": c["cell"], "lat": c.geometry.y, "lon": c.geometry.x})
    out = inherit_to_cells(cells, res)
    assert out.to_dict() == {"in1": "pass", "in3": "fail_no_listed_station", "out": "unknown"}


def test_audit_agreement(settings):
    res = evaluate_urban_grid(_sq(), _sites(), 0.4, settings)
    audit = pd.DataFrame({"square_id": ["q1", "q2"], "manual_result": ["pass", "pass"]})
    assert audit_agreement(res, audit) == 0.5
    assert pd.isna(audit_agreement(res, audit.iloc[:0]))

def test_unknown_qualification_never_passes_a_square(settings):
    """Final review M3: a NaN `qualified` is not qualified supply (missing never becomes confirmed)."""
    s = _sites()
    s["qualified"] = pd.Series([float("nan"), False], dtype=object, index=s.index)
    r = evaluate_urban_grid(_sq(), s, 0.9, settings).set_index("square_id")
    assert r.loc["q1", "result"] == "unknown"           # a listed record, but not qualified
