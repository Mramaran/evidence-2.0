"""Rule-based duplicate detection and site clustering."""
from __future__ import annotations

import hashlib
import math

import h3
import numpy as np
import pandas as pd
from rapidfuzz import fuzz

from evidence.geo import haversine_km

_PAIR_COLUMNS = ["record_id_a", "record_id_b", "distance_m", "name_score", "same_operator", "bare"]
# Operator values that say "not known" (Open Charge Map writes this literally).
_NO_OPERATOR = {"", "(unknown operator)"}
_MAX_RING = 5
_START_RES = 9


def _blocking_resolution(max_distance_m: float) -> tuple[int, int]:
    """Finest resolution (<= 9) whose required grid_disk ring is <= 5, else res 0.

    A point lies within one circumradius (edge length) of its cell centre, so
    two points max_distance_m apart have cell centres within max_distance_m + 2
    edges. Ring k cells have centres at least 1.5 * k edges away; k is sized
    with that lower bound so no in-range pair can fall outside the disk.
    """
    k = _MAX_RING + 1
    for res in range(_START_RES, -1, -1):
        edge = h3.average_hexagon_edge_length(res, unit="m")
        k = math.ceil((max_distance_m + 2 * edge) / (1.5 * edge)) + 1
        if k <= _MAX_RING:
            return res, k
    return 0, k


def _clean(value) -> str:
    return "" if pd.isna(value) else str(value).strip().casefold()


def candidate_pairs(records: pd.DataFrame, max_distance_m: float) -> pd.DataFrame:
    """Unordered record pairs (a < b) within max_distance_m, valid coordinates only."""
    r = records[records["coord_issue"] == "none"].reset_index(drop=True)
    if len(r) < 2:
        return pd.DataFrame(columns=_PAIR_COLUMNS)
    res, k = _blocking_resolution(max_distance_m)
    lat = r["lat"].to_numpy(float)
    lon = r["lon"].to_numpy(float)
    ids = r["record_id"].astype(str).to_numpy()
    names = [_clean(v) for v in r["name"]] if "name" in r else [""] * len(r)
    ops = [_clean(v) for v in r["operator"]] if "operator" in r else [""] * len(r)
    bare = [not n and o in _NO_OPERATOR for n, o in zip(names, ops)]

    blocks: dict[str, list[int]] = {}
    for i in range(len(r)):
        blocks.setdefault(h3.latlng_to_cell(lat[i], lon[i], res), []).append(i)

    rows = []
    for cell, members in blocks.items():
        for nb in h3.grid_disk(cell, k):
            if nb < cell or nb not in blocks:
                continue
            others = blocks[nb]
            idx_a = np.array(members)
            idx_b = np.array(others)
            if nb == cell:
                ia, ib = np.triu_indices(len(idx_a), 1)
                pa, pb = idx_a[ia], idx_a[ib]
            else:
                pa = np.repeat(idx_a, len(idx_b))
                pb = np.tile(idx_b, len(idx_a))
            if len(pa) == 0:
                continue
            d = haversine_km(lat[pa], lon[pa], lat[pb], lon[pb]) * 1000.0
            for a, b, dist in zip(pa, pb, d):
                if dist > max_distance_m:
                    continue
                lo, hi = (a, b) if ids[a] < ids[b] else (b, a)
                score = (
                    fuzz.token_set_ratio(names[lo], names[hi])
                    if names[lo] and names[hi] else 0
                )
                rows.append((ids[lo], ids[hi], float(dist), float(score),
                             bool(ops[lo] not in _NO_OPERATOR and ops[lo] == ops[hi]),
                             bare[lo] or bare[hi]))
    out = pd.DataFrame(rows, columns=_PAIR_COLUMNS)
    return out.sort_values(["record_id_a", "record_id_b"]).reset_index(drop=True)


def match_pairs(pairs: pd.DataFrame, settings: dict) -> pd.DataFrame:
    """Add is_match: close enough AND (similar name OR same operator OR sure-match distance
    OR, when truecount.match_bare_records is on, one record has neither a name nor a known operator)."""
    cfg = settings["truecount"]
    out = pairs.copy()
    close = out["distance_m"] <= cfg["dedup_distance_m"]
    evidence = (
        (out["name_score"] >= cfg["name_similarity_min"])
        | out["same_operator"].astype(bool)
        | (out["distance_m"] <= cfg["sure_match_distance_m"])
    )
    if cfg.get("match_bare_records", False):
        evidence |= out["bare"].astype(bool)
    out["is_match"] = (close & evidence).astype(bool)
    return out


def cluster_sites(records: pd.DataFrame, matched_pairs: pd.DataFrame) -> pd.Series:
    """record_id -> site_id by transitive closure (union-find); every record gets one."""
    rec_ids = [str(x) for x in records["record_id"]]
    parent = {rid: rid for rid in rec_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in zip(matched_pairs["record_id_a"], matched_pairs["record_id_b"]):
        ra, rb = find(str(a)), find(str(b))
        if ra != rb:
            parent[ra] = rb

    groups: dict[str, list[str]] = {}
    for rid in rec_ids:
        groups.setdefault(find(rid), []).append(rid)
    site_of = {}
    for members in groups.values():
        digest = hashlib.sha1("|".join(sorted(members)).encode()).hexdigest()[:10]
        for rid in members:
            site_of[rid] = f"S{digest}"
    return pd.Series([site_of[r] for r in rec_ids], index=rec_ids, name="site_id")
