"""Proposal screener: the verdict and modelled use for a proposed site's cell. Reads only data/processed/."""
from __future__ import annotations

import math

import streamlit as st

from app.lib import load, synthetic_banner
from evidence.brief import (CLASS_LABELS, ESTIMATE_LABEL, RULE_WORDING, UNVERIFIED_RULE_NOTE, USE_BAND_WORDING,
                            new_use_text)
from evidence.sites.screener import screen_proposal

st.set_page_config(page_title="Proposal screener", layout="wide")
st.title("Proposal screener")

metrics = load("metrics.json")
assumptions = load("assumptions.json")
settings = assumptions["settings"]
categories = assumptions["pm_edrive"]  # R5: PM E-DRIVE notes come from data/processed
synthetic_banner(metrics)
verdicts = load("verdicts.parquet")
inputs = load("verdict_inputs.parquet")
classes = list(settings["classes"]["must_have"])
years = [int(y) for y in settings["pilot"]["years"]]

cells = load("cells.geojson").get("features", [])
lat0 = sum(f["properties"]["lat"] for f in cells) / len(cells) if cells else 18.52
lon0 = sum(f["properties"]["lon"] for f in cells) / len(cells) if cells else 73.86

st.markdown("Enter a proposed site. The screener reports the verdict for the H3 cell the site falls in.")
left, right = st.columns(2)
with left:
    lat = st.number_input("Latitude", min_value=-90.0, max_value=90.0, value=round(lat0, 5), step=0.001,
                          format="%.5f", key="lat")
    lon = st.number_input("Longitude", min_value=-180.0, max_value=180.0, value=round(lon0, 5), step=0.001,
                          format="%.5f", key="lon")
    category = st.selectbox("Site category", list(categories), key="category")
with right:
    cls = st.selectbox("Charger class", classes, index=classes.index("car") if "car" in classes else 0,
                       format_func=lambda c: CLASS_LABELS.get(c, c), key="charger_class")
    year = st.selectbox("Year", years, format_func=lambda y: f"{y} (today)" if y == years[0] else str(y),
                        key="year")

result = screen_proposal(lat, lon, category, cls, year, verdicts, inputs, settings, categories)

st.header("Result")
if not result["in_pilot"]:
    st.warning("Outside pilot coverage: this point is not in a cell of the pilot area, so no verdict is given.")
elif result["verdict"] is None:
    st.markdown(f"**Cell:** {result['cell']}")
    st.info(f"No verdict for {CLASS_LABELS.get(cls, cls)} in {year} in this cell.")
else:
    lines = [f"**Cell:** {result['cell']}", f"**Verdict for the cell:** {result['verdict_label']}"]
    if settings["features"]["expected_use"]:
        use = result["new_charger_use"]
        band = USE_BAND_WORDING.get(result["expected_use_band"], result["expected_use_band"])
        value = ("" if use is None or math.isnan(use)
                 else f" ({new_use_text(use, settings['gap']['catchment_km'][cls])})")
        lines.append(f"**Expected use of one new standard charger here:** {band}{value}, {ESTIMATE_LABEL}")
    rule_note = UNVERIFIED_RULE_NOTE if int(metrics.get("n_unverified_rules") or 0) > 0 else ""
    lines.append(f"**Rule check:** {RULE_WORDING.get(result['rule_result'], result['rule_result'])}{rule_note}")
    lines.append(f"**Conflict:** {result['conflict'] or 'None'}")
    st.markdown("\n\n".join(lines))

if result["in_pilot"]:
    note = result["category_note"]
    st.info(f"PM E-DRIVE note for {category} sites (information only, not an eligibility decision): "
            + (note if note else "no note recorded for this category."))
