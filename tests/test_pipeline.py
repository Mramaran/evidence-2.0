import copy
import json

import numpy as np
import pandas as pd
import pytest

from tests.conftest import feature_settings
from evidence.gate import gate_report, main as gate_main
from evidence.pipeline import run

VERDICTS = {"build", "upgrade", "verify_first", "relocate", "dont_build", "not_enough_evidence"}
METRIC_KEYS = {
    "tier_shares", "coord_valid_rate", "record_age_days_median", "completeness", "matching",
    "backtest", "sensitivity_top3", "gini", "citywide_use_2026", "implied_public_share",
    "verdict_counts", "stability_mean", "flips", "rank_stability", "normcheck_agreement",
    "n_synthetic_records",
}


def test_end_to_end_on_fixture_city(tmp_path, settings, fixture_bundle):
    m = run(settings, out_root=tmp_path, fixtures=fixture_bundle)
    for f in ("sites.parquet", "verdicts.parquet", "headline.parquet", "squares.geojson", "metrics.json", "assumptions.json"):
        assert (tmp_path / f).exists()
    assert set(m["verdict_counts"]) <= {"build", "upgrade", "verify_first", "relocate", "dont_build", "not_enough_evidence"}
    assert m["n_synthetic_records"] > 0           # the fixture city is synthetic and must say so
    assert json.loads((tmp_path / "metrics.json").read_text())["completeness"]["register_size"] >= 1


def test_gate_fails_without_labels(tmp_path, settings, fixture_bundle):
    run(settings, out_root=tmp_path, fixtures=fixture_bundle)
    g = gate_report(out_root=tmp_path, labels=tmp_path / "missing.csv")
    assert g["register_tiered"] and not g["pairs_labelled_150"] and not g["passed"]


# --- one shared fixture run for the checks below ---------------------------------

@pytest.fixture(scope="module")
def processed(tmp_path_factory, fixture_bundle):
    out = tmp_path_factory.mktemp("processed")
    metrics = run(feature_settings(), out_root=out, fixtures=fixture_bundle)
    return out, metrics


ALL_FILES = (
    "sites.parquet", "cells.geojson", "squares.geojson", "demand_cells.parquet", "citywide_draws.parquet",
    "verdict_inputs.parquet", "verdicts.parquet", "headline.parquet", "candidates.parquet",
    "national_states.parquet", "national_points.parquet", "mh_districts.parquet", "boundary.geojson",
    "major_roads.geojson", "sources.csv", "assumptions.json", "metrics.json", "pairs.parquet",
)


def test_every_output_file_is_written(processed):
    out, _ = processed
    missing = [f for f in ALL_FILES if not (out / f).exists()]
    assert missing == []


def test_metrics_json_has_every_key_and_no_nan(processed):
    out, m = processed
    text = (out / "metrics.json").read_text()

    def refuse(value):
        raise AssertionError(f"non-JSON constant {value} in metrics.json")

    on_disk = json.loads(text, parse_constant=refuse)
    assert METRIC_KEYS <= set(on_disk)
    assert on_disk == json.loads(json.dumps(m, allow_nan=False))
    assert on_disk["matching"] is None and on_disk["normcheck_agreement"] is None
    assert on_disk["rank_stability"] is None          # no candidates in the fixture city
    for param in ("need_high_quantile", "need_low_quantile", "access_low", "very_low", "moderate"):
        assert set(on_disk["flips"][param]) == {"up", "down", "share_kept_up", "share_kept_down"}
    assert set(on_disk["gini"]) == {"low_power", "car"}
    assert set(on_disk["backtest"]) == {"e2w", "e3w", "ecar"}


