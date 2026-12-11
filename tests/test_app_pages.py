import json
import pathlib
import shutil

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box
from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _app(page, processed_dir, monkeypatch):
    monkeypatch.setenv("EVIDENCE_PROCESSED", str(processed_dir))
    return AppTest.from_file(str(ROOT / page), default_timeout=60).run()


def _text(at) -> str:
    parts = [e.value for kind in ("markdown", "caption", "info", "warning") for e in getattr(at, kind)]
    return " ".join(parts)


@pytest.mark.parametrize("page", ["app/Home.py", "app/pages/2_Evidence.py", "app/pages/3_Screener.py"])
def test_pages_render(page, processed_fixture_dir, monkeypatch):
    monkeypatch.setenv("EVIDENCE_PROCESSED", str(processed_fixture_dir))
    at = AppTest.from_file(str(ROOT / page), default_timeout=60).run()
    assert not at.exception


def test_evidence_page_shows_unmeasured_and_team_ranges(processed_fixture_dir, monkeypatch):
    monkeypatch.setenv("EVIDENCE_PROCESSED", str(processed_fixture_dir))
    at = AppTest.from_file(str(ROOT / "app/pages/2_Evidence.py"), default_timeout=60).run()
    text = " ".join(m.value for m in at.markdown).lower()
    assert "not measured" in text        # matching accuracy is null on the fixture city
    assert "basis: team assumption" in text and "upper bound" in text


def test_evidence_page_gives_reasons_and_reported_range(processed_fixture_dir, monkeypatch):
    at = _app("app/pages/2_Evidence.py", processed_fixture_dir, monkeypatch)
    text = " ".join(m.value for m in at.markdown).lower()
    assert "duplicate-matching precision and recall:** not measured. reason:" in text
    assert "normcheck audit agreement:** not measured. reason:" in text
    assert "1% – 5%" in text and "modelled estimate" in text and "public-charging share" in text
    assert "reported range (industry estimates, 2026)" in text and "published range" not in text  # issue #3, C
    assert "rule mop-2024-urban-grid (unverified" not in text  # verified: true since Task 25
    assert "share kept" in text


def test_screener_outside_pilot(processed_fixture_dir, monkeypatch):
    at = _app("app/pages/3_Screener.py", processed_fixture_dir, monkeypatch)
    at.number_input(key="lat").set_value(28.61)
    at.number_input(key="lon").set_value(77.21).run()
    assert not at.exception
    assert "Outside pilot coverage" in _text(at)


def test_screener_inside_pilot_labels_use_and_category_note(processed_fixture_dir, monkeypatch):
    at = _app("app/pages/3_Screener.py", processed_fixture_dir, monkeypatch)
    at.number_input(key="lat").set_value(18.51)
    at.number_input(key="lon").set_value(73.85).run()
    assert not at.exception
    text = _text(at)
    assert "Outside pilot coverage" not in text
    assert "modelled estimate" in text
    assert "not an eligibility decision" in text and "Category" in text


def test_home_without_national_inputs_says_not_available(processed_fixture_dir, monkeypatch):
    at = _app("app/Home.py", processed_fixture_dir, monkeypatch)
    text = _text(at)
    assert "not available yet" in text
    assert "open-data listings, not a census" in text  # the fixture city still has open-data points


def test_home_with_state_geometry_shades_and_greys(processed_fixture_dir, tmp_path, monkeypatch):
    out = tmp_path / "processed"
    shutil.copytree(processed_fixture_dir, out)
    # Synthetic states: one with listed stations, one with none (NaN indicator, drawn grey).
    states = gpd.GeoDataFrame({
        "state": ["Synthetic North", "Synthetic South"],
        "stations": [10.0, 0.0],
        "ev_registered": [5000.0, 800.0],
        "ev_per_station": [500.0, np.nan],
        "stations_as_of": ["2026-01-01", "2026-01-01"],
        "ev_as_of": ["2026-10-31", "2026-10-31"],
        "open_data_stations": [7.0, 0.0],
        "ratio": [0.7, np.nan],
    }, geometry=[box(73, 19, 75, 21), box(73, 17, 75, 19)], crs="EPSG:4326")
    states.to_parquet(out / "national_states.parquet", index=False)
    at = _app("app/Home.py", out, monkeypatch)
    assert not at.exception
    text = _text(at)
    assert "official station counts" in text
    assert "2026-01-01" in text and "2026-10-31" in text
    assert "no listed stations" in text
    deck = at.get("deck_gl_json_chart")[0].proto.json
    assert "http" not in deck and "mapProvider" not in deck
    layer = next(lyr for lyr in json.loads(deck)["layers"] if lyr["id"] == "states")
    fills = {f["properties"]["label"]: f["properties"]["fill"] for f in layer["data"]["features"]}
    south = next(v for k, v in fills.items() if k.startswith("Synthetic South"))
    north = next(v for k, v in fills.items() if k.startswith("Synthetic North"))
    assert south[:3] == [200, 200, 200] and north[:3] != [200, 200, 200]
    tables = [pd.DataFrame(d.value) for d in at.dataframe]
    assert any({"state", "open_data_stations"} <= set(t.columns) for t in tables)

