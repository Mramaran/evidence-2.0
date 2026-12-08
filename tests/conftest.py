"""Shared fixtures: the synthetic fixture city. Everything here is synthetic."""
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

from evidence.config import load_settings
from evidence.geo import cells_for_boundary

_RECORD_COLUMNS = [
    "record_id", "source", "name", "operator", "lat", "lon", "power_kw",
    "connectors", "n_ports", "state", "last_updated", "snapshot_id",
    "is_synthetic", "coord_issue",
]


def feature_settings() -> dict:
    """The shipped defaults with expected use and Relocate switched on. The finale build ships with them off
    (option B, issue #5), but the feature is kept and tested so it can be switched back on with one config line."""
    s = load_settings()
    s["features"]["expected_use"] = True
    s["verdict"]["relocate_rings"] = 2
    return s


@pytest.fixture
def settings():
    return feature_settings()


def _tiny_boundary():
    return box(73.84, 18.50, 73.87, 18.53)


def _tiny_records():
    nan = np.nan
    # (record_id, name, lat, lon, power_kw, connectors, n_ports, state)
    rows = [
        ("ocm:1", "Alpha Charge Hub", 18.5100, 73.8500, 30.0, "ccs2", 1, "reported_operational"),
        ("osm:1", "Alpha Charge Hub", 18.5102, 73.8501, nan, "", nan, "unknown"),
        ("osm:2", "Beta Point", 18.5250, 73.8650, 3.3, "", 1, "unknown"),
        ("ocm:2", "Gamma", 0.0, 0.0, nan, "", nan, "unknown"),
        ("ocm:3", "Delta", 73.86, 18.52, nan, "", nan, "unknown"),  # swapped lat/lon
        ("osm:3", "Epsilon", 18.5200, 73.8600, nan, "", nan, "planned"),
    ]
    df = pd.DataFrame(
        rows,
        columns=["record_id", "name", "lat", "lon", "power_kw", "connectors", "n_ports", "state"],
    )
    df["source"] = df["record_id"].str.split(":").str[0]
    df["operator"] = ""
    df["last_updated"] = pd.Timestamp("2026-10-01")
    df["snapshot_id"] = "fixture-synthetic"
    df["is_synthetic"] = True
    df["coord_issue"] = None
    df = df[_RECORD_COLUMNS].copy()
    # Optional source locality (OCM AddressInfo.Town): attributes the two bad-coordinate records
    # (Gamma at 0,0 and Delta swapped) to the synthetic pilot city.
    df["locality"] = "Pune (synthetic)"
    return df


@pytest.fixture
def tiny_boundary():
    return _tiny_boundary()


@pytest.fixture
def tiny_records():
    return _tiny_records()


@pytest.fixture
def tiny_cells(tiny_boundary):
    return cells_for_boundary(tiny_boundary, 8)


@pytest.fixture
def tiny_sites(tiny_records, tiny_boundary, settings):
    from datetime import date

    from evidence.truecount.dedup import candidate_pairs, cluster_sites, match_pairs
    from evidence.truecount.normalise import validate_coords
    from evidence.truecount.tiers import build_sites

    r = validate_coords(tiny_records, tiny_boundary)
    p = match_pairs(candidate_pairs(r, 500), settings)
    return build_sites(r, cluster_sites(r, p[p["is_match"]]), settings, date(2026, 11, 21))


@pytest.fixture
def tiny_demand(tiny_cells):
    from evidence.wattneed.allocate import allocate

    # Equal weights over tiny_cells; p10 = p50 = p90 citywide kWh/day.
    weights = pd.Series(1.0 / len(tiny_cells), index=tiny_cells["cell"].to_numpy())
    summary = pd.DataFrame(
        [
            {"charger_class": cls, "year": year, "kwh_p10": total, "kwh_p50": total, "kwh_p90": total}
            for cls, total in (("car", 1000.0), ("low_power", 200.0))
            for year in (2026, 2030)
        ]
    )
    return allocate(summary, weights)


def _synthetic_registrations() -> pd.DataFrame:
    """36 synthetic months (2023-11 .. 2026-10) for one synthetic RTO, three segments, with growth."""
    months = pd.period_range("2023-11", "2026-10", freq="M").strftime("%Y-%m")
    start = {"e2w": 400.0, "e3w": 60.0, "ecar": 80.0}
    growth = {"e2w": 12.0, "e3w": 2.0, "ecar": 3.0}
    rows = [
        {"rto_code": "SYN01", "state": "Synthetic", "month": m, "segment": seg,
         "registrations": start[seg] + growth[seg] * i, "imputed": False}
        for seg in start for i, m in enumerate(months)
    ]
    return pd.DataFrame(rows)


@pytest.fixture(scope="session")
def fixture_bundle():
    """In-memory inputs for `evidence.pipeline.run(..., fixtures=...)`. Everything is synthetic."""
    import geopandas as gpd

    boundary = _tiny_boundary()
    cells = cells_for_boundary(boundary, 8)

    def empty():
        return gpd.GeoDataFrame({"name": pd.Series(dtype=str)}, geometry=[], crs="EPSG:4326")

    return {
        "boundary": boundary,
        "records": _tiny_records(),
        "registrations": _synthetic_registrations(),
        "population": pd.Series(1000.0, index=cells["cell"].to_numpy(), name="population"),
        "candidates": {"fuel": empty(), "parking": empty(), "government": empty()},
        "roads": empty(),
        "substations": empty(),
    }


@pytest.fixture(scope="session")
def processed_fixture_dir(tmp_path_factory, fixture_bundle):
    """data/processed/ for the synthetic fixture city: one pipeline run per test session."""
    from evidence.pipeline import run

    out = tmp_path_factory.mktemp("processed_fixture")
    run(feature_settings(), out_root=out, fixtures=fixture_bundle)
    return out


@pytest.fixture
def brief_fixture(processed_fixture_dir):
    """Keyword arguments for `render_brief`: one fixture-city cell whose headline verdict is build."""
    import json

    from evidence.verdict.engine import headline

    out = processed_fixture_dir
    verdicts = pd.read_parquet(out / "verdicts.parquet")
    inputs = pd.read_parquet(out / "verdict_inputs.parquet")
    settings = json.loads((out / "assumptions.json").read_text())["settings"]
    head = headline(verdicts, settings["classes"]["must_have"])
    year = int(settings["pilot"]["years"][0])
    cell = head[(head["year"] == year) & (head["verdict"] == "build")]["cell"].iloc[0]

    def rows(df):
        return df[(df["cell"] == cell) & (df["year"] == year)].reset_index(drop=True)

    return {
        "cell": cell,
        "year": year,
        "verdict_rows": rows(verdicts),
        "input_rows": rows(inputs),
        "candidates": pd.read_parquet(out / "candidates.parquet"),
        "metrics": json.loads((out / "metrics.json").read_text()),
        "settings": settings,
    }
