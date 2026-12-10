"""Pune verdict map, threshold panel and cell card. Reads only data/processed/."""
from __future__ import annotations

import copy
import json

import pandas as pd
import pydeck as pdk
import streamlit as st

from app.lib import RULE_COLOURS, TIER_COLOURS, VERDICT_COLOURS, load, synthetic_banner, use_rank
from evidence.brief import CLASS_LABELS, DEMAND_LABEL, ESTIMATE_LABEL, RULE_WORDING, card, render_brief
from evidence.verdict.engine import HEADLINE_ORDER, VERDICT_LABELS, decide, need_thresholds

st.set_page_config(page_title="Pune verdict map", layout="wide")
st.title("Pune: verdict map")

metrics = load("metrics.json")
settings = load("assumptions.json")["settings"]  # the settings the pipeline ran with
synthetic_banner(metrics)

inputs = load("verdict_inputs.parquet")
inputs["use_rank"] = use_rank(inputs)
stored = load("verdicts.parquet")
candidates = load("candidates.parquet")
sites = load("sites.parquet")
completeness = (metrics.get("completeness") or {}).get("completeness_upper")
use_on = bool(settings["features"]["expected_use"])
classes = list(settings["classes"]["must_have"])
years = [int(y) for y in settings["pilot"]["years"]]
verdict_cfg = settings["verdict"]
bands = settings["expected_use"]["bands"]

# --- sidebar ----------------------------------------------------------------------
side = st.sidebar
cls = side.selectbox("Charger class", classes, index=classes.index("car") if "car" in classes else 0,
                     format_func=lambda c: CLASS_LABELS.get(c, c))
year = side.selectbox("Year", years, format_func=lambda y: f"{y} (today)" if y == years[0] else str(y))

side.subheader("Layers")
show_verdict = side.checkbox("Verdict", value=True)
show_demand = side.checkbox("Demand", value=False)
show_access = side.checkbox("Accessibility", value=False)
show_chargers = side.checkbox("Chargers by tier", value=False)
show_rule = side.checkbox("Rule check", value=False)

side.subheader("Thresholds")
need_high = side.slider("Need: high above this quantile", min_value=float(verdict_cfg["need_low_quantile"]) + 0.01,
                        max_value=0.99, value=float(verdict_cfg["need_high_quantile"]), step=0.01,
                        key="need_high_quantile")
access_default = float(verdict_cfg["access_low"])
access_low = side.slider("Accessibility: low below", min_value=0.0, max_value=max(2.0 * access_default, 0.1),
                         value=access_default, step=max(2.0 * access_default, 0.1) / 100.0, key="access_low")
live = copy.deepcopy(settings)
live["verdict"]["need_high_quantile"] = need_high
live["verdict"]["access_low"] = access_low
if use_on:
    very_low = side.slider(f"Expected use: very low below ({ESTIMATE_LABEL})", min_value=0.0,
                           max_value=float(bands["low"]), value=float(bands["very_low"]), step=0.001,
                           format="%.3f", key="very_low")
    live["expected_use"]["bands"]["very_low"] = very_low


@st.cache_data(show_spinner=False)
def _decide(frame: pd.DataFrame, settings_json: str, comp) -> pd.DataFrame:
    s = json.loads(settings_json)
    return decide(frame, s, comp, need_thresholds(frame, s))


def _run(s: dict) -> pd.DataFrame:
    return _decide(inputs.drop(columns=["use_rank"]), json.dumps(s, sort_keys=True), completeness)


base = _run(settings)
current = _run(live)
# Stability was measured at the pipeline's thresholds; it is carried over to the re-run verdicts.
current = current.merge(stored[["cell", "charger_class", "year", "stability"]],
                        on=["cell", "charger_class", "year"], how="left")
# Need cut-offs at the live thresholds, shown next to the need on the card and in the brief.
live_thresholds = need_thresholds(inputs.drop(columns=["use_rank"]), live)

sel = ((inputs["charger_class"] == cls) & (inputs["year"] == year)).to_numpy()
changed = int((base["verdict"].to_numpy()[sel] != current["verdict"].to_numpy()[sel]).sum())
side.caption(f"{changed} of {int(sel.sum())} cells change verdict ({CLASS_LABELS.get(cls, cls)}, {year})")

# --- map --------------------------------------------------------------------------
view = inputs[sel].reset_index(drop=True)
view["verdict"] = current["verdict"].to_numpy()[sel]


