import pytest

from evidence.wattneed.energy import (
    load_parameters,
    sensitivity,
    simulate_daily_kwh,
    summarise,
    to_class_draws,
)


def _const(v):
    return {"low": v, "mode": v, "high": v, "source": "test", "is_placeholder": False}


def _params():
    seg = {"km_day": _const(30), "kwh_km": _const(0.03), "public_share": _const(0.1)}
    return {"segments": {"e2w": seg}, "shared": {"efficiency": _const(0.9), "pilot_share": _const(1.0)}}


def test_exact_value_with_constant_inputs():
    sim = simulate_daily_kwh({"e2w": 1000}, _params(), 50, seed=1)
    assert abs(sim["kwh_day"] - 100.0).max() < 1e-9      # 1000*30*0.03*0.1/0.9


def test_seed_is_reproducible_and_percentiles_ordered(settings):
    p = load_parameters()
    a = simulate_daily_kwh({"e2w": 1000, "ecar": 100}, p, 500, seed=7)
    b = simulate_daily_kwh({"e2w": 1000, "ecar": 100}, p, 500, seed=7)
    assert a["kwh_day"].equals(b["kwh_day"])
    s = summarise(to_class_draws(a, settings["segment_class"], 2026))
    assert (s["kwh_p10"] <= s["kwh_p50"]).all() and (s["kwh_p50"] <= s["kwh_p90"]).all()


def test_missing_source_is_refused(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("segments: {e2w: {km_day: {low: 1, mode: 1, high: 1, source: '', is_placeholder: false}}}\nshared: {}\n")
    with pytest.raises(ValueError, match="km_day"):
        load_parameters(f)


def test_unordered_range_is_refused(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("segments: {e2w: {km_day: {low: 5, mode: 1, high: 9, source: x, is_placeholder: false}}}\nshared: {}\n")
    with pytest.raises(ValueError, match="km_day"):
        load_parameters(f)


def test_class_draws_contract_and_only_requested_segments(settings):
    p = load_parameters()
    sim = simulate_daily_kwh({"e2w": 1000, "ecar": 100}, p, 20, seed=3)
    assert set(sim["segment"]) == {"e2w", "ecar"}
    cd = to_class_draws(sim, settings["segment_class"], 2030)
    assert list(cd.columns) == ["charger_class", "year", "draw", "kwh_day"]
    assert set(cd["charger_class"]) == {"low_power", "car"} and (cd["year"] == 2030).all()
    assert len(cd) == 2 * 20


def test_unmapped_segment_is_refused(settings):
    sim = simulate_daily_kwh({"e2w": 1000, "ecar": 100}, load_parameters(), 5, seed=3)
    with pytest.raises(ValueError, match="ecar"):
        to_class_draws(sim, {"e2w": "low_power"}, 2030)


def test_sensitivity_sorted_and_omits_constants():
    p = _params()
    p["segments"]["e2w"]["km_day"] = {"low": 10, "mode": 30, "high": 90, "source": "t", "is_placeholder": False}
    sim = simulate_daily_kwh({"e2w": 1000}, p, 300, seed=2)
    s = sensitivity(sim)
    assert list(s["parameter"]) == ["km_day"]
    assert s["abs_spearman"].iloc[0] > 0.9
    p2 = load_parameters()
    s2 = sensitivity(simulate_daily_kwh({"e2w": 1000, "ecar": 100}, p2, 300, seed=2))
    assert s2["abs_spearman"].is_monotonic_decreasing
