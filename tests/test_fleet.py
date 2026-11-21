import pandas as pd, pytest
from evidence.wattneed.fleet import validate_registrations, active_fleet

def _reg(rows):
    return pd.DataFrame(rows, columns=["rto_code", "state", "month", "segment", "registrations"])

def test_gap_months_are_imputed():
    out = validate_registrations(_reg([["MH12", "MH", "2026-01", "e2w", 10], ["MH12", "MH", "2026-03", "e2w", 30]]))
    feb = out[out["month"] == "2026-02"].iloc[0]
    assert feb["registrations"] == 0 and feb["imputed"]

def test_rejects_bad_rows():
    with pytest.raises(ValueError): validate_registrations(_reg([["MH12", "MH", "2026-01", "tractor", 1]]))
    with pytest.raises(ValueError): validate_registrations(_reg([["MH12", "MH", "2026-01", "e2w", -1]]))

def test_active_fleet_no_scrappage_is_cumulative():
    reg = validate_registrations(_reg([["MH12", "MH", "2025-11", "e2w", 100], ["MH12", "MH", "2026-11", "e2w", 50]]))
    assert active_fleet(reg, "2026-11", 0.0)["e2w"] == 150
    assert abs(active_fleet(reg, "2026-11", 0.1)["e2w"] - (100 * 0.9 + 50)) < 1e-6
