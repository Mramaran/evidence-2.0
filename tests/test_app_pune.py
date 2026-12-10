import json
import pathlib
import re
import shutil

from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = ROOT / "app" / "pages" / "1_Pune_Map.py"


def _page(processed_dir, monkeypatch):
    monkeypatch.setenv("EVIDENCE_PROCESSED", str(processed_dir))
    return AppTest.from_file(str(PAGE), default_timeout=60).run()


def test_pune_page_renders_from_local_files(processed_fixture_dir, monkeypatch):
    at = _page(processed_fixture_dir, monkeypatch)
    assert not at.exception
    assert any("synthetic" in w.value.lower() for w in at.warning)
    deck = json.loads(at.get("deck_gl_json_chart")[0].proto.json)
    assert "mapProvider" not in deck and "http" not in json.dumps(deck)  # no basemap fetched


def test_no_external_urls_or_forbidden_wording():
    files = list((ROOT / "app").rglob("*.py")) + list((ROOT / "evidence" / "templates").glob("*"))
    text = "".join(p.read_text() for p in files)
    assert not re.search(r"https?://", text)
    assert "no charger" not in text.lower()
    # map_provider=None is pydeck's "no basemap"; map_style=None makes Streamlit fetch a remote basemap.
    assert "map_provider=None" in PAGE.read_text()
    assert "map_provider=None" in (ROOT / "app" / "Home.py").read_text()


def test_card_shows_labelled_use_rule_wording_and_brief(processed_fixture_dir, monkeypatch):
    at = _page(processed_fixture_dir, monkeypatch)
    text = " ".join(m.value for m in at.markdown)
    assert "modelled estimate" in text
    assert "No listed station" in text
    assert "percentile" in text
    assert len(at.get("download_button")) == 1


def test_slider_reruns_verdicts_and_counts_flips(processed_fixture_dir, monkeypatch):
    at = _page(processed_fixture_dir, monkeypatch)

    def flips():
        return next(c.value for c in at.caption if "change verdict" in c.value)

    assert flips().startswith("0 of ")
    at.slider(key="access_low").set_value(0.0).run()
    assert not at.exception
    n = int(flips().split(" of ")[0])
    assert n > 0


def test_expected_use_hidden_when_feature_off(processed_fixture_dir, tmp_path, monkeypatch):
    off = tmp_path / "processed"
    shutil.copytree(processed_fixture_dir, off)
    a = json.loads((off / "assumptions.json").read_text())
    a["settings"]["features"]["expected_use"] = False
    (off / "assumptions.json").write_text(json.dumps(a))
    at = _page(off, monkeypatch)
    assert not at.exception
    assert [s.key for s in at.slider if s.key == "very_low"] == []
    assert "modelled estimate" not in " ".join(m.value for m in at.markdown)

def test_layers_with_every_toggle_on(processed_fixture_dir, monkeypatch):
    """Final review TI-5 / M15: every layer draws, Tier D never reaches the map, demand is labelled."""
    import pandas as pd

    at = _page(processed_fixture_dir, monkeypatch)
    for box in at.checkbox:
        box.check()
    at.run()
    assert not at.exception
    deck = json.loads(at.get("deck_gl_json_chart")[0].proto.json)
    layers = {lyr["id"]: lyr for lyr in deck["layers"]}
    assert {"boundary", "rule_check", "demand", "accessibility", "verdict", "major_roads", "chargers"} <= set(layers)
    sites = pd.read_parquet(processed_fixture_dir / "sites.parquet")
    drawn = sites[sites["tier"].isin(["A", "B", "C"]) & sites["lat"].notna()]
    labels = [p["label"] for p in layers["chargers"]["data"]]
    assert len(labels) == len(drawn) and "Tier D" not in labels
    assert all("population weight" in d["label"] for d in layers["demand"]["data"] if d["label"] != "Demand: missing")
    assert "http" not in json.dumps(deck)


def test_card_numbers_and_moved_thresholds(processed_fixture_dir, monkeypatch):
    """Final review D1, D4: numbers behind the reasons; a moved cut-off is named and stability is withheld."""
    at = _page(processed_fixture_dir, monkeypatch)
    text = " ".join(m.value for m in at.markdown)
    assert "Numbers behind it" in text and "Accessibility:" in text and "of demand draws" in text
    at.slider(key="access_low").set_value(0.5).run()
    assert not at.exception
    assert any("Thresholds moved" in c.value and "access_low" in c.value for c in at.caption)
    text = " ".join(m.value for m in at.markdown)
    assert "not measured at these thresholds" in text and "of demand draws" not in text


def test_fallback_map_outlines_tiers_and_never_uses_colour_alone(processed_fixture_dir, monkeypatch):
    """Spec 2026-12-10: tier points carry a 1 px ink outline (Tier C is 1.8:1 alone); Not enough evidence is an
    outline with no fill, on the map and in the legend, never a grey fill alone."""
    from evidence.verdict.engine import VERDICT_LABELS

    at = _page(processed_fixture_dir, monkeypatch)
    for box in at.checkbox:
        box.check()
    at.run()
    deck = json.loads(at.get("deck_gl_json_chart")[0].proto.json)
    layers = {lyr["id"]: lyr for lyr in deck["layers"]}
    chargers = layers["chargers"]
    assert chargers["stroked"] is True and chargers["getLineColor"] == [14, 21, 19]
    assert chargers["lineWidthMinPixels"] == 1
    nee = VERDICT_LABELS["not_enough_evidence"]
    for d in layers["verdict"]["data"]:
        if d["label"] == nee:
            assert d["colour"][3] == 0 and d["line"][:3] == [138, 143, 140]
        else:
            assert d["line"][:3] == [255, 255, 255]
    legend = " ".join(m.value for m in at.markdown)
    assert re.search(r"dashed[^>]*>\s*</span>\s*" + re.escape(nee), legend)
