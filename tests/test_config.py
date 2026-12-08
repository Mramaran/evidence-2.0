from evidence.config import load_settings


def test_defaults_load():
    s = load_settings()
    assert s["pilot"]["h3_resolution"] == 8
    assert s["pilot"]["years"] == [2026, 2030]
    assert s["expected_use"]["bands"] == {"very_low": 0.02, "low": 0.05, "moderate": 0.15}
    assert abs(sum(s["sites"]["weights"].values()) - 1.0) < 1e-9


def test_shipped_defaults_are_option_b():
    """Team decision 8 Dec (issue #5): expected use is a reported finding, not a verdict input; Relocate is off."""
    s = load_settings()
    assert s["features"]["expected_use"] is False
    assert s["verdict"]["relocate_rings"] == 0
