"""The India overview and the Evidence page as structured data. Wording follows the Streamlit pages
(app/Home.py, app/pages/2_Evidence.py) so both front ends say the same thing.

Block types: "flags" (items), "fact" (label, value, detail), "text" (text), "table" (columns, rows),
"missing" (label, reason).
"""
from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd

from evidence.brief import CLASS_LABELS, ESTIMATE_LABEL, parameter_rows, team_range_items
from evidence.verdict.engine import VERDICT_LABELS

from .data import Store, clean, records

OPEN_DATA = "open-data listings, not a census"


# --- formatting (same as the Evidence page) ----------------------------------------------
def pct(x) -> str:
    x = float(x) * 100.0
    return f"{x:,.0f}%" if abs(x) >= 100 else f"{x:.3g}%"


def num(x, digits: int = 3) -> str:
    return f"{float(x):.{digits}g}"


def _cell(value, fmt, reason: str) -> str:
    return f"not measured: {reason}" if value is None else fmt(value)


def _flatten(obj, prefix: str = "") -> list[tuple[str, object]]:
    if isinstance(obj, dict):
        return [row for k, v in obj.items() for row in _flatten(v, f"{prefix}.{k}" if prefix else str(k))]
    return [(prefix, obj)]


def _text(value) -> str:
    if value is None:
        return ""
    return json.dumps(value) if isinstance(value, (list, dict, bool)) else str(value)


def _is_placeholder(value) -> bool:
    return isinstance(value, str) and "PLACEHOLDER" in value


def fact(label: str, value: str, detail: str = "") -> dict:
    return {"type": "fact", "label": label, "value": value, "detail": detail}


def registration_fact(imputed: dict) -> dict | None:
    """The registration-series check. With no month imputed in any segment it reads as complete; otherwise it
    discloses how many months were filled with 0 per segment."""
    if not imputed:
        return None
    if all(int(n) == 0 for n in imputed.values()):
        return fact("Registration series", "complete",
                    f"Every month from the first registration to the latest is present for {', '.join(imputed)}; "
                    "no value was filled in.")
    return fact("Registration months imputed as 0", ", ".join(f"{s} {int(n)}" for s, n in imputed.items()),
                "A month missing inside a segment's series is filled with 0 registrations; this lowers "
                "demand, most of all when it falls near the end of the series.")


def missing(label: str, reason: str) -> dict:
    return {"type": "missing", "label": label, "reason": reason}


def table(columns: list[str], rows: list[dict]) -> dict:
    return {"type": "table", "columns": columns, "rows": clean(rows)}


def text(s: str) -> dict:
    return {"type": "text", "text": s}


# --- overview -------------------------------------------------------------------------------
def _geo(gdf, props: list[str]) -> dict:
    if not isinstance(gdf, gpd.GeoDataFrame) or not gdf.geometry.notna().any():
        return {"type": "FeatureCollection", "features": []}
    g = gdf[[c for c in props if c in gdf.columns] + ["geometry"]]
    g = g[g.geometry.notna()]
    if g.crs is not None:
        g = g.to_crs("EPSG:4326")
    # Display only: about 1 km of simplification keeps state and district outlines readable and the payload small.
    g = g.assign(geometry=g.geometry.simplify(0.01, preserve_topology=True))
    return json.loads(g.to_json())


def _dates(states: pd.DataFrame, col: str) -> str:
    found = sorted({str(x) for x in states[col].dropna()}) if col in states else []
    return ", ".join(found) if found else "date not recorded"


def district_rows(districts: pd.DataFrame) -> list[dict]:
    """Maharashtra district table rows. EVs per station use the official (BEE) station count when the build has
    it. Without it they use open-data stations, and with 0 of those there is nothing to divide by, so the cell
    says "no listed station" instead of the table's empty-value wording ("not measured")."""
    cols = [c for c in ["district", "stations", "open_data_stations", "ratio", "ev_registered", "ev_per_station"]
            if c in districts.columns]
    rows = records(districts, cols)
    for r in rows:
        if r.get("stations") is None and r.get("open_data_stations") == 0 and r.get("ev_registered") is not None:
            r["ev_per_station"] = "no listed station"
    return rows


