"""Normalise raw charger listings from each source into the `records` contract."""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd
from shapely.geometry import Point

RECORD_COLUMNS = [
    "record_id", "source", "name", "operator", "lat", "lon", "power_kw",
    "connectors", "n_ports", "state", "last_updated", "snapshot_id",
    "is_synthetic", "coord_issue",
]

_LAT_RANGE = (6.0, 38.0)
_LON_RANGE = (68.0, 98.0)


def _map_connector(title: str) -> str:
    t = (title or "").strip().lower()
    if "chademo" in t:
        return "chademo"
    if "ccs" in t or "combo" in t:
        return "ccs2"
    if "bharat" in t:
        if "dc" in t:
            return "bharat_dc001"
        if "ac" in t:
            return "bharat_ac001"
        return t
    if "gb/t" in t or "gb-t" in t or "gbt" in t:
        return "gbt"
    if "15a" in t or "15 a" in t:
        return "socket_15a"
    if "type 2" in t or "type2" in t or "mennekes" in t:
        return "type2"
    return t


def _ocm_state(item: dict) -> str:
    status = item.get("StatusType")
    if not status:
        return "unknown"
    title = (status.get("Title") or "").lower()
    if "planned" in title:
        return "planned"
    if "construction" in title:
        return "under_construction"
    flag = status.get("IsOperational")
    if flag is True:
        return "reported_operational"
    if flag is False:
        return "not_operational"
    return "unknown"


def _first_timestamp(item: dict):
    for key in ("DateLastStatusUpdate", "DateLastVerified", "DateLastConfirmed", "DateCreated"):
        val = item.get(key)
        if val:
            ts = pd.to_datetime(val, errors="coerce", utc=True)
            if not pd.isna(ts):
                return ts.tz_localize(None)
    return pd.NaT


def _finish(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=RECORD_COLUMNS)
    df["last_updated"] = pd.to_datetime(df["last_updated"])
    df["is_synthetic"] = df["is_synthetic"].astype(bool)
    return df


def normalise_ocm(raw: list[dict], snapshot_id: str) -> pd.DataFrame:
    rows = []
    for item in raw:
        addr = item.get("AddressInfo") or {}
        conns = item.get("Connections") or []
        powers = [c["PowerKW"] for c in conns if c.get("PowerKW") is not None]
        mapped = {
            _map_connector(((c.get("ConnectionType") or {}).get("Title")) or "")
            for c in conns
        }
        mapped.discard("")
        quantities = [c.get("Quantity") if c.get("Quantity") is not None else 1 for c in conns]
        op = item.get("OperatorInfo") or {}
        rows.append({
            "record_id": f"ocm:{item.get('ID')}",
            "source": "ocm",
            "name": addr.get("Title") or "",
            "operator": op.get("Title") or "",
            "lat": addr.get("Latitude", np.nan),
            "lon": addr.get("Longitude", np.nan),
            "power_kw": float(max(powers)) if powers else np.nan,
            "connectors": "|".join(sorted(mapped)),
            "n_ports": float(sum(quantities)) if conns else np.nan,
            "state": _ocm_state(item),
            "last_updated": _first_timestamp(item),
            "snapshot_id": snapshot_id,
            "is_synthetic": False,
            "coord_issue": None,
        })
    return _finish(rows)


_KW = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*(kw|w|mw)?", re.I)


def _parse_kw(value) -> float:
    """Parse an OSM output tag such as '22 kW'; unparsable or missing is NaN."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return np.nan
    m = _KW.search(str(value))
    if not m:
        return np.nan
    num = float(m.group(1))
    unit = (m.group(2) or "kw").lower()
    return num / 1000 if unit == "w" else num * 1000 if unit == "mw" else num


def _num(value) -> float:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return np.nan


def _present(value) -> bool:
    return value is not None and not (isinstance(value, float) and math.isnan(value)) and str(value) != ""


_OSM_STATE_PREFIXES = {
    "planned:": "planned",
    "proposed:": "planned",
    "construction:": "under_construction",
    "disused:": "not_operational",
    "abandoned:": "not_operational",
}


def normalise_osm(gdf, snapshot_id: str) -> pd.DataFrame:
    cols = list(gdf.columns)
    rows = []
    for _, r in gdf.iterrows():
        geom = r.geometry
        pt = geom if isinstance(geom, Point) else geom.centroid
        sockets = {}
        outputs = []
        for c in cols:
            if c.startswith("socket:") and c.count(":") == 1:
                if _present(r[c]):
                    n = _num(r[c])
                    if not (n == 0):  # "yes" or a count > 0
                        sockets[c.split(":")[1]] = n
            elif c.startswith("socket:") and c.endswith(":output") and _present(r[c]):
                outputs.append(_parse_kw(r[c]))
        if "charging_station:output" in cols and _present(r["charging_station:output"]):
            outputs.append(_parse_kw(r["charging_station:output"]))
        outputs = [o for o in outputs if not math.isnan(o)]
        state = "unknown"
        for c in cols:
            for prefix, st in _OSM_STATE_PREFIXES.items():
                if c.startswith(prefix) and _present(r[c]):
                    state = st
        ts = pd.NaT
        if "timestamp" in cols and _present(r["timestamp"]):
            ts = pd.to_datetime(r["timestamp"], errors="coerce", utc=True)
            ts = ts.tz_localize(None) if not pd.isna(ts) else pd.NaT
        cap = _num(r["capacity"]) if "capacity" in cols else np.nan
        rows.append({
            "record_id": f"osm:{r['id']}",
            "source": "osm",
            "name": (r["name"] if "name" in cols and _present(r["name"]) else ""),
            "operator": (r["operator"] if "operator" in cols and _present(r["operator"]) else ""),
            "lat": pt.y,
            "lon": pt.x,
            "power_kw": max(outputs) if outputs else np.nan,
            "connectors": "|".join(sorted(_map_connector(k) for k in sockets)),
            "n_ports": cap,
            "state": state,
            "last_updated": ts,
            "snapshot_id": snapshot_id,
            "is_synthetic": False,
            "coord_issue": None,
        })
    return _finish(rows)


def normalise_bee(df: pd.DataFrame, snapshot_id: str) -> pd.DataFrame:
    raise NotImplementedError("BEE list not obtained")


def validate_coords(records: pd.DataFrame, area=None) -> pd.DataFrame:
    """Fill `coord_issue`. A NaN lat or lon cannot be located in India, so it is
    `out_of_india` (ruling R16). Returns a copy."""
    out = records.copy()
    issues = []
    for lat, lon in zip(out["lat"], out["lon"]):
        if pd.isna(lat) or pd.isna(lon):
            issues.append("out_of_india")
        elif lat == 0 and lon == 0:
            issues.append("zero")
        elif not (_LAT_RANGE[0] <= lat <= _LAT_RANGE[1] and _LON_RANGE[0] <= lon <= _LON_RANGE[1]):
            issues.append("out_of_india")
        elif area is not None and not area.covers(Point(lon, lat)):
            issues.append("outside_area")
        else:
            issues.append("none")
    out["coord_issue"] = issues
    return out


def combine(*frames: pd.DataFrame) -> pd.DataFrame:
    df = pd.concat(frames, ignore_index=True)
    dup = df["record_id"][df["record_id"].duplicated()]
    if len(dup):
        raise ValueError(f"duplicate record_id: {sorted(set(dup))}")
    return df