def test_verdict_tables_follow_contract_and_carry_no_site_identity(processed):
    out, _ = processed
    v = pd.read_parquet(out / "verdicts.parquet")
    assert list(v.columns) == ["cell", "charger_class", "year", "verdict", "reasons", "confidence", "stability", "conflict"]
    assert set(v["verdict"]) <= VERDICTS
    assert set(v["charger_class"]) == {"low_power", "car"} and set(v["year"]) == {2026, 2030}
    assert v["stability"].between(0, 1).all()
    vi = pd.read_parquet(out / "verdict_inputs.parquet")
    contract = ["cell", "charger_class", "year", "in_coverage", "kwh_p10", "kwh_p50", "kwh_p90", "access",
                "n_qualified_reach", "n_unverified_reach", "site_in_cell", "other_class_site_in_cell",
                "any_unknown_state_reach", "expected_use", "new_charger_use", "unreached_kwh", "rule_result"]
    assert list(vi.columns)[: len(contract)] == contract and "n_tier_a_reach" in vi.columns
    for table in (v, vi, pd.read_parquet(out / "headline.parquet")):
        assert "site_id" not in table.columns and "name" not in table.columns
    cells = json.loads((out / "cells.geojson").read_text())
    assert len(vi) == len(cells["features"]) * 2 * 2   # every cell x class x year


def test_bad_coordinates_never_reach_supply(processed):
    out, _ = processed
    sites = pd.read_parquet(out / "sites.parquet")
    bad = sites[sites["record_ids"].str.contains("ocm:2|ocm:3", regex=True)]
    assert len(bad) == 2 and (bad["tier"] == "D").all() and not bad["qualified"].any()
    assert bad["lat"].isna().all()


def test_assumptions_embed_settings_parameters_rules_and_flag_placeholders(processed):
    out, _ = processed
    a = json.loads((out / "assumptions.json").read_text())
    assert set(a) == {"settings", "parameters", "rules", "pm_edrive", "connectors", "fixture_run"}
    assert a["fixture_run"] is True
    assert a["parameters"]["segments"]["e2w"]["public_share"]["is_placeholder"] is True
    assert a["settings"]["verdict"]["flip_step_relative"] == 0.1
    assert a["rules"][0]["id"] and "government" in a["pm_edrive"]
    assert any("CCS-II" in c["common_name"] and "e-bus" in c["vehicles"] for c in a["connectors"])


def test_national_tables_are_empty_with_contract_columns_when_inputs_missing(processed):
    out, _ = processed
    states = pd.read_parquet(out / "national_states.parquet")
    districts = pd.read_parquet(out / "mh_districts.parquet")
    assert len(states) == 0 and {"state", "stations", "ev_registered", "ev_per_station",
                                 "stations_as_of", "ev_as_of"} <= set(states.columns)
    assert len(districts) == 0 and {"district", "open_data_stations", "ev_registered",
                                    "ev_per_station"} <= set(districts.columns)
    points = pd.read_parquet(out / "national_points.parquet")
    assert len(points) >= 1 and list(points.columns) == ["site_id", "lat", "lon", "n_sources"]
    roads = json.loads((out / "major_roads.geojson").read_text())
    assert roads == {"type": "FeatureCollection", "features": []}


def test_squares_carry_a_rule_result_and_demand_covers_every_cell(processed):
    out, _ = processed
    sq = json.loads((out / "squares.geojson").read_text())
    results = {f["properties"]["result"] for f in sq["features"]}
    assert results and results <= {"pass", "unknown", "fail_no_listed_station"}
    d = pd.read_parquet(out / "demand_cells.parquet")
    assert d["in_coverage"].all() and (d["kwh_p50"] > 0).all()
    # 2030 demand uses the forecast of a growing fleet, so it exceeds 2026 demand.
    total = d.groupby(["charger_class", "year"])["kwh_p50"].sum()
    for cls in ("low_power", "car"):
        assert total[(cls, 2030)] > total[(cls, 2026)]