def overview(store: Store) -> dict:
    states, points, districts = store.states, store.points, store.districts
    state_cols = ["state", "stations", "open_data_stations", "ratio", "ev_registered", "ev_per_station"]
    district_cols = [c for c in ["district", "stations", "open_data_stations", "ratio", "ev_registered",
                                 "ev_per_station"] if c in districts.columns]
    return {
        "states": _geo(states, state_cols),
        "state_rows": records(states, state_cols),
        "stations_as_of": _dates(states, "stations_as_of"),
        "ev_as_of": _dates(states, "ev_as_of"),
        "points": [[float(r.lon), float(r.lat), int(r.n_sources)] for r in points.itertuples(index=False)],
        "districts": _geo(districts, district_cols),
        "district_rows": district_rows(districts) if len(districts) else [],
        "open_data_label": OPEN_DATA,
    }


# --- evidence -------------------------------------------------------------------------------
def _flagged(store: Store) -> tuple[list[str], list[dict]]:
    metrics, assumptions, settings = store.metrics, store.assumptions, store.settings
    flagged: list[str] = []
    if assumptions.get("fixture_run"):
        flagged.append("Build: fixture run on the synthetic fixture city, not a real place")
    if int(metrics.get("n_synthetic_records") or 0) > 0:
        flagged.append(f"Records: {int(metrics['n_synthetic_records'])} synthetic record(s) behind this build")
    param_rows = [{**{k: v for k, v in r.items() if k != "team_range"},
                   "basis": "team-set range" if r["team_range"] else "cited"}
                  for r in parameter_rows(assumptions)]
    for rule in assumptions.get("rules") or []:
        marks = [f"{k}: {v}" for k, v in rule.items() if _is_placeholder(v)]
        if not rule.get("verified") or marks:
            state = "unverified" if not rule.get("verified") else "verified"
            flagged.append(f"Rule {rule.get('id')} ({state}, placeholder wording): " + "; ".join(marks)
                           if marks else f"Rule {rule.get('id')} ({state})")
    for category, note in (assumptions.get("pm_edrive") or {}).items():
        if _is_placeholder(note):
            flagged.append(f"PM E-DRIVE note for {category} (placeholder): {note}")
    for key, value in _flatten(settings):
        if _is_placeholder(value):
            flagged.append(f"Setting {key} (placeholder): {value}")
    return flagged, param_rows


def _truecount(store: Store) -> list[dict]:
    metrics, settings = store.metrics, store.settings
    out: list[dict] = []
    shares = metrics.get("tier_shares")
    if shares is None:
        out.append(missing("Tier shares", "no site is in the pilot register."))
    else:
        out.append({"type": "tiers", "label": "Share of sites by evidence tier",
                    "shares": {k: float(v) for k, v in shares.items()}})
    rate = metrics.get("coord_valid_rate")
    if rate is None:
        out.append(missing("Coordinate validity rate", "no record is in the pilot area."))
    else:
        out.append(fact("Coordinate validity rate", pct(rate),
                        "of pilot records have valid coordinates. Pilot records are those with valid coordinates "
                        "inside the buffered pilot area, plus records with unusable coordinates attributed to the "
                        "pilot (swapped coordinates fall inside it, or the source names Pune or Pimpri-Chinchwad)."))
    bad = metrics.get("n_invalid_unattributed")
    if bad is not None:
        out.append(fact("Unusable coordinates, not attributable to the pilot", f"{int(bad)}",
                        "records from the all-India inputs; left out of the Pune register and its numbers."))
    age = metrics.get("record_age_days_median")
    if age is None:
        out.append(missing("Median record age", "no record carries a last-updated date."))
    else:
        out.append(fact("Median record age", f"{age:,.0f} days", "since last update, over pilot records with a date."))
    undated = metrics.get("n_records_undated")
    if undated:
        out.append(fact("Records with no last-updated date", f"{int(undated)}",
                        "Their age is unknown; they are not treated as stale, so a named single-source record "
                        "without a date can still be Tier B."))
    n_assumed = metrics.get("n_capacity_assumed")
    if n_assumed is not None:
        out.append(fact("Qualified sites with an assumed capacity", f"{int(n_assumed)}",
                        "power not listed, so the class default is used, or the port count is not listed and "
                        "taken as 1."))
    comp = metrics.get("completeness") or {}
    a, b = comp.get("source_a", "source A"), comp.get("source_b", "source B")
    if comp.get("completeness_upper") is None:
        out.append(missing("Register completeness (upper bound)",
                           f"no located site is listed by both {a} and {b}, so the two-source overlap estimate "
                           "cannot be made."))
    else:
        out.append(fact("Register completeness (upper bound)", pct(comp["completeness_upper"]),
                        f"Two-source overlap estimate between {a} and {b}: {comp.get('register_size')} located sites "
                        f"listed, {num(comp.get('n_est'))} estimated. The sources are not independent, so this is an "
                        "upper bound."))
    matching = metrics.get("matching")
    if matching is None:
        out.append(missing("Duplicate-matching precision and recall",
                           "no hand-labelled candidate pairs have been loaded (two annotators label pairs in "
                           "data/labels/pairs.csv)."))
    else:
        p = _cell(matching.get("precision"), pct, "no agreed pair is predicted a match")
        r = _cell(matching.get("recall"), pct, "no agreed pair is a true match")
        detail = (f"Scored on {matching.get('n_scored')} pairs across India the two annotators agree on "
                  f"({matching.get('n_scored_pilot', 0)} of them in Pune); {matching.get('n_disagreed')} pairs where "
                  "they disagree are left out. The matching rules are the same everywhere; the Pune pilot alone "
                  f"holds too few candidate pairs to measure them. Recall counts pairs within "
                  f"{settings['truecount']['sample_distance_m']} m.")
        mp = metrics.get("matching_pilot")
        if mp:
            pp = _cell(mp.get("precision"), pct, "no agreed pair is predicted a match")
            pr = _cell(mp.get("recall"), pct, "no agreed pair is a true match")
            detail += f" Pune pairs alone: precision {pp}; recall {pr}, on {mp.get('n_scored')} agreed pairs."
        out.append(fact("Duplicate matching", f"precision {p} · recall {r}", detail))
    return out