def _ramp(values: pd.Series, low: list[int], high: list[int]) -> list[list[int]]:
    """Linear colour ramp over 0..max; grey for missing."""
    v = values.astype(float)
    top = v.max()
    out = []
    for x in v:
        if pd.isna(x):
            out.append([200, 200, 200, 120])
            continue
        t = x / top if top and top > 0 else 0.0
        out.append([round(a + (b - a) * t) for a, b in zip(low, high)] + [170])
    return out


def _hex_layer(layer_id: str, colours: list[list[int]], labels: list[str],
               lines: list[list[int]] | None = None) -> pdk.Layer:
    lines = lines or [[255, 255, 255, 255]] * len(colours)
    data = [{"cell": c, "colour": col, "line": ln, "label": lab}
            for c, col, ln, lab in zip(view["cell"], colours, lines, labels)]
    return pdk.Layer("H3HexagonLayer", data=data, id=layer_id, get_hexagon="cell", get_fill_color="colour",
                     get_line_color="line", line_width_min_pixels=1, extruded=False, pickable=True)


def _with_fill(geojson: dict, colour_of) -> dict:
    features = [{**f, "properties": {**(f.get("properties") or {}), "fill": colour_of(f.get("properties") or {})}}
                for f in geojson.get("features", [])]
    return {"type": "FeatureCollection", "features": features}


layers = [
    pdk.Layer("GeoJsonLayer", data=load("boundary.geojson"), id="boundary", stroked=True, filled=True,
              get_fill_color=[240, 240, 240, 255], get_line_color=[60, 60, 60], line_width_min_pixels=2),
]
if show_rule:
    squares = _with_fill(load("squares.geojson"),
                         lambda p: RULE_COLOURS.get(p.get("result"), [200, 200, 200]) + [110])
    layers.append(pdk.Layer("GeoJsonLayer", data=squares, id="rule_check", stroked=True, filled=True,
                            get_fill_color="properties.fill", get_line_color=[120, 120, 120],
                            line_width_min_pixels=1))
if show_demand:
    layers.append(_hex_layer("demand", _ramp(view["kwh_p50"], [255, 247, 188], [204, 76, 2]),
                             [f"Demand P50: {x:,.0f} kWh/day ({DEMAND_LABEL})" if pd.notna(x)
                              else "Demand: missing" for x in view["kwh_p50"]]))
if show_access:
    layers.append(_hex_layer("accessibility", _ramp(view["access"], [237, 248, 251], [0, 109, 44]),
                             [f"Accessibility: {x:.3f}" if pd.notna(x) else "Accessibility: missing"
                              for x in view["access"]]))
if show_verdict:
    # Not enough evidence: no fill, grey outline, so it never rests on colour alone (spec 2026-12-10).
    nee = view["verdict"] == "not_enough_evidence"
    layers.append(_hex_layer("verdict", [VERDICT_COLOURS[v] + [0 if v == "not_enough_evidence" else 190]
                                         for v in view["verdict"]],
                             [VERDICT_LABELS[v] for v in view["verdict"]],
                             [VERDICT_COLOURS["not_enough_evidence"] + [255] if n else [255, 255, 255, 255]
                              for n in nee]))
layers.append(pdk.Layer("GeoJsonLayer", data=load("major_roads.geojson"), id="major_roads", stroked=True,
                        filled=False, get_line_color=[90, 90, 90], line_width_min_pixels=1))
if show_chargers:
    located = sites[sites["lat"].notna() & sites["lon"].notna() & sites["tier"].isin(list(TIER_COLOURS))]
    points = [{"position": [float(r.lon), float(r.lat)], "colour": TIER_COLOURS[r.tier], "label": f"Tier {r.tier}"}
              for r in located.itertuples(index=False)]
    layers.append(pdk.Layer("ScatterplotLayer", data=points, id="chargers", get_position="position",
                            get_fill_color="colour", get_radius=60, radius_min_pixels=4, pickable=True,
                            stroked=True, get_line_color=[14, 21, 19], line_width_min_pixels=1))

cells_geo = load("cells.geojson")
lats = [f["properties"]["lat"] for f in cells_geo.get("features", [])]
lons = [f["properties"]["lon"] for f in cells_geo.get("features", [])]
view_state = pdk.ViewState(latitude=sum(lats) / len(lats) if lats else 18.52,
                           longitude=sum(lons) / len(lons) if lons else 73.86, zoom=11)