def test_evidence_page_lists_concrete_flagged_items_and_share_kept_values(processed_fixture_dir, monkeypatch):
    """Final review TI-1 / M13: concrete flagged items, not the empty-state sentence; real share-kept values."""
    at = _app("app/pages/2_Evidence.py", processed_fixture_dir, monkeypatch)
    assert not at.exception
    text = " ".join(m.value for m in at.markdown).lower()
    assert "(placeholder)" not in text                         # team-set ranges are assumptions, not flags
    assert "**e-2w public-charging share.** range" in text      # ...listed under Modelling assumptions
    assert "rule mop-2024-urban-grid (unverified" not in text   # verified: true since Task 25
    metrics = json.loads((processed_fixture_dir / "metrics.json").read_text())
    flips = next(pd.DataFrame(d.value) for d in at.dataframe if "share kept (up)" in pd.DataFrame(d.value).columns)
    shown = dict(zip(flips["cut-off"], flips["share kept (up)"]))
    def pct(x):                                   # the page's own percentage format
        x = float(x) * 100.0
        return f"{x:,.0f}%" if abs(x) >= 100 else f"{x:.3g}%"

    for param, f in metrics["flips"].items():
        assert shown[param] == pct(f["share_kept_up"])


def test_evidence_page_states_modelling_assumptions(processed_fixture_dir, monkeypatch):
    """Final review I6 (spec 7.4, 7.11): the allocation method and other modelling assumptions are listed."""
    at = _app("app/pages/2_Evidence.py", processed_fixture_dir, monkeypatch)
    assert "Modelling assumptions" in [h.value for h in at.header]
    text = " ".join(m.value for m in at.markdown).lower()
    assert "allocated by population" in text and "shared.pilot_share" in text and "detour factor" in text
    assert "registration series:** complete" in text and "assumed capacity" in text   # 0 months imputed in the fixture


@pytest.mark.parametrize("page", ["app/Home.py", "app/pages/2_Evidence.py", "app/pages/3_Screener.py",
                                  "app/pages/1_Pune_Map.py"])
def test_every_page_banner_has_no_warning_for_team_ranges(page, processed_fixture_dir, monkeypatch):
    """The shared banner warns only about real defects (synthetic records, unverified rules); team-set
    parameter ranges are disclosed on the Evidence page instead. The shipped rule is verified."""
    at = _app(page, processed_fixture_dir, monkeypatch)
    assert not any("Placeholder" in w.value or "Unverified rule" in w.value for w in at.warning)


def test_screener_rule_check_drops_unverified_note_once_rule_verified(processed_fixture_dir, monkeypatch):
    at = _app("app/pages/3_Screener.py", processed_fixture_dir, monkeypatch)
    at.number_input(key="lat").set_value(18.51)
    at.number_input(key="lon").set_value(73.85).run()
    assert not at.exception
    text = _text(at)
    assert "Rule check:" in text
    assert "not yet verified against the official text" not in text


def test_screener_caps_oversubscribed_new_charger_use(processed_fixture_dir, monkeypatch, tmp_path):
    """Demand in reach above one charger's output is shown as fully used, with the multiple and the reach."""
    out = tmp_path / "processed"
    shutil.copytree(processed_fixture_dir, out)
    vi = pd.read_parquet(out / "verdict_inputs.parquet")
    vi["new_charger_use"] = 3.0912
    vi.to_parquet(out / "verdict_inputs.parquet")
    at = _app("app/pages/3_Screener.py", out, monkeypatch)
    at.number_input(key="lat").set_value(18.51)
    at.number_input(key="lon").set_value(73.85).run()
    assert not at.exception
    text = _text(at)
    assert "fully used" in text and "3.1× one charger's daily output" in text and "demand within" in text
    assert "309" not in text


def test_evidence_page_says_matching_is_scored_across_india(processed_fixture_dir, monkeypatch, tmp_path):
    """Task 9: precision and recall name how many scored pairs are India-wide and how many are in Pune."""
    out = tmp_path / "processed"
    shutil.copytree(processed_fixture_dir, out)
    m = json.loads((out / "metrics.json").read_text())
    m["matching"] = {"precision": 0.9, "recall": 0.8, "n_scored": 180, "n_disagreed": 6, "n_scored_pilot": 31}
    m["matching_pilot"] = {"precision": 1.0, "recall": 0.75, "n_scored": 31, "n_disagreed": 2}
    (out / "metrics.json").write_text(json.dumps(m))
    at = _app("app/pages/2_Evidence.py", out, monkeypatch)
    text = " ".join(e.value for e in at.markdown)
    assert "180 pairs across India" in text and "31 of them in Pune" in text
    assert "Pune pairs alone" in text