def _wattneed(store: Store) -> list[dict]:
    metrics, settings = store.metrics, store.settings
    out: list[dict] = []
    backtests = metrics.get("backtest") or {}
    if not backtests:
        out.append(missing("Forecast backtest", "no registration history for a must-have segment."))
    else:
        zero = "the holdout months total zero registrations"
        short = "the history is no longer than the holdout"
        rows = []
        for seg, b in backtests.items():
            m, n = b.get("wape_model"), b.get("wape_naive")
            reason = short if b.get("method") == "insufficient_history" else zero
            rows.append({"segment": seg, "method": b.get("method"), "training months": b.get("n_train"),
                         "model WAPE": _cell(m, pct, reason), "naive WAPE": _cell(n, pct, reason),
                         "model beats naive": "not measured" if m is None or n is None else
                         ("yes" if m < n else "no")})
        out.append(text(f"Forecast backtest per segment: last {settings['wattneed']['holdout_months']} months held "
                        "out; error as WAPE, lower is better; the naive baseline repeats the last training month."))
        out.append(table(["segment", "method", "training months", "model WAPE", "naive WAPE", "model beats naive"],
                         rows))
    reg = registration_fact(metrics.get("imputed_months") or {})
    if reg:
        out.append(reg)
    no_reg = metrics.get("classes_without_registrations") or []
    if no_reg:
        out.append({"type": "flags", "items": [
            "Charger classes with no registrations: " + ", ".join(CLASS_LABELS.get(c, c) for c in no_reg)
            + ". Every cell of these classes is Not enough evidence; demand is missing, not zero."]})
    top = metrics.get("sensitivity_top3") or []
    if not top:
        out.append(missing("Top sensitivity drivers", "no parameter varies across the Monte Carlo draws."))
    else:
        out.append(text("Top sensitivity drivers: absolute Spearman correlation with daily kWh over the Monte "
                        "Carlo draws."))
        out.append(table(["segment", "parameter", "abs. Spearman"],
                         [{"segment": t["segment"], "parameter": t["parameter"],
                           "abs. Spearman": num(t["abs_spearman"])} for t in top]))
    return out


def _gap(store: Store) -> list[dict]:
    metrics, settings = store.metrics, store.settings
    out: list[dict] = []
    rows = []
    for cls, by_year in (metrics.get("gini") or {}).items():
        for year, g in by_year.items():
            rows.append({"class": CLASS_LABELS.get(cls, cls), "year": year,
                         "Gini": _cell(g, num, "no covered cell has both accessibility and demand weight")})
    if rows:
        out.append(text("Gini coefficient of accessibility (demand-weighted; 0 is equal access)."))
        out.append(table(["class", "year", "Gini"], rows))
    else:
        out.append(missing("Gini coefficient of accessibility", "no covered cell was scored."))
    lo, hi = settings["expected_use"]["published_range"]
    reported = f"{pct(lo)} – {pct(hi)}"
    year0 = settings["pilot"]["years"][0]
    out.append(text(f"City-wide expected use, {year0} ({ESTIMATE_LABEL}): total public-charging demand divided by "
                    f"total deliverable capacity, against the reported range (industry estimates, 2026) of "
                    f"{reported}. Parameters are not tuned to reach this range."))
    no_reg = metrics.get("classes_without_registrations") or []
    implied = metrics.get("implied_public_share") or {}
    for cls, use in (metrics.get("citywide_use_2026") or {}).items():
        label = CLASS_LABELS.get(cls, cls)
        if use is None:
            out.append(missing(f"{label}, city-wide expected use",
                               "no registrations are mapped to this class, so its demand is missing."
                               if cls in no_reg else
                               "no qualified supply of this class is located in the pilot area, so demand cannot "
                               "be divided by capacity."))
            continue
        where = "inside" if lo <= use <= hi else ("below" if use < lo else "above")
        detail = f"{ESTIMATE_LABEL}, {where} the reported range of {reported}."
        if where != "inside":
            detail += (" Reported as it is. Likely causes: an incomplete register inflates it; the public-charging "
                       "share is the least certain input.")
        share = implied.get(cls)
        if share is None:
            detail += " Implied public-charging share: not measured."
        else:
            detail += (f" The public-charging share that {reported} utilisation would imply: "
                       f"{pct(share[0])} – {pct(share[1])}.")
        out.append(fact(f"{label}: city-wide expected use", pct(use), detail))
    return out