left, right = st.columns([3, 2])
with left:
    # map_provider=None: no basemap tiles are fetched; boundary and roads make the map readable.
    deck = pdk.Deck(layers=layers, initial_view_state=view_state, map_provider=None,
                    tooltip={"text": "{label}"})
    st.pydeck_chart(deck)
    legend = " ".join(
        (f'<span style="display:inline-block;width:0.8em;height:0.8em;border:1.5px dashed rgb({c[0]},{c[1]},{c[2]});'
         if v == "not_enough_evidence" else
         f'<span style="display:inline-block;width:0.8em;height:0.8em;background:rgb({c[0]},{c[1]},{c[2]});')
        + f'margin:0 0.3em 0 0.8em"></span>{VERDICT_LABELS[v]}' for v, c in VERDICT_COLOURS.items())
    st.markdown(legend, unsafe_allow_html=True)
    if show_rule:
        st.caption("Rule check (1 km squares): " + ", ".join(RULE_WORDING[k] for k in RULE_COLOURS))
    if show_chargers:
        st.caption("Chargers: located sites coloured by evidence tier (A, B, C). Tier D records have no location.")

# --- cell card ----------------------------------------------------------------------
rank = {v: i for i, v in enumerate(HEADLINE_ORDER)}
year_rows = current[current["year"] == year]
head = (year_rows[year_rows["charger_class"].isin(classes)].assign(_r=year_rows["verdict"].map(rank))
        .groupby("cell")["_r"].min())
order = sorted(head.index, key=lambda c: (head[c], c))

with right:
    cell = st.selectbox("Cell", order, format_func=lambda c: f"{c} ({VERDICT_LABELS[HEADLINE_ORDER[head[c]]]})",
                        key="cell")
    if cell is not None:
        info = card(cell, year, current, inputs, candidates, metrics, live, baseline=settings,
                    thresholds=live_thresholds)
        st.subheader(f"Cell {cell}")
        st.markdown(f"**Headline verdict: {info['headline_label']}**")
        if info["thresholds_moved"]:
            st.caption("Thresholds moved: verdicts re-run at "
                       + "; ".join(f"{t['name']} {t['pipeline']} → {t['now']}" for t in info["thresholds_moved"])
                       + ". Stability was measured only at the pipeline's cut-offs, so it is not shown.")
        for c in info["classes"]:
            st.markdown(f"#### {c['class_label']}: {c['verdict_label']}")
            lines = [
                "**Why:** " + "; ".join(c["reasons"]),
                f"**Confidence:** {c['confidence']}",
                f"**Stability:** {c['stability_text']}",
                "**Numbers behind it:** " + "; ".join(c["numbers"]),
                f"**Need (P10 – P50 – P90):** {c['need']} ({c['need_label']})",
                "**Supply in reach:** " + "; ".join(f"{k}: {n}" for k, n in c["supply"].items()),
            ]
            if c["use_on"]:
                rank_text = f"; {c['use_rank']} within the city" if c["use_rank"] else ""
                lines.append(f"**Expected use:** {c['use_text']}, {ESTIMATE_LABEL}{rank_text}")
                if c["new_use"]:
                    lines.append(f"**Expected use of one new standard charger here:** {c['new_use']}, {ESTIMATE_LABEL}")
            lines += [
                f"**Rule check:** {c['rule']}",
                f"**Conflict:** {c['conflict']}",
                "**Unknowns:** " + (" ".join(c["unknowns"]) if c["unknowns"] else "None recorded"),
                f"**Next action:** {c['next_action']}",
            ]
            if c["config"]:
                cfg = c["config"]
                lines.append(f"**Indicative configuration:** {cfg['ports_min']} – {cfg['ports_max']} ports "
                             f"at {cfg['kw_per_port']} kW")
            st.markdown("\n\n".join(lines))
            if c["verdict"] in ("build", "upgrade"):
                if c["candidates"]:
                    st.markdown("**Ranked candidate sites**")
                    table = pd.DataFrame([
                        {"rank": i + 1, "candidate": k["name"], "kind": k["kind"], "score": k["score"],
                         **{x["criterion"]: (None if x["missing"] else x["value"]) for x in k["contributions"]}}
                        for i, k in enumerate(c["candidates"])])
                    st.dataframe(table, hide_index=True)
                    st.caption("Criterion columns are contributions to the score; an empty cell is a missing "
                               "factor, not a zero.")
                else:
                    st.caption("No candidate sites listed in or next to this cell.")
        html = render_brief(cell, year, current, inputs, candidates, metrics, live, baseline=settings,
                            thresholds=live_thresholds)
        st.download_button("Download decision brief (HTML)", data=html, file_name=f"brief_{cell}_{year}.html",
                           mime="text/html")
