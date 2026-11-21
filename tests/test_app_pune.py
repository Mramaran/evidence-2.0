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