def _verdicts(store: Store) -> list[dict]:
    metrics, settings = store.metrics, store.settings
    out: list[dict] = []
    counts = metrics.get("verdict_counts") or {}
    out.append({"type": "counts", "label": "Verdict counts (cell × class × year)",
                "counts": [{"verdict": v, "label": VERDICT_LABELS.get(v, v), "n": int(n)} for v, n in counts.items()]})
    mean = metrics.get("stability_mean")
    if mean is None:
        out.append(missing("Verdict stability", "no verdict was computed."))
    else:
        out.append(fact("Verdict stability", pct(mean),
                        f"on average a cell keeps its verdict in this share of "
                        f"{settings['verdict']['stability_draws']} demand draws."))
    flips = metrics.get("flips") or {}
    step = settings["verdict"]["flip_step_relative"]
    if flips:
        no_cov = "no covered cells"
        out.append(text(f"Threshold flips: cells that change verdict, and the share kept, when each cut-off moves "
                        f"one step (±{pct(step)})."))
        out.append(table(["cut-off", "flips (up)", "flips (down)", "share kept (up)", "share kept (down)"],
                         [{"cut-off": k, "flips (up)": f.get("up"), "flips (down)": f.get("down"),
                           "share kept (up)": _cell(f.get("share_kept_up"), pct, no_cov),
                           "share kept (down)": _cell(f.get("share_kept_down"), pct, no_cov)}
                          for k, f in flips.items()]))
    else:
        out.append(missing("Threshold flips", "no cut-off was tested."))
    rank = metrics.get("rank_stability")
    sc = settings["sites"]
    name = f"Rank stability (top-{sc['top_n']} overlap when each weight moves ±{pct(sc['rank_perturbation'])})"
    if rank is None:
        out.append(missing(name, "no candidate site next to a Build or Upgrade cell was scored."))
    else:
        out.append(fact(name, pct(rank), "lowest over class and year."))
    agreement = metrics.get("normcheck_agreement")
    if agreement is None:
        out.append(missing("NormCheck audit agreement",
                           "no manual audit of sampled grid squares has been loaded and matched to the grid "
                           "(data/labels/normcheck_audit.csv)."))
    else:
        out.append(fact("NormCheck audit agreement", pct(agreement), "of audited grid squares agree with the rule check."))
    return out


def _assumptions(store: Store) -> list[dict]:
    metrics, settings = store.metrics, store.settings
    gap_cfg, tc_cfg = settings["gap"], settings["truecount"]
    raster = metrics.get("population_raster") or {}
    seg_map = ", ".join(f"{s} → {CLASS_LABELS.get(c, c)}" for s, c in settings["segment_class"].items())
    caps = ", ".join(f"{CLASS_LABELS.get(c, c)} {kw:g} kW" for c, kw in tc_cfg["default_capacity_kw"].items())
    items = [
        ("Demand per cell is allocated by population",
         "City-wide (RTO-level) demand is spread to H3 cells in proportion to each cell's population from the gridded "
         f"population raster. A cell's kWh/day is a {ESTIMATE_LABEL}, not a local measurement."),
        ("Pilot share", "RTO areas are larger than PMC + PCMC; the share of RTO demand assigned to the pilot is the "
                        "parameter shared.pilot_share (range below)."),
        ("Distance", f"Straight-line distance × a detour factor of {gap_cfg['detour_factor']:g}, not road-network "
                     "distance."),
        ("Segment to charger class", f"{seg_map}."),
        ("Capacity when power is not listed", f"The class default: {caps}. A missing port count is taken as 1. "
                                              "Either way the site's capacity is marked assumed."),
        ("Deliverable supply", f"Capacity × {gap_cfg['operating_hours']:g} operating hours × "
                               f"{gap_cfg['availability']:g} availability per day."),
        ("Gaps in a registration series", "A month without data inside a segment's series would be filled with "
                                          "0 registrations (none in this build: see WattNeed)."
         if all(int(n) == 0 for n in (store.metrics.get("imputed_months") or {}).values())
         else "Imputed as 0 inside a segment's series."),
    ]
    if raster.get("pixel_m"):
        items.append(("Population raster", f"Pixel about {raster['pixel_m']:,.0f} m; "
                      + (f"each pixel is split into {int(raster['upsample'])} × {int(raster['upsample'])} equal "
                         "sub-pixels (people spread evenly within a pixel) because the pixels are not much smaller "
                         "than a cell." if (raster.get("upsample") or 1) > 1
                         else "pixels are summed by the cell holding their centre.")))
    items += team_range_items(store.assumptions)
    return [fact(label, "", detail) for label, detail in items]