def test_gate_passes_with_150_labelled_pairs(tmp_path, processed, capsys):
    out, _ = processed
    labels = tmp_path / "pairs.csv"
    pd.DataFrame({"record_id_a": [f"a{i}" for i in range(150)], "record_id_b": [f"b{i}" for i in range(150)],
                  "label_a": 1, "label_b": [1] * 149 + [np.nan]}).to_csv(labels, index=False)
    assert not gate_report(out_root=out, labels=labels)["pairs_labelled_150"]   # one row half-labelled
    pd.DataFrame({"record_id_a": [f"a{i}" for i in range(150)], "record_id_b": [f"b{i}" for i in range(150)],
                  "label_a": 1, "label_b": 0}).to_csv(labels, index=False)
    g = gate_report(out_root=out, labels=labels)
    assert g == {"register_tiered": True, "pairs_labelled_150": True, "demand_baseline_runs": True, "passed": True}
    assert gate_main(["--out-root", str(out), "--labels", str(labels)]) == 0
    assert capsys.readouterr().out.strip().splitlines()[-1] == "GATE: PASS"
    assert gate_main(["--out-root", str(out), "--labels", str(tmp_path / "none.csv")]) == 1
    assert capsys.readouterr().out.strip().splitlines()[-1] == "GATE: FAIL"


def test_gate_fails_on_empty_output_folder(tmp_path):
    g = gate_report(out_root=tmp_path, labels=tmp_path / "missing.csv")
    assert g == {"register_tiered": False, "pairs_labelled_150": False, "demand_baseline_runs": False, "passed": False}


def test_run_refuses_when_manifest_has_problems(tmp_path, settings):
    raw = tmp_path / "raw" / "ocm" / "2026-11-22"
    raw.mkdir(parents=True)
    (raw / "ocm.json").write_text("[]")              # on disk but not in data/manifest.csv
    with pytest.raises(RuntimeError, match="unregistered"):
        run(settings, raw_root=tmp_path / "raw", out_root=tmp_path / "out")


def test_outside_records_labels_and_national_inputs(tmp_path, settings, fixture_bundle, processed):
    """One run: a record far outside the pilot, hand labels, a NormCheck audit and synthetic national inputs."""
    import geopandas as gpd
    from shapely.geometry import box

    bundle = dict(fixture_bundle)
    far = fixture_bundle["records"].iloc[[0]].copy()
    far[["record_id", "lat", "lon"]] = ["ocm:99", 19.07, 72.88]       # Mumbai: in India, far outside Pune
    bundle["records"] = pd.concat([fixture_bundle["records"], far], ignore_index=True)
    bundle["pairs_labels"] = pd.DataFrame({
        "record_id_a": ["ocm:1", "osm:1"], "record_id_b": ["osm:1", "osm:3"],
        "label_a": [1, 0], "label_b": [1, 0],
    })
    sq = json.loads((processed[0] / "squares.geojson").read_text())["features"][0]["properties"]
    bundle["normcheck_audit"] = pd.DataFrame({"square_id": [sq["square_id"]], "manual_result": [sq["result"]]})
    bundle["state_stations"] = pd.DataFrame({"state": ["MAHARASHTRA"], "stations": [100], "as_of": ["2026-07-01"]})
    bundle["state_evs"] = pd.DataFrame({"state": ["Maharashtra"], "ev_registered": [50000], "as_of": ["2026-10-31"]})
    bundle["india_states"] = gpd.GeoDataFrame({"state": ["Maharashtra"]}, geometry=[box(72.6, 15.6, 80.9, 22.1)],
                                              crs="EPSG:4326")
    bundle["mh_district_bounds"] = gpd.GeoDataFrame(
        {"district": ["Pune", "Mumbai"]}, geometry=[box(73.3, 18.0, 75.0, 19.4), box(72.7, 18.85, 73.1, 19.3)],
        crs="EPSG:4326")
    bundle["mh_rto_evs"] = pd.DataFrame({"rto_code": ["SYN01"], "ev_registered": [900]})
    m = run(settings, out_root=tmp_path, fixtures=bundle)
    states = gpd.read_parquet(tmp_path / "national_states.parquet").set_index("state")
    assert states.loc["Maharashtra", "stations"] == 100 and states.loc["Maharashtra", "ev_per_station"] == 500
    assert states.loc["Maharashtra", "open_data_stations"] == 4      # Alpha (merged), Beta, Epsilon, Mumbai
    assert states.geometry.notna().all()
    districts = gpd.read_parquet(tmp_path / "mh_districts.parquet").set_index("district")
    assert districts.loc["Pune", "open_data_stations"] == 3 and districts.loc["Mumbai", "open_data_stations"] == 1
    assert districts["ev_registered"].isna().all()   # SYN01 is not in config/mh_rto_district.csv: missing, not 0
    assert m["n_outside_area"] == 1
    sites = pd.read_parquet(tmp_path / "sites.parquet")
    assert not sites["record_ids"].str.contains("ocm:99").any()
    # ocm:1/osm:1 is a current match; osm:1/osm:3 is beyond sample distance, so not matched.
    assert m["matching"]["n_scored"] == 2 and m["matching"]["precision"] == 1.0 and m["matching"]["recall"] == 1.0
    assert m["normcheck_agreement"] == 1.0


