import pandas as pd

from evidence.truecount.completeness import (
    capture_recapture,
    register_completeness,
    sample_pairs,
)


def test_capture_recapture_numbers():
    out = capture_recapture(60, 40, 20)
    assert out["register_size"] == 80 and out["n_est"] == 120
    assert abs(out["completeness_upper"] - 80 / 120) < 1e-9


def test_no_overlap_cannot_estimate():
    out = capture_recapture(10, 10, 0)
    assert out["n_est"] is None and out["completeness_upper"] is None


def test_completeness_capped_at_one():
    out = capture_recapture(10, 5, 5)
    assert out["completeness_upper"] == 1.0


def test_register_completeness_counts_sites_not_records():
    sites = pd.DataFrame({
        "sources": ["ocm|osm", "ocm", "osm", "ocm|osm", "ocm", "bee"],
        "tier": ["A", "B", "B", "A", "D", "A"],
    })
    out = register_completeness(sites, "ocm", "osm")
    # the tier D site is not locatable and is excluded
    assert (out["source_a"], out["source_b"]) == ("ocm", "osm")
    assert out["register_size"] == 4
    assert abs(out["n_est"] - 3 * 3 / 2) < 1e-9


def _pairs(n):
    return pd.DataFrame({
        "record_id_a": [f"a{i}" for i in range(n)],
        "record_id_b": [f"b{i}" for i in range(n)],
        "distance_m": [float(i) for i in range(n)],
        "is_match": [i % 2 == 0 for i in range(n)],
    })


def test_sample_pairs_balanced_deterministic_and_unlabelled():
    p = _pairs(100)
    s = sample_pairs(p, 20, seed=1)
    assert len(s) == 20 and s["is_match"].sum() == 10
    assert "label_a" in s and "label_b" in s
    assert s["label_a"].isna().all() and s["label_b"].isna().all()
    again = sample_pairs(p, 20, seed=1)
    assert s["record_id_a"].tolist() == again["record_id_a"].tolist()
    matches = s[s["is_match"]]["distance_m"]
    assert matches.max() - matches.min() > 50  # spread across distance


def test_sample_pairs_takes_all_when_few():
    p = _pairs(6)  # 3 matches, 3 non-matches
    s = sample_pairs(p, 20, seed=0)
    assert len(s) == 6


def test_label_sheet_missing_columns_raises(tmp_path):
    import pandas as pd
    import pytest
    from scripts.make_label_sheet import main
    pairs = tmp_path / "p.parquet"
    pd.DataFrame({"record_id_a": ["a"], "record_id_b": ["b"],
                  "distance_m": [5.0], "is_match": [True]}).to_parquet(pairs)
    with pytest.raises(ValueError, match="name_a"):
        main(["--pairs", str(pairs), "--out", str(tmp_path / "o.csv"), "--n", "1"])

def test_label_sheet_hides_the_matcher_prediction(tmp_path):
    """Final review P-I2: annotators never see is_match."""
    import pandas as pd
    from scripts.make_label_sheet import FIELDS, main
    p = _pairs(10)
    for side in ("a", "b"):
        for f in FIELDS:
            p[f"{f}_{side}"] = 1.0 if f in ("lat", "lon", "power_kw") else "x"
    pairs = tmp_path / "p.parquet"
    p.to_parquet(pairs)
    out = tmp_path / "o.csv"
    main(["--pairs", str(pairs), "--out", str(out), "--n", "6"])
    sheet = pd.read_csv(out)
    assert "is_match" not in sheet.columns
    assert {"record_id_a", "record_id_b", "name_a", "name_b", "label_a", "label_b"} <= set(sheet.columns)


def test_label_sheet_takes_every_pilot_pair_then_samples_the_rest(tmp_path):
    """Task 9: all Pune pairs go on the sheet; India-wide pairs fill it up to --n."""
    import pandas as pd
    from scripts.make_label_sheet import FIELDS, main
    p = _pairs(40)
    p["in_pilot"] = [i < 5 for i in range(40)]
    for side in ("a", "b"):
        for f in FIELDS:
            p[f"{f}_{side}"] = 1.0 if f in ("lat", "lon", "power_kw") else "x"
    pairs = tmp_path / "p.parquet"
    p.to_parquet(pairs)
    out = tmp_path / "o.csv"
    main(["--pairs", str(pairs), "--out", str(out), "--n", "20", "--seed", "1"])
    sheet = pd.read_csv(out)
    assert len(sheet) == 20
    assert {f"a{i}" for i in range(5)} <= set(sheet["record_id_a"])
    assert "is_match" not in sheet.columns and "in_pilot" not in sheet.columns
    assert not sheet.duplicated(["record_id_a", "record_id_b"]).any()