def _connectors(store: Store) -> list[dict]:
    rows = store.assumptions.get("connectors")
    if not rows:
        return [missing("Connector table", "this build's assumptions.json has no connector table; re-run the pipeline.")]
    cols = list(dict.fromkeys(k for row in rows for k in row))
    return [text('Which connector and power each vehicle type uses, from the notified Indian standards (MoP EVCI Guidelines 2024, Annexure I and Clause 5(6); PM E-DRIVE Operational Guidelines 2025, Table 1). Information only: the verdicts use two classes (low power up to 12 kW, car) and do not read this table. Buses and trucks are not in the verdicts.'),
            table([c.replace("_", " ") for c in cols],
                  [{c.replace("_", " "): _text(row.get(c)) for c in cols} for row in rows])]


def _defaults(store: Store, param_rows: list[dict]) -> list[dict]:
    metrics, assumptions, settings = store.metrics, store.assumptions, store.settings
    out = [
        text("Every default this build ran with (config/defaults.yaml)."),
        table(["setting", "value"], [{"setting": k, "value": _text(v)} for k, v in _flatten(settings)]),
        text("Model parameters (triangular low – mode – high)."),
        table(["group", "parameter", "low", "mode", "high", "source", "basis"],
              [{k: _text(v) for k, v in r.items()} for r in param_rows]),
    ]
    rules = assumptions.get("rules") or []
    if rules:
        cols = list(dict.fromkeys(k for r in rules for k in r))
        out += [text("NormCheck rules."), table(cols, [{k: _text(v) for k, v in r.items()} for r in rules])]
    out += [text("PM E-DRIVE category notes (information only)."),
            table(["category", "note"], [{"category": k, "note": _text(v)}
                                         for k, v in (assumptions.get("pm_edrive") or {}).items()])]
    files = metrics.get("input_files")
    if files:
        out += [text("Input file used for each input (newest dated folder holding it)."),
                table(["input", "file"], [{"input": k, "file": _text(v) if v is not None else "not supplied"}
                                          for k, v in files.items()])]
    return out


def evidence(store: Store) -> dict:
    flagged, param_rows = _flagged(store)
    sources = store.sources
    if len(sources):
        src = [table(list(sources.columns), records(sources))]
    elif store.assumptions.get("fixture_run"):
        src = [text("No snapshot listed. This is a fixture run, built without data/raw.")]
    else:
        src = [text("No snapshot listed in data/manifest.csv.")]
    flags = ({"type": "flags", "items": flagged} if flagged
             else text("All checks pass: no synthetic records, every NormCheck rule is verified against the "
                       "official text, and every input file is registered in the snapshot manifest."))
    return {"sections": [
        {"id": "flags", "title": "Data integrity", "blocks": [flags]},
        {"id": "truecount", "title": "TrueCount: supply register", "blocks": _truecount(store)},
        {"id": "wattneed", "title": "WattNeed: demand", "blocks": _wattneed(store)},
        {"id": "gap", "title": "Gap and expected use", "blocks": _gap(store)},
        {"id": "verdicts", "title": "Verdicts and rule check", "blocks": _verdicts(store)},
        {"id": "assumptions", "title": "Modelling assumptions", "blocks": _assumptions(store)},
        {"id": "connectors", "title": "Charging connector by vehicle type", "blocks": _connectors(store)},
        {"id": "sources", "title": "Sources", "blocks": src},
        {"id": "defaults", "title": "Defaults and parameters", "blocks": _defaults(store, param_rows)},
    ]}