def test_expected_use_feature_off_leaves_use_missing(tmp_path, settings, fixture_bundle):
    s = copy.deepcopy(settings)
    s["features"]["expected_use"] = False
    m = run(s, out_root=tmp_path, fixtures=fixture_bundle)
    vi = pd.read_parquet(tmp_path / "verdict_inputs.parquet")
    assert vi["expected_use"].isna().all() and vi["new_charger_use"].isna().all()
    assert "citywide_use_2026" in m                  # the metric is still written


def _write_raw_tree(tmp_path, osm_charger_day: str = "2026-11-22", extra_osm_day: str | None = None):
    """A synthetic data/raw tree, every file registered in data/manifest.csv. Returns raw_root.

    `osm_charger_day` is the dated folder of osm/charging_station.geojson; `extra_osm_day` adds
    osm/<day>/fuel.geojson (a layer exported on another day)."""
    import geopandas as gpd
    import rasterio
    from rasterio.transform import from_origin
    from shapely.geometry import Point, box

    from evidence.provenance import register_snapshot
    from tests.conftest import _synthetic_registrations

    raw, day = tmp_path / "data" / "raw", "2026-11-22"
    manifest = tmp_path / "data" / "manifest.csv"
    folders = {s: raw / s / day for s in ("ocm", "osm", "boundaries", "population", "vahan")}
    folders["osm"] = raw / "osm" / osm_charger_day
    for f in folders.values():
        f.mkdir(parents=True)
    ocm = [{"ID": 1, "AddressInfo": {"Title": "Alpha Charge Hub", "Latitude": 18.51, "Longitude": 73.85},
            "Connections": [{"PowerKW": 30, "ConnectionType": {"Title": "CCS (Type 2)"}}],
            "StatusType": {"IsOperational": True, "Title": "Operational"}}]
    (folders["ocm"] / "ocm.json").write_text(json.dumps(ocm))
    gpd.GeoDataFrame({"id": ["node/1"], "name": ["Alpha Charge Hub"], "socket:type2": ["1"]},
                     geometry=[Point(73.8501, 18.5102)], crs="EPSG:4326").to_file(
        folders["osm"] / "charging_station.geojson", driver="GeoJSON")
    for name, b in (("pmc", box(73.84, 18.50, 73.855, 18.53)), ("pcmc", box(73.855, 18.50, 73.87, 18.53))):
        gpd.GeoDataFrame({"name": [name]}, geometry=[b], crs="EPSG:4326").to_file(
            folders["boundaries"] / f"{name}.geojson", driver="GeoJSON")
    with rasterio.open(folders["population"] / "pop.tif", "w", driver="GTiff", height=40, width=40, count=1,
                       dtype="float32", crs="EPSG:4326", transform=from_origin(73.83, 18.54, 0.001, 0.001),
                       nodata=-1) as dst:
        dst.write(np.ones((1, 40, 40), dtype="float32"))
    _synthetic_registrations().to_csv(folders["vahan"] / "registrations.csv", index=False)
    if extra_osm_day is not None:
        (raw / "osm" / extra_osm_day).mkdir(parents=True, exist_ok=True)
        gpd.GeoDataFrame({"name": ["Synthetic fuel"]}, geometry=[Point(73.86, 18.52)], crs="EPSG:4326").to_file(
            raw / "osm" / extra_osm_day / "fuel.geojson", driver="GeoJSON")
    for f in sorted(p for p in raw.rglob("*") if p.is_file()):
        register_snapshot(f, f.parent.parent.name, "synthetic://test", "test-only", day, manifest=manifest)
    return raw


