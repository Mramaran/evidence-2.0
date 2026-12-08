"""FastAPI server for the React dashboard. Same inputs and the same verdict engine as the Streamlit pages;
it makes no network call and serves the built front end from web/dist when present."""
from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from evidence.brief import (CLASS_LABELS, DEMAND_LABEL, ESTIMATE_LABEL, RULE_WORDING, UNVERIFIED_RULE_NOTE,
                            USE_BAND_WORDING, card, new_use_text, placeholder_notice, render_brief)
from evidence.sites.screener import screen_proposal
from evidence.verdict.engine import HEADLINE_ORDER, VERDICT_LABELS, decide, need_thresholds

from . import report
from .data import Store, clean

DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


class Thresholds(BaseModel):
    need_high_quantile: float | None = None
    access_low: float | None = None
    very_low: float | None = None


class VerdictQuery(Thresholds):
    charger_class: str
    year: int


class CardQuery(Thresholds):
    cell: str
    year: int


class ScreenQuery(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    category: str
    charger_class: str
    year: int


def use_rank(inputs: pd.DataFrame) -> pd.Series:
    """Expected-use percentile rank (0-100) within the city, among covered cells of the same class and year."""
    covered = inputs["in_coverage"].astype("boolean").fillna(False).astype(bool)
    use = inputs["expected_use"].astype(float).where(covered)
    return use.groupby([inputs["charger_class"], inputs["year"]]).rank(pct=True) * 100.0


def create_app(root: str | None = None) -> FastAPI:
    store = Store(root)
    app = FastAPI(title="EVidence 2.0", docs_url=None, redoc_url=None)

    def ranges() -> dict:
        v = store.settings["verdict"]
        access_default = float(v["access_low"])
        access_max = max(2.0 * access_default, 0.1)
        bands = store.settings["expected_use"]["bands"]
        return {
            "need_high_quantile": {"min": round(float(v["need_low_quantile"]) + 0.01, 2), "max": 0.99, "step": 0.01,
                                   "default": float(v["need_high_quantile"])},
            "access_low": {"min": 0.0, "max": access_max, "step": access_max / 100.0, "default": access_default},
            "very_low": {"min": 0.0, "max": float(bands["low"]), "step": 0.001, "default": float(bands["very_low"])},
        }

    def live_settings(t: Thresholds) -> dict:
        """The pipeline's settings with the requested cut-offs, each clamped to its slider range."""
        live = copy.deepcopy(store.settings)
        r = ranges()

        def clamp(name: str, value: float | None) -> float:
            if value is None:
                return r[name]["default"]
            return min(max(float(value), r[name]["min"]), r[name]["max"])

        live["verdict"]["need_high_quantile"] = clamp("need_high_quantile", t.need_high_quantile)
        live["verdict"]["access_low"] = clamp("access_low", t.access_low)
        if store.settings["features"]["expected_use"]:
            live["expected_use"]["bands"]["very_low"] = clamp("very_low", t.very_low)
        return live

    def completeness():
        return (store.metrics.get("completeness") or {}).get("completeness_upper")

    @lru_cache(maxsize=64)
    def run(settings_json: str) -> pd.DataFrame:
        s = json.loads(settings_json)
        return decide(store.inputs, s, completeness(), need_thresholds(store.inputs, s))

    def current(live: dict) -> pd.DataFrame:
        out = run(json.dumps(live, sort_keys=True))
        # Stability was measured at the pipeline's thresholds; carried over to the re-run verdicts.
        return out.merge(store.verdicts[["cell", "charger_class", "year", "stability"]],
                         on=["cell", "charger_class", "year"], how="left")

    def base() -> pd.DataFrame:
        return run(json.dumps(store.settings, sort_keys=True))

    # --- metadata and static layers ---------------------------------------------------------
    @app.get("/api/meta")
    def meta():
        s, m = store.settings, store.metrics
        cells = store.cells_geo.get("features", [])
        lat = sum(f["properties"]["lat"] for f in cells) / len(cells) if cells else 18.52
        lon = sum(f["properties"]["lon"] for f in cells) / len(cells) if cells else 73.86
        n_syn = int(m.get("n_synthetic_records") or 0)
        return clean({
            "pilot_name": s["pilot"]["name"],
            "classes": [{"id": c, "label": CLASS_LABELS.get(c, c)} for c in s["classes"]["must_have"]],
            "years": [int(y) for y in s["pilot"]["years"]],
            # A verdict the build cannot produce is not listed: Relocate is off when relocate_rings is 0.
            "verdicts": [{"id": v, "label": VERDICT_LABELS[v]} for v in HEADLINE_ORDER
                         if not (v == "relocate" and int(s["verdict"].get("relocate_rings") or 0) == 0)],
            "rule_wording": RULE_WORDING,
            "use_on": bool(s["features"]["expected_use"]),
            "ranges": ranges(),
            "estimate_label": ESTIMATE_LABEL,
            "demand_label": DEMAND_LABEL,
            "centre": [lon, lat],
            "categories": list(store.assumptions.get("pm_edrive") or {}),
            "banners": {
                "synthetic": (f"Synthetic data: {n_syn} record(s) behind this build are synthetic. These results are "
                              "not findings about a real place.") if n_syn > 0 else None,
                "placeholder": placeholder_notice(m),
            },
            "headline": {"verdict_counts": m.get("verdict_counts") or {},
                         "completeness_upper": completeness(),
                         "register_size": (m.get("completeness") or {}).get("register_size"),
                         "stability_mean": m.get("stability_mean"),
                         "matching": m.get("matching")},
        })

    @app.get("/api/geo/pune")
    def geo_pune():
        sites = store.sites
        located = sites[sites["lat"].notna() & sites["lon"].notna() & sites["tier"].isin(["A", "B", "C"])]
        return clean({
            "boundary": store.geojson("boundary.geojson"),
            "roads": store.geojson("major_roads.geojson"),
            "squares": store.geojson("squares.geojson"),
            "cells": store.cells_geo,
            "sites": [{"position": [float(r.lon), float(r.lat)], "tier": r.tier,
                       "name": None if pd.isna(r.name) else str(r.name)} for r in located.itertuples(index=False)],
        })

    @app.get("/api/overview")
    def overview():
        return clean(report.overview(store))

    @app.get("/api/evidence")
    def evidence():
        return clean(report.evidence(store))

    # --- verdicts, card, brief ---------------------------------------------------------------
    @app.post("/api/verdicts")
    def verdicts(q: VerdictQuery):
        s = store.settings
        if q.charger_class not in s["classes"]["must_have"] or q.year not in [int(y) for y in s["pilot"]["years"]]:
            raise HTTPException(422, "unknown charger class or year")
        live = live_settings(q)
        cur, b, inputs = current(live), base(), store.inputs
        sel = ((inputs["charger_class"] == q.charger_class) & (inputs["year"] == q.year)).to_numpy()
        changed = int((b["verdict"].to_numpy()[sel] != cur["verdict"].to_numpy()[sel]).sum())
        view = inputs[sel].reset_index(drop=True)
        cells = [{"cell": c, "verdict": v, "kwh_p50": k, "access": a}
                 for c, v, k, a in zip(view["cell"], cur["verdict"].to_numpy()[sel], view["kwh_p50"], view["access"])]
        rank = {v: i for i, v in enumerate(HEADLINE_ORDER)}
        yr = cur[(cur["year"] == q.year) & cur["charger_class"].isin(s["classes"]["must_have"])]
        head = yr.assign(_r=yr["verdict"].map(rank)).groupby("cell")["_r"].min()
        order = sorted(head.index, key=lambda c: (head[c], c))
        counts = pd.Series([c["verdict"] for c in cells]).value_counts().to_dict()
        return clean({"cells": cells, "changed": changed, "total": int(sel.sum()), "counts": counts,
                      "headline": [{"cell": c, "verdict": HEADLINE_ORDER[int(head[c])]} for c in order],
                      "applied": {"need_high_quantile": live["verdict"]["need_high_quantile"],
                                  "access_low": live["verdict"]["access_low"],
                                  "very_low": live["expected_use"]["bands"]["very_low"]}})

    def _card_args(q: CardQuery):
        if q.cell not in set(store.inputs["cell"]):
            raise HTTPException(404, "cell not in the pilot area")
        live = live_settings(q)
        inputs = store.inputs.assign(use_rank=use_rank(store.inputs))
        return (q.cell, q.year, current(live), inputs, store.candidates, store.metrics, live), \
            {"baseline": store.settings, "thresholds": need_thresholds(store.inputs, live)}

    @app.post("/api/card")
    def cell_card(q: CardQuery):
        args, kw = _card_args(q)
        info = card(*args, **kw)
        info["rule_unverified_note"] = UNVERIFIED_RULE_NOTE if int(store.metrics.get("n_unverified_rules") or 0) else ""
        return clean(info)

    @app.post("/api/brief")
    def brief(q: CardQuery):
        args, kw = _card_args(q)
        html = render_brief(*args, **kw)
        return HTMLResponse(html, headers={
            "Content-Disposition": f'attachment; filename="brief_{q.cell}_{q.year}.html"'})

    # --- screener ----------------------------------------------------------------------------
    @app.post("/api/screen")
    def screen(q: ScreenQuery):
        s = store.settings
        categories = store.assumptions.get("pm_edrive") or {}
        if q.category not in categories:
            raise HTTPException(422, "unknown site category")
        r = screen_proposal(q.lat, q.lon, q.category, q.charger_class, q.year, store.verdicts, store.inputs, s,
                            categories)
        out = dict(r)
        out["use_text"] = None
        if r.get("verdict") is not None and s["features"]["expected_use"]:
            use = r["new_charger_use"]
            band = USE_BAND_WORDING.get(r["expected_use_band"], r["expected_use_band"])
            value = "" if use is None or pd.isna(use) else f" ({new_use_text(use, s['gap']['catchment_km'][q.charger_class])})"
            out["use_text"] = f"{band}{value}, {ESTIMATE_LABEL}"
        if r.get("rule_result") is not None:
            note = UNVERIFIED_RULE_NOTE if int(store.metrics.get("n_unverified_rules") or 0) > 0 else ""
            out["rule_text"] = RULE_WORDING.get(r["rule_result"], r["rule_result"]) + note
        return clean(out)

    # --- front end ---------------------------------------------------------------------------
    if DIST.exists():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

        @app.get("/{path:path}")
        def spa(path: str):
            f = (DIST / path).resolve()
            if path and f.is_file() and DIST.resolve() in f.parents:
                return FileResponse(f)
            return FileResponse(DIST / "index.html")
    else:
        @app.get("/")
        def no_build():
            return Response("Front end not built. Run: cd web && npm install && npm run build", media_type="text/plain")

    return app


app = create_app()
