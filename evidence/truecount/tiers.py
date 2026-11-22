"""Evidence tiers, charger class and qualified supply (spec 7.3)."""
from __future__ import annotations

from collections import Counter
from datetime import date

import numpy as np
import pandas as pd

from evidence.geo import cell_of

SITE_COLUMNS = [
    "site_id", "lat", "lon", "name", "operator", "sources", "n_sources", "tier",
    "state", "charger_class", "capacity_kw", "capacity_assumed", "qualified",
    "cell", "is_synthetic", "record_ids",
]
_NOT_QUALIFIED_STATES = {"planned", "under_construction", "not_operational"}


def classify_charger(power_kw, connectors: str, settings: dict) -> str:
    """car / low_power / unknown. Unknown power is never treated as zero."""
    cfg = settings["truecount"]
    power = np.nan if power_kw is None else float(power_kw)
    conns = {c for c in str(connectors if isinstance(connectors, str) else "").split("|") if c}
    if conns & set(cfg["car_connectors"]) or (not np.isnan(power) and power > cfg["low_power_max_kw"]):
        return "car"
    if not np.isnan(power) and power <= cfg["low_power_max_kw"]:
        return "low_power"
    return "unknown"


def _clean(value) -> str:
    return "" if pd.isna(value) else str(value).strip()


def _most_common(group: pd.DataFrame, column: str) -> str:
    if column not in group:
        return ""
    vals = [(rid, _clean(v)) for rid, v in zip(group["record_id"], group[column])]
    vals = [(rid, v) for rid, v in vals if v]
    if not vals:
        return ""
    counts = Counter(v for _, v in vals)
    top = max(counts.values())
    # tie -> value from the record with the smallest record_id
    return min((rid, v) for rid, v in vals if counts[v] == top)[1]


def _site_state(states: list[str]) -> str:
    if "reported_operational" in states:
        return "reported_operational"
    known = {s for s in states if s != "unknown" and not pd.isna(s)}
    return known.pop() if len(known) == 1 else "unknown"


def _capacity(group: pd.DataFrame) -> tuple[float, bool]:
    """(capacity kW, assumed): the largest capacity reported by any one record, never a sum across sources.

    A record's capacity is its own `record_capacity_kw` when the source lists power per connector
    (Open Charge Map: sum of PowerKW x Quantity), else `power_kw x n_ports`. A missing port count is
    taken as 1 (a record that lists power has at least one port), and the result is then assumed.
    """
    power = group["power_kw"].to_numpy(float)
    raw_ports = group["n_ports"].to_numpy(float)
    ports = np.where(np.isnan(raw_ports), 1.0, raw_ports)
    cap = power * ports
    assumed = np.isnan(raw_ports) & ~np.isnan(power)
    if "record_capacity_kw" in group.columns:
        own = group["record_capacity_kw"].to_numpy(float)
        has_own = ~np.isnan(own)
        cap = np.where(has_own, own, cap)
        assumed = np.where(has_own, False, assumed)
    if np.all(np.isnan(cap)):
        return float("nan"), False
    i = int(np.nanargmax(cap))
    return float(cap[i]), bool(assumed[i])


def build_sites(records: pd.DataFrame, site_ids: pd.Series, settings: dict, today: date) -> pd.DataFrame:
    """One row per site (the `sites` contract plus `record_ids`)."""
    cfg = settings["truecount"]
    res = settings["pilot"]["h3_resolution"]
    cutoff = pd.Timestamp(today) - pd.Timedelta(days=cfg["stale_after_days"])
    r = records.copy()
    r["site_id"] = r["record_id"].astype(str).map(lambda x: site_ids[x])
    rows = []
    for sid, g in r.groupby("site_id", sort=True):
        g = g.sort_values("record_id")
        valid = g[g["coord_issue"] == "none"]
        sources = sorted(set(g["source"].astype(str)))
        name, operator = _most_common(g, "name"), _most_common(g, "operator")
        newest = pd.to_datetime(g["last_updated"]).max()
        stale = pd.notna(newest) and newest < cutoff
        if valid.empty:
            tier = "D"
        elif len(sources) >= 2:
            tier = "A"
        elif stale or (not name and not operator):
            tier = "C"
        else:
            tier = "B"
        state = _site_state(list(g["state"]))
        power = g["power_kw"].to_numpy(float)
        max_power = float(np.nanmax(power)) if not np.all(np.isnan(power)) else float("nan")
        conns = "|".join(sorted({c for v in g["connectors"] for c in _clean(v).split("|") if c}))
        cls = classify_charger(max_power, conns, settings)
        cap, assumed = _capacity(g)
        if np.isnan(cap) and cls != "unknown":
            cap, assumed = float(cfg["default_capacity_kw"][cls]), True
        if tier == "D":
            lat = lon = float("nan")
            cell = float("nan")
        else:
            lat, lon = float(valid["lat"].mean()), float(valid["lon"].mean())
            cell = cell_of(lat, lon, res)
        rows.append({
            "site_id": sid, "lat": lat, "lon": lon, "name": name, "operator": operator,
            "sources": "|".join(sources), "n_sources": len(sources), "tier": tier,
            "state": state, "charger_class": cls, "capacity_kw": cap,
            "capacity_assumed": assumed,
            "qualified": tier in ("A", "B") and state not in _NOT_QUALIFIED_STATES,
            "cell": cell, "is_synthetic": bool(g["is_synthetic"].astype(bool).any()),
            "record_ids": "|".join(g["record_id"].astype(str)),
        })
    return pd.DataFrame(rows, columns=SITE_COLUMNS)