def test_run_reads_a_registered_raw_tree(tmp_path, settings):
    """The non-fixture path: data/raw/<source>/<date>/ files, all in the manifest (synthetic content)."""
    raw = _write_raw_tree(tmp_path)
    m = run(settings, raw_root=raw, out_root=tmp_path / "out")
    out = tmp_path / "out"
    sites = pd.read_parquet(out / "sites.parquet")
    assert list(sites["tier"]) == ["A"] and sites["sources"].iloc[0] == "ocm|osm"
    assert m["n_synthetic_records"] == 0 and m["completeness"]["register_size"] == 1
    assert len(pd.read_csv(out / "sources.csv")) == 6
    assert json.loads((out / "assumptions.json").read_text())["fixture_run"] is False
    assert pd.read_parquet(out / "demand_cells.parquet")["in_coverage"].any()


# --- final review fixes -------------------------------------------------------------

def _rows(out, name="verdicts.parquet"):
    return pd.read_parquet(out / name)


def test_raw_tree_reads_each_file_from_the_newest_folder_holding_it(tmp_path, settings):
    """Final review P-C1: an OSM layer exported on a later day does not hide the charger file."""
    raw = _write_raw_tree(tmp_path, osm_charger_day="2026-11-20", extra_osm_day="2026-11-22")
    m = run(settings, raw_root=raw, out_root=tmp_path / "out")
    sites = pd.read_parquet(tmp_path / "out" / "sites.parquet")
    assert list(sites["tier"]) == ["A"] and sites["sources"].iloc[0] == "ocm|osm"   # OSM supply still read
    files = m["input_files"]
    assert files["osm_chargers"] == "raw/osm/2026-11-20/charging_station.geojson"
    assert files["osm/fuel.geojson"] == "raw/osm/2026-11-22/fuel.geojson"
    assert files["osm/substation.geojson"] is None


def test_candidate_next_to_a_fail_cell_scores_full_coverage_gap(tmp_path, settings, fixture_bundle, processed):
    """Final review C1: a target cell whose rule result is fail_no_listed_station scores coverage_gap 1.0."""
    import geopandas as gpd
    import h3
    from shapely.geometry import Point

    out0, _ = processed
    j = _rows(out0).merge(_rows(out0, "verdict_inputs.parquet"), on=["cell", "charger_class", "year"])
    target = j[(j["verdict"] == "build") & (j["rule_result"] == "fail_no_listed_station")
               & (j["charger_class"] == "car") & (j["year"] == 2026)]["cell"].iloc[0]
    lat, lon = h3.cell_to_latlng(target)
    bundle = dict(fixture_bundle)
    bundle["candidates"] = {**fixture_bundle["candidates"], "fuel": gpd.GeoDataFrame(
        {"name": ["Synthetic fuel stop"]}, geometry=[Point(lon, lat)], crs="EPSG:4326")}
    run(settings, out_root=tmp_path, fixtures=bundle)
    c = pd.read_parquet(tmp_path / "candidates.parquet")
    hit = c[(c["target_cell"] == target) & (c["charger_class"] == "car") & (c["year"] == 2026)]
    assert len(hit) == 1 and hit["coverage_gap"].iloc[0] == 1.0
    assert "coverage_gap" not in hit["missing"].iloc[0]


