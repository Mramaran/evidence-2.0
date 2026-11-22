"""Shared dashboard helpers. Every page reads only the files in data/processed/."""
from __future__ import annotations

import json
import os
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyarrow.parquet as pq
import streamlit as st

from evidence.brief import placeholder_notice

_ROOT = Path(__file__).resolve().parent.parent

VERDICT_COLOURS: dict[str, list[int]] = {
    "build": [215, 48, 39],
    "upgrade": [244, 109, 67],
    "verify_first": [254, 224, 144],
    "relocate": [116, 173, 209],
    "dont_build": [69, 117, 180],
    "not_enough_evidence": [189, 189, 189],
}

TIER_COLOURS: dict[str, list[int]] = {"A": [0, 104, 55], "B": [102, 189, 99], "C": [253, 174, 97]}

RULE_COLOURS: dict[str, list[int]] = {
    "pass": [26, 152, 80],
    "unknown": [254, 224, 139],
    "fail_no_listed_station": [215, 48, 39],
}


def processed_root(root: str | None = None) -> Path:
    """`root`, else env EVIDENCE_PROCESSED, else data/processed (relative paths tried from the project root too)."""
    p = Path(root or os.environ.get("EVIDENCE_PROCESSED") or "data/processed")
    if not p.is_absolute() and not p.exists():
        p = _ROOT / p
    return p


@st.cache_data(show_spinner=False)
def _read(path: str, mtime: float):
    p = Path(path)
    if p.suffix == ".parquet":
        if b"geo" in (pq.read_schema(p).metadata or {}):  # GeoParquet: keep the geometry column
            return gpd.read_parquet(p)
        return pd.read_parquet(p)
    if p.suffix == ".csv":
        return pd.read_csv(p)
    if p.suffix in (".json", ".geojson"):
        return json.loads(p.read_text(encoding="utf-8"))
    raise ValueError(f"unsupported processed file: {p.name}")


def load(name: str, root: str | None = None):
    """Cached read of one processed file (parquet -> DataFrame, GeoParquet -> GeoDataFrame,
    csv -> DataFrame, json/geojson -> dict).

    The cache key includes the file's modification time, so a new pipeline run is picked up.
    """
    p = processed_root(root) / name
    if not p.exists():
        raise FileNotFoundError(f"{p} is missing: run `python -m evidence.pipeline` first")
    return _read(str(p), p.stat().st_mtime)


def synthetic_banner(metrics: dict) -> bool:
    """The shared banner on every page: warn when any record behind this build is synthetic, and
    when demand parameters are placeholders or NormCheck rules are unverified (the numbers on every
    page rest on them). Returns True when the synthetic-data warning is shown."""
    n = int(metrics.get("n_synthetic_records") or 0)
    if n > 0:
        st.warning(f"Synthetic data: {n} record(s) behind this build are synthetic. "
                   "These results are not findings about a real place.")
    note = placeholder_notice(metrics)
    if note:
        st.warning(note)
    return n > 0


def use_rank(inputs: pd.DataFrame) -> pd.Series:
    """Expected-use percentile rank (0-100) within the city, among covered cells of the same class and year.

    NaN where the cell is not covered or has no expected use.
    """
    covered = inputs["in_coverage"].astype("boolean").fillna(False).astype(bool)
    use = inputs["expected_use"].astype(float).where(covered)
    return use.groupby([inputs["charger_class"], inputs["year"]]).rank(pct=True) * 100.0
