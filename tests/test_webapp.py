"""The FastAPI server behind the React dashboard: same numbers as the Streamlit pages, from data/processed only."""
import json

import pandas as pd
import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from evidence.verdict.engine import HEADLINE_ORDER  # noqa: E402
from webapp.server import create_app  # noqa: E402


@pytest.fixture(scope="module")
def client(processed_fixture_dir):
    return TestClient(create_app(str(processed_fixture_dir)))


def _meta(client):
    r = client.get("/api/meta")
    assert r.status_code == 200
    return r.json()


def test_meta_lists_classes_years_ranges_and_banners(client):
    m = _meta(client)
    assert m["classes"] and m["years"]
    assert [v["id"] for v in m["verdicts"]] == HEADLINE_ORDER  # fixture run has Relocate on
    r = m["ranges"]["need_high_quantile"]
    assert r["min"] <= r["default"] <= r["max"]
    assert m["banners"]["synthetic"]  # the fixture city is synthetic: the banner must say so


def test_verdicts_at_defaults_match_stored_verdicts(client, processed_fixture_dir):
    m = _meta(client)
    cls, year = m["classes"][0]["id"], m["years"][0]
    d = client.post("/api/verdicts", json={"charger_class": cls, "year": year}).json()
    assert d["changed"] == 0
    stored = pd.read_parquet(processed_fixture_dir / "verdicts.parquet")
    stored = stored[(stored["charger_class"] == cls) & (stored["year"] == year)]
    assert dict(zip(stored["cell"], stored["verdict"])) == {c["cell"]: c["verdict"] for c in d["cells"]}
    assert d["total"] == len(d["cells"])


def test_moving_a_threshold_is_clamped_and_reported(client):
    m = _meta(client)
    cls, year = m["classes"][0]["id"], m["years"][0]
    d = client.post("/api/verdicts", json={"charger_class": cls, "year": year, "need_high_quantile": 5.0}).json()
    assert d["applied"]["need_high_quantile"] == m["ranges"]["need_high_quantile"]["max"]
    cell = d["headline"][0]["cell"]
    card = client.post("/api/card", json={"cell": cell, "year": year, "need_high_quantile": 0.99}).json()
    assert card["thresholds_moved"] and card["thresholds_moved"][0]["name"] == "need_high_quantile"


def test_card_brief_and_unknown_cell(client):
    m = _meta(client)
    year = m["years"][0]
    cell = client.post("/api/verdicts", json={"charger_class": m["classes"][0]["id"], "year": year}).json()["headline"][0]["cell"]
    card = client.post("/api/card", json={"cell": cell, "year": year})
    assert card.status_code == 200
    body = card.json()
    assert body["cell"] == cell and body["classes"]
    json.dumps(body, allow_nan=False)  # no NaN reaches the browser
    brief = client.post("/api/brief", json={"cell": cell, "year": year})
    assert brief.status_code == 200 and "attachment" in brief.headers["content-disposition"]
    assert client.post("/api/card", json={"cell": "nope", "year": year}).status_code == 404


def test_screener_outside_pilot_and_unknown_category(client):
    m = _meta(client)
    q = {"lat": 0.0, "lon": 0.0, "category": m["categories"][0], "charger_class": m["classes"][0]["id"],
         "year": m["years"][0]}
    r = client.post("/api/screen", json=q).json()
    assert r["in_pilot"] is False and r["verdict"] is None
    assert client.post("/api/screen", json={**q, "category": "not a category"}).status_code == 422


def test_overview_evidence_and_geo_are_json_safe(client):
    for path in ("/api/overview", "/api/evidence", "/api/geo/pune"):
        r = client.get(path)
        assert r.status_code == 200, path
        json.dumps(r.json(), allow_nan=False)
    sections = [s["id"] for s in client.get("/api/evidence").json()["sections"]]
    assert sections[0] == "flags" and "truecount" in sections and "defaults" in sections
    assert "connectors" in sections


def test_relocate_not_listed_when_the_rule_is_off(processed_fixture_dir, tmp_path):
    import shutil
    out = tmp_path / "processed"
    shutil.copytree(processed_fixture_dir, out)
    a = json.loads((out / "assumptions.json").read_text())
    a["settings"]["verdict"]["relocate_rings"] = 0
    (out / "assumptions.json").write_text(json.dumps(a))
    ids = [v["id"] for v in TestClient(create_app(str(out))).get("/api/meta").json()["verdicts"]]
    assert "relocate" not in ids and ids == [v for v in HEADLINE_ORDER if v != "relocate"]



def test_district_rows_say_no_listed_station_instead_of_not_measured():
    """A district with EVs but 0 open-data stations has no ratio because there is nothing to divide by, not
    because anything is unmeasured: the table says so. A real ratio and a truly missing EV count are unchanged."""
    import pandas as pd
    from webapp.report import district_rows

    df = pd.DataFrame({"district": ["Washim", "Pune", "Nowhere"], "open_data_stations": [0, 60, 2],
                       "ev_registered": [4628.0, 301897.0, None], "ev_per_station": [None, 5031.6, None]})
    rows = {r["district"]: r for r in district_rows(df)}
    assert rows["Washim"]["ev_per_station"] == "no listed station" and rows["Washim"]["ev_registered"] == 4628
    assert rows["Pune"]["ev_per_station"] == 5031.6
    assert rows["Nowhere"]["ev_per_station"] is None          # EVs unknown: still "not measured" in the table


def test_district_rows_with_official_stations_keep_the_ratio():
    """With BEE official counts, a district with 0 open-data stations still has EVs per official station."""
    import pandas as pd
    from webapp.report import district_rows

    df = pd.DataFrame({"district": ["Washim"], "stations": [13], "open_data_stations": [0], "ratio": [0.0],
                       "ev_registered": [4628.0], "ev_per_station": [356.0]})
    (row,) = district_rows(df)
    assert row["stations"] == 13 and row["ev_per_station"] == 356.0 and row["ratio"] == 0.0


def test_registration_series_reads_complete_when_no_month_was_imputed():
    """A check that passed must not read like a gap: 0 imputed months in every segment shows 'complete'; any
    imputed month keeps the disclosure with its counts."""
    from webapp.report import registration_fact

    ok = registration_fact({"e2w": 0, "e3w": 0, "ecar": 0})
    assert ok["label"] == "Registration series" and ok["value"] == "complete"
    assert "missing" not in ok["detail"].lower() and "e2w, e3w, ecar" in ok["detail"]
    gap = registration_fact({"e2w": 2, "e3w": 0, "ecar": 0})
    assert gap["label"] == "Registration months imputed as 0" and gap["value"] == "e2w 2, e3w 0, ecar 0"
    assert registration_fact({}) is None
