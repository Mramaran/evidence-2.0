"""Evidence and quality: sources, measured numbers, defaults and data-integrity flags. Reads only data/processed/."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from app.lib import load, synthetic_banner
from evidence.brief import CLASS_LABELS, ESTIMATE_LABEL, parameter_rows, team_range_items
from evidence.verdict.engine import VERDICT_LABELS

st.set_page_config(page_title="Evidence and quality", layout="wide")
st.title("Evidence and quality")

metrics = load("metrics.json")
assumptions = load("assumptions.json")
settings = assumptions["settings"]
synthetic_banner(metrics)


def pct(x) -> str:
    x = float(x) * 100.0
    return f"{x:,.0f}%" if abs(x) >= 100 else f"{x:.3g}%"


def num(x, digits: int = 3) -> str:
    return f"{float(x):.{digits}g}"


def unmeasured(name: str, reason: str) -> None:
    st.markdown(f"**{name}:** not measured. Reason: {reason}")


def cell(value, fmt, reason: str) -> str:
    """A table cell: the formatted value, or "not measured" with the reason."""
    return f"not measured: {reason}" if value is None else fmt(value)


def flatten(obj, prefix: str = "") -> list[tuple[str, object]]:
    if isinstance(obj, dict):
        return [row for k, v in obj.items() for row in flatten(v, f"{prefix}.{k}" if prefix else str(k))]
    return [(prefix, obj)]


def text(value) -> str:
    if value is None:
        return ""
    return json.dumps(value) if isinstance(value, (list, dict, bool)) else str(value)


def is_placeholder(value) -> bool:
    return isinstance(value, str) and "PLACEHOLDER" in value


# --- data integrity -----------------------------------------------------------------------
st.header("Data integrity")
flagged = []
if assumptions.get("fixture_run"):
    flagged.append("Build: fixture run on the synthetic fixture city, not a real place")
if int(metrics.get("n_synthetic_records") or 0) > 0:
    flagged.append(f"Records: {int(metrics['n_synthetic_records'])} synthetic record(s) behind this build")
param_rows = [{**{k: v for k, v in r.items() if k != "team_range"},
               "basis": "team-set range" if r["team_range"] else "cited"}
              for r in parameter_rows(assumptions)]
for rule in assumptions.get("rules") or []:
    marks = [f"{k}: {v}" for k, v in rule.items() if is_placeholder(v)]
    if not rule.get("verified") or marks:
        state = "unverified" if not rule.get("verified") else "verified"
        flagged.append(f"Rule {rule.get('id')} ({state}, placeholder wording): " + "; ".join(marks)
                       if marks else f"Rule {rule.get('id')} ({state})")
for category, note in (assumptions.get("pm_edrive") or {}).items():
    if is_placeholder(note):
        flagged.append(f"PM E-DRIVE note for {category} (placeholder): {note}")
for key, value in flatten(settings):
    if is_placeholder(value):
        flagged.append(f"Setting {key} (placeholder): {value}")
if flagged:
    safe = [f.replace("[", "(").replace("]", ")") for f in flagged]
    st.markdown("\n".join(f"- :orange-background[{f}]" for f in safe))
else:
    st.markdown("All checks pass: no synthetic records, every NormCheck rule is verified against the official "
                "text, and every input file is registered in the snapshot manifest.")

# --- sources ------------------------------------------------------------------------------
st.header("Sources")
sources = load("sources.csv")
if len(sources):
    st.dataframe(sources, hide_index=True)
elif assumptions.get("fixture_run"):
    st.markdown("**Source table:** no snapshot listed. This is a fixture run, built without data/raw.")
else:
    st.markdown("**Source table:** no snapshot listed in data/manifest.csv.")

# --- TrueCount ----------------------------------------------------------------------------
st.header("TrueCount: supply register")
shares = metrics.get("tier_shares")
if shares is None:
    unmeasured("Tier shares", "no site is in the pilot register.")
else:
    st.markdown("**Share of sites by evidence tier**")
    st.dataframe(pd.DataFrame({"tier": list(shares), "share": [pct(v) for v in shares.values()]}), hide_index=True)
rate = metrics.get("coord_valid_rate")
if rate is None:
    unmeasured("Coordinate validity rate", "no record is in the pilot area.")
else:
    st.markdown(f"**Coordinate validity rate:** {pct(rate)} of pilot records have valid coordinates. Pilot "
                "records are those with valid coordinates inside the buffered pilot area, plus records with "
                "unusable coordinates attributed to the pilot (swapped coordinates fall inside it, or the "
                "source names Pune or Pimpri-Chinchwad).")
bad_national = metrics.get("n_invalid_unattributed")
if bad_national is not None:
    st.markdown(f"**Records with unusable coordinates not attributable to the pilot:** {int(bad_national)} "
                "(from the all-India inputs; left out of the Pune register and its numbers).")
age = metrics.get("record_age_days_median")
undated = metrics.get("n_records_undated")
if age is None:
    unmeasured("Median record age", "no record carries a last-updated date.")
else:
    st.markdown(f"**Median record age:** {age:,.0f} days since last update, over pilot records with a date.")
if undated:
    st.markdown(f"**Records with no last-updated date:** {int(undated)}. Their age is unknown; they are not "
                "treated as stale, so a named single-source record without a date can still be Tier B.")
n_assumed = metrics.get("n_capacity_assumed")
if n_assumed is not None:
    st.markdown(f"**Qualified sites in the pilot with an assumed capacity:** {int(n_assumed)} (power not listed, "
                "so the class default is used, or the port count is not listed and taken as 1).")

comp = metrics.get("completeness") or {}
src_a, src_b = comp.get("source_a", "source A"), comp.get("source_b", "source B")
if comp.get("completeness_upper") is None:
    unmeasured("Register completeness (upper bound)",
               f"no located site is listed by both {src_a} and {src_b}, so the two-source overlap "
               "estimate cannot be made.")
else:
    st.markdown(f"**Register completeness (upper bound):** {pct(comp['completeness_upper'])}. Two-source overlap "
                f"estimate between {src_a} and {src_b}: {comp.get('register_size')} located sites listed, "
                f"{num(comp.get('n_est'))} estimated. The sources are not independent, so this is an upper bound.")

matching = metrics.get("matching")
if matching is None:
    unmeasured("Duplicate-matching precision and recall",
               "no hand-labelled candidate pairs have been loaded (two annotators label pairs in "
               "data/labels/pairs.csv).")
else:
    p = cell(matching.get("precision"), pct, "no agreed pair is predicted a match")
    r = cell(matching.get("recall"), pct, "no agreed pair is a true match")
    st.markdown(f"**Duplicate-matching precision and recall:** precision {p}; recall {r}. "
                f"Scored on {matching.get('n_scored')} pairs across India the two annotators agree on "
                f"({matching.get('n_scored_pilot', 0)} of them in Pune); "
                f"{matching.get('n_disagreed')} pairs where they disagree are left out. The matching rules are "
                f"the same everywhere; the Pune pilot alone holds too few candidate pairs to measure them. "
                f"Recall counts pairs within {settings['truecount']['sample_distance_m']} m.")
    mp = metrics.get("matching_pilot")
    if mp:
        pp = cell(mp.get("precision"), pct, "no agreed pair is predicted a match")
        pr = cell(mp.get("recall"), pct, "no agreed pair is a true match")
        st.markdown(f"Pune pairs alone: precision {pp}; recall {pr}, on {mp.get('n_scored')} agreed pairs.")

# --- WattNeed -----------------------------------------------------------------------------
st.header("WattNeed: demand")
backtests = metrics.get("backtest") or {}
if not backtests:
    unmeasured("Forecast backtest", "no registration history for a must-have segment.")
else:
    st.markdown(f"**Forecast backtest per segment** (last {settings['wattneed']['holdout_months']} months held "
                "out; error as WAPE, lower is better; naive baseline repeats the last training month)")
    zero = "the holdout months total zero registrations"
    short = "the history is no longer than the holdout"
    rows = []
    for seg, b in backtests.items():
        m, n = b.get("wape_model"), b.get("wape_naive")
        reason = short if b.get("method") == "insufficient_history" else zero
        rows.append({"segment": seg, "method": b.get("method"), "training months": b.get("n_train"),
                     "model WAPE": cell(m, pct, reason), "naive WAPE": cell(n, pct, reason),
                     "model beats naive": "not measured" if m is None or n is None else ("yes" if m < n else "no")})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
imputed = metrics.get("imputed_months") or {}
if imputed and all(int(n) == 0 for n in imputed.values()):
    st.markdown(f"**Registration series:** complete. Every month from the first registration to the latest is "
                f"present for {', '.join(imputed)}; no value was filled in.")
elif imputed:
    st.markdown("**Registration months imputed as 0** (a month missing inside a segment's series is filled "
                "with 0 registrations; this lowers demand, most of all when it falls near the end of the "
                "series and pulls the forecast down): "
                + ", ".join(f"{seg} {int(n)}" for seg, n in imputed.items()))
no_reg = metrics.get("classes_without_registrations") or []
if no_reg:
    st.markdown(":orange-background[**Charger classes with no registrations:** "
                + ", ".join(CLASS_LABELS.get(c, c) for c in no_reg)
                + ". Every cell of these classes is Not enough evidence; demand is missing, not zero.]")
top = metrics.get("sensitivity_top3") or []
if not top:
    unmeasured("Top sensitivity drivers", "no parameter varies across the Monte Carlo draws.")
else:
    st.markdown("**Top sensitivity drivers** (absolute Spearman correlation with daily kWh, Monte Carlo draws)")
    st.dataframe(pd.DataFrame([{"segment": t["segment"], "parameter": t["parameter"],
                                "abs. Spearman": num(t["abs_spearman"])} for t in top]), hide_index=True)

# --- Gap and expected use -----------------------------------------------------------------
st.header("Gap and expected use")
gini_rows = []
for cls, by_year in (metrics.get("gini") or {}).items():
    for year, g in by_year.items():
        gini_rows.append({"class": CLASS_LABELS.get(cls, cls), "year": year,
                          "Gini": cell(g, num, "no covered cell has both accessibility and demand weight")})
if gini_rows:
    st.markdown("**Gini coefficient of accessibility** (demand-weighted; 0 is equal access)")
    st.dataframe(pd.DataFrame(gini_rows), hide_index=True)
else:
    unmeasured("Gini coefficient of accessibility", "no covered cell was scored.")

lo, hi = settings["expected_use"]["published_range"]
reported = f"{pct(lo)} – {pct(hi)}"
year0 = settings["pilot"]["years"][0]
st.markdown(f"**City-wide expected use, {year0}** ({ESTIMATE_LABEL}): total public-charging demand divided by "
            f"total deliverable capacity, against the reported range (industry estimates, 2026) of {reported}. "
            "Parameters are not tuned to reach this range.")
implied = metrics.get("implied_public_share") or {}
for cls, use in (metrics.get("citywide_use_2026") or {}).items():
    label = CLASS_LABELS.get(cls, cls)
    if use is None:
        unmeasured(f"{label}, city-wide expected use",
                   "no registrations are mapped to this class, so its demand is missing."
                   if cls in no_reg else
                   "no qualified supply of this class is located in the pilot area, so demand cannot be "
                   "divided by capacity.")
        continue
    where = "inside" if lo <= use <= hi else ("below" if use < lo else "above")
    line = f"**{label}:** {pct(use)} ({ESTIMATE_LABEL}), {where} the reported range of {reported}."
    if where != "inside":
        line += (" Reported as it is. Likely causes: an incomplete register inflates it; the public-charging "
                 "share is the least certain input.")
    share = implied.get(cls)
    if share is None:
        line += (" Implied public-charging share: not measured. Reason: the modelled public-charging share for "
                 "this class is not available.")
    else:
        line += (f" The public-charging share that {reported} utilisation would imply: "
                 f"{pct(share[0])} – {pct(share[1])}.")
    st.markdown(line)

# --- Verdicts and NormCheck ---------------------------------------------------------------
st.header("Verdicts and rule check")
counts = metrics.get("verdict_counts") or {}
st.markdown("**Verdict counts (cell × class × year):** "
            + ", ".join(f"{VERDICT_LABELS.get(v, v)} {n}" for v, n in counts.items()))
mean = metrics.get("stability_mean")
if mean is None:
    unmeasured("Verdict stability", "no verdict was computed.")
else:
    st.markdown(f"**Verdict stability:** on average a cell keeps its verdict in {pct(mean)} of "
                f"{settings['verdict']['stability_draws']} demand draws.")
flips = metrics.get("flips") or {}
step = settings["verdict"]["flip_step_relative"]
if flips:
    st.markdown(f"**Threshold flips:** cells that change verdict, and the share kept, when each cut-off "
                f"moves one step (±{pct(step)})")
    no_cov = "no covered cells"
    st.dataframe(pd.DataFrame([{
        "cut-off": param, "flips (up)": f.get("up"), "flips (down)": f.get("down"),
        "share kept (up)": cell(f.get("share_kept_up"), pct, no_cov),
        "share kept (down)": cell(f.get("share_kept_down"), pct, no_cov)} for param, f in flips.items()]),
        hide_index=True)
else:
    unmeasured("Threshold flips", "no cut-off was tested.")
rank = metrics.get("rank_stability")
sites_cfg = settings["sites"]
rank_name = (f"Rank stability (top-{sites_cfg['top_n']} overlap when each weight moves "
             f"±{pct(sites_cfg['rank_perturbation'])})")
if rank is None:
    unmeasured(rank_name, "no candidate site next to a Build or Upgrade cell was scored.")
else:
    st.markdown(f"**{rank_name}:** {pct(rank)} (lowest over class and year).")
agreement = metrics.get("normcheck_agreement")
if agreement is None:
    unmeasured("NormCheck audit agreement",
               "no manual audit of sampled grid squares has been loaded and matched to the grid "
               "(data/labels/normcheck_audit.csv).")
else:
    st.markdown(f"**NormCheck audit agreement:** {pct(agreement)} of audited grid squares agree with the rule check.")

# --- modelling assumptions ----------------------------------------------------------------
st.header("Modelling assumptions")
gap_cfg, tc_cfg = settings["gap"], settings["truecount"]
raster = metrics.get("population_raster") or {}
seg_map = ", ".join(f"{s} → {CLASS_LABELS.get(c, c)}" for s, c in settings["segment_class"].items())
caps = ", ".join(f"{CLASS_LABELS.get(c, c)} {kw:g} kW" for c, kw in tc_cfg["default_capacity_kw"].items())
assumption_list = [
    "**Demand per cell is allocated by population.** City-wide (RTO-level) demand is spread to H3 cells in "
    "proportion to each cell's population from the gridded population raster. A cell's kWh/day is a "
    f"{ESTIMATE_LABEL}, not a local measurement.",
    "**Pilot share.** RTO areas are larger than PMC + PCMC; the share of RTO demand assigned to the pilot is the "
    "parameter shared.pilot_share (range below).",
    f"**Distance.** Straight-line distance × a detour factor of {gap_cfg['detour_factor']:g}, not road-network "
    "distance.",
    f"**Segment to charger class.** {seg_map}.",
    f"**Capacity when power is not listed.** The class default: {caps}. A missing port count is taken as 1. "
    "Either way the site's capacity is marked assumed.",
    f"**Deliverable supply.** Capacity × {gap_cfg['operating_hours']:g} operating hours × "
    f"{gap_cfg['availability']:g} availability per day.",
    ("**Gaps in a registration series** would be filled with 0 registrations (none in this build)."
     if imputed and all(int(n) == 0 for n in imputed.values())
     else "**Missing registration months** inside a segment's series are imputed as 0."),
]
if raster.get("pixel_m"):
    assumption_list.append(
        f"**Population raster.** Pixel about {raster['pixel_m']:,.0f} m; "
        + ("each pixel is split into "
           f"{int(raster['upsample'])} × {int(raster['upsample'])} equal sub-pixels (people spread evenly within "
           "a pixel) because the pixels are not much smaller than a cell." if (raster.get("upsample") or 1) > 1
           else "pixels are summed by the cell holding their centre."))
assumption_list += [f"**{label}.** {detail}" for label, detail in team_range_items(assumptions)]
st.markdown("\n".join(f"- {a}" for a in assumption_list))

# --- connectors ---------------------------------------------------------------------------
st.header("Charging connector by vehicle type")
connectors = assumptions.get("connectors")
if connectors:
    st.markdown('Which connector and power each vehicle type uses, from the notified Indian standards (MoP EVCI Guidelines 2024, Annexure I and Clause 5(6); PM E-DRIVE Operational Guidelines 2025, Table 1). Information only: the verdicts use two classes (low power up to 12 kW, car) and do not read this table. Buses and trucks are not in the verdicts.')
    st.dataframe(pd.DataFrame(connectors).rename(columns=lambda c: c.replace("_", " ")), hide_index=True)
else:
    unmeasured("Connector table", "this build's assumptions.json has no connector table; re-run the pipeline.")

# --- defaults -----------------------------------------------------------------------------
st.header("Defaults and assumptions")
st.markdown("**Every default this build ran with** (config/defaults.yaml)")
st.dataframe(pd.DataFrame([{"setting": k, "value": text(v)} for k, v in flatten(settings)]), hide_index=True)
st.markdown("**Model parameters** (triangular low – mode – high)")
st.dataframe(pd.DataFrame([{k: text(v) for k, v in row.items()} for row in param_rows]), hide_index=True)
st.markdown("**NormCheck rules**")
st.dataframe(pd.DataFrame([{k: text(v) for k, v in rule.items()} for rule in assumptions.get("rules") or []]),
             hide_index=True)
st.markdown("**PM E-DRIVE category notes** (information only)")
st.dataframe(pd.DataFrame([{"category": k, "note": text(v)}
                           for k, v in (assumptions.get("pm_edrive") or {}).items()]), hide_index=True)
files = metrics.get("input_files")
if files:
    st.markdown("**Input file used for each input** (newest dated folder holding it)")
    st.dataframe(pd.DataFrame([{"input": k, "file": text(v) if v is not None else "not supplied"}
                               for k, v in files.items()]), hide_index=True)