def test_unreached_is_limited_by_capacity_of_supply_in_reach(processed):
    """Final review I2: a Build cell whose only site in reach is far over capacity has unmet demand."""
    out, _ = processed
    vi = _rows(out, "verdict_inputs.parquet")
    loaded = vi[(vi["n_qualified_reach"] > 0) & (vi["expected_use"] > 1.0)]
    assert len(loaded) and (loaded["unreached_kwh"] > 0).all()
    assert (vi["unreached_kwh"] <= vi["kwh_p50"] + 1e-9).all()


def test_class_without_registrations_is_not_enough_evidence_not_zero(tmp_path, settings, fixture_bundle):
    """Final review I3 / P-I1: a must-have class with no registrations never reads as 0% use."""
    reg = fixture_bundle["registrations"]
    bundle = {**fixture_bundle, "registrations": reg[reg["segment"] != "ecar"].reset_index(drop=True)}
    m = run(settings, out_root=tmp_path, fixtures=bundle)
    v = _rows(tmp_path)
    car = v[v["charger_class"] == "car"]
    n_cells = len(json.loads((tmp_path / "cells.geojson").read_text())["features"])
    assert len(car) == n_cells * 2 and (car["verdict"] == "not_enough_evidence").all()
    assert m["citywide_use_2026"]["car"] is None and m["citywide_use_2026"]["low_power"] is not None
    assert m["classes_without_registrations"] == ["car"]
    only_heavy = reg[reg["segment"] == "e2w"].assign(segment="ebus")
    with pytest.raises(ValueError, match="must-have"):
        run(settings, out_root=tmp_path / "x", fixtures={**fixture_bundle, "registrations": only_heavy})


def test_stability_mean_leaves_out_rows_without_demand(tmp_path, settings, fixture_bundle):
    """Final review P-I3: Not-enough-evidence rows (stability 1.0 by construction) are not averaged in."""
    pop = fixture_bundle["population"].copy()
    pop.iloc[:5] = np.nan
    pop.iloc[5:] = np.linspace(500.0, 3000.0, len(pop) - 5)
    m = run(settings, out_root=tmp_path, fixtures={**fixture_bundle, "population": pop})
    v, vi = _rows(tmp_path), _rows(tmp_path, "verdict_inputs.parquet")
    has = (vi["in_coverage"].astype(bool) & vi["kwh_p50"].notna()).to_numpy()
    assert (~has).any() and (v.loc[~has, "stability"] == 1.0).all()
    assert abs(m["stability_mean"] - v.loc[has, "stability"].mean()) < 1e-12


def test_unattributable_bad_coordinates_stay_out_of_the_pilot(tmp_path, settings, fixture_bundle, processed):
    """Final review I4: all-India (0,0) records from elsewhere are not Pune Tier D sites."""
    _, m0 = processed
    recs = fixture_bundle["records"]
    junk = pd.concat([recs.iloc[[3]]] * 20, ignore_index=True)       # Gamma's shape: (0, 0)
    junk["record_id"] = [f"ocm:z{i}" for i in range(20)]
    junk["locality"] = "Kochi, Kerala"
    m = run(settings, out_root=tmp_path, fixtures={**fixture_bundle,
                                                    "records": pd.concat([recs, junk], ignore_index=True)})
    assert m["n_invalid_unattributed"] == 20 and m0["n_invalid_unattributed"] == 0
    assert m["tier_shares"] == m0["tier_shares"] and m["coord_valid_rate"] == m0["coord_valid_rate"]
    assert not pd.read_parquet(tmp_path / "sites.parquet")["record_ids"].str.contains("ocm:z").any()


