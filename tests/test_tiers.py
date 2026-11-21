from datetime import date

from evidence.truecount.dedup import candidate_pairs, cluster_sites, match_pairs
from evidence.truecount.normalise import validate_coords
from evidence.truecount.tiers import build_sites, classify_charger


def _sites(tiny_records, tiny_boundary, settings):
    r = validate_coords(tiny_records, tiny_boundary)
    p = match_pairs(candidate_pairs(r, 500), settings)
    return r, build_sites(r, cluster_sites(r, p[p["is_match"]]), settings, date(2026, 11, 21))


def test_tiers_and_qualification(tiny_records, tiny_boundary, settings):
    r, s = _sites(tiny_records, tiny_boundary, settings)
    by_name = s.set_index("name")
    assert by_name.loc["Alpha Charge Hub", "tier"] == "A" and by_name.loc["Alpha Charge Hub", "qualified"]
    assert by_name.loc["Beta Point", "tier"] == "B"
    assert by_name.loc["Gamma", "tier"] == "D" and not by_name.loc["Gamma", "qualified"]
    assert by_name.loc["Delta", "tier"] == "D"
    assert not by_name.loc["Epsilon", "qualified"]          # planned
    assert by_name.loc["Gamma", "cell"] != by_name.loc["Gamma", "cell"]  # NaN


def test_class_and_capacity(tiny_records, tiny_boundary, settings):
    _, s = _sites(tiny_records, tiny_boundary, settings)
    a = s.set_index("name").loc["Alpha Charge Hub"]
    assert a["charger_class"] == "car" and a["capacity_kw"] == 30 and not a["capacity_assumed"]
    b = s.set_index("name").loc["Beta Point"]
    assert b["charger_class"] == "low_power"


def test_unknown_power_is_not_zero(settings):
    assert classify_charger(float("nan"), "", settings) == "unknown"


def test_unknown_class_keeps_capacity_nan_and_assumed_default(tiny_records, tiny_boundary, settings):
    _, s = _sites(tiny_records, tiny_boundary, settings)
    e = s.set_index("name").loc["Epsilon"]
    assert e["charger_class"] == "unknown" and e["capacity_kw"] != e["capacity_kw"]
    assert not e["capacity_assumed"]
    assert classify_charger(float("nan"), "ccs2", settings) == "car"


def test_stale_single_source_is_tier_c_and_missing_date_is_not_stale(tiny_records, tiny_boundary, settings):
    import pandas as pd
    recs = tiny_records.copy()
    recs.loc[recs["record_id"] == "osm:2", "last_updated"] = pd.Timestamp("2020-01-01")
    _, s = _sites(recs, tiny_boundary, settings)
    assert s.set_index("name").loc["Beta Point", "tier"] == "C"
    recs.loc[recs["record_id"] == "osm:2", "last_updated"] = pd.NaT
    _, s = _sites(recs, tiny_boundary, settings)
    assert s.set_index("name").loc["Beta Point", "tier"] == "B"