def test_metrics_disclose_imputation_placeholders_and_assumed_capacity(tmp_path, settings, fixture_bundle, processed):
    """Final review I1, I2, I3: imputed months, placeholder parameters, unverified rules, assumed capacity."""
    import re
    from pathlib import Path

    out0, m0 = processed
    n_ph = len(re.findall(r"is_placeholder: true}", (Path(__file__).parent.parent / "config" / "parameters.yaml")
                          .read_text()))
    assert m0["n_placeholder_params"] == n_ph > 0 and m0["n_unverified_rules"] == 0
    assert m0["imputed_months"] == {"e2w": 0, "e3w": 0, "ecar": 0} and m0["n_capacity_assumed"] == 0
    assert set(m0["need_thresholds"]) == {"low_power", "car"} and m0["input_files"] is None
    vi0 = _rows(out0, "verdict_inputs.parquet")
    assert vi0["unverified_site_in_cell"].any()                      # Epsilon (planned) lies in a cell
    reg = fixture_bundle["registrations"]
    recs = fixture_bundle["records"].copy()
    recs.loc[recs["record_id"] == "osm:2", "n_ports"] = np.nan        # Beta Point: port count not listed
    m = run(settings, out_root=tmp_path, fixtures={**fixture_bundle, "records": recs,
                                                    "registrations": reg[reg["month"] != "2026-09"]})
    assert m["imputed_months"] == {"e2w": 1, "e3w": 1, "ecar": 1}
    assert m["n_capacity_assumed"] == 1
    assert (_rows(tmp_path, "verdict_inputs.parquet")["n_assumed_capacity_reach"] > 0).any()


def test_gate_refuses_labels_other_than_0_or_1(tmp_path, processed):
    """Final review M8: the gate cannot pass on a label sheet the pipeline would refuse."""
    out, _ = processed
    labels = tmp_path / "pairs.csv"
    pd.DataFrame({"record_id_a": [f"a{i}" for i in range(150)], "record_id_b": [f"b{i}" for i in range(150)],
                  "label_a": [1] * 149 + ["yes"], "label_b": 0}).to_csv(labels, index=False)
    assert not gate_report(out_root=out, labels=labels)["pairs_labelled_150"]


def test_india_wide_pairs_are_saved_and_scored(tmp_path, settings, fixture_bundle):
    """Task 9: label pairs come from all of India; Pune pairs are flagged and scored separately."""
    bundle = dict(fixture_bundle)
    mumbai = fixture_bundle["records"].iloc[[0, 0]].copy()
    mumbai["record_id"] = ["ocm:97", "osm:97"]
    mumbai["source"] = ["ocm", "osm"]
    mumbai["lat"], mumbai["lon"] = [19.0700, 19.0701], [72.8800, 72.8800]   # ~11 m apart, far outside Pune
    bundle["records"] = pd.concat([fixture_bundle["records"], mumbai], ignore_index=True)
    bundle["pairs_labels"] = pd.DataFrame({
        "record_id_a": ["ocm:1", "ocm:97"], "record_id_b": ["osm:1", "osm:97"],
        "label_a": [1, 1], "label_b": [1, 1],
    })
    m = run(settings, out_root=tmp_path, fixtures=bundle)

    india = pd.read_parquet(tmp_path / "pairs_india.parquet")
    pune = pd.read_parquet(tmp_path / "pairs.parquet")
    key = india["record_id_a"] + "|" + india["record_id_b"]
    assert "ocm:97|osm:97" in set(key)
    assert not india.loc[key == "ocm:97|osm:97", "in_pilot"].iloc[0]
    assert set(key[india["in_pilot"]]) == set(pune["record_id_a"] + "|" + pune["record_id_b"])
    assert not pune["record_id_a"].str.contains("97").any()
    assert {"name_a", "name_b", "lat_a", "lon_b"} <= set(india.columns)

    assert m["matching"]["n_scored"] == 2              # the Mumbai pair counts towards the India-wide figure
    assert m["matching"]["n_scored_pilot"] == 1        # only ocm:1/osm:1 is a Pune pair
    assert m["matching_pilot"]["n_scored"] == 1
