"""Loads the processed files once and keeps them in memory. No Streamlit import."""
from __future__ import annotations

import json
import math
import os
from functools import cached_property
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

_ROOT = Path(__file__).resolve().parent.parent


def processed_root(root: str | os.PathLike | None = None) -> Path:
    """`root`, else env EVIDENCE_PROCESSED, else data/processed (relative paths tried from the project root too)."""
    p = Path(root or os.environ.get("EVIDENCE_PROCESSED") or "data/processed")
    if not p.is_absolute() and not p.exists():
        p = _ROOT / p
    return p


def read(path: Path):
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: run `python -m evidence.pipeline` first")
    if path.suffix == ".parquet":
        if b"geo" in (pq.read_schema(path).metadata or {}):
            return gpd.read_parquet(path)
        return pd.read_parquet(path)
    if path.suffix == ".csv":
        return pd.read_csv(path)
    if path.suffix in (".json", ".geojson"):
        return json.loads(path.read_text(encoding="utf-8"))
    raise ValueError(f"unsupported processed file: {path.name}")


def clean(obj):
    """JSON-safe copy: numpy scalars to Python, NaN/inf and pandas NA to None."""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [clean(v) for v in obj.tolist()]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        f = float(obj)
        return f if math.isfinite(f) else None
    if obj is pd.NA or obj is pd.NaT:
        return None
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    return obj


def records(df: pd.DataFrame, columns: list[str] | None = None) -> list[dict]:
    frame = df if columns is None else df[[c for c in columns if c in df.columns]]
    frame = pd.DataFrame(frame).drop(columns=["geometry"], errors="ignore")
    return json.loads(frame.to_json(orient="records"))


class Store:
    """Every processed file the dashboard reads, loaded lazily and kept for the server's lifetime."""

    def __init__(self, root: str | os.PathLike | None = None):
        self.root = processed_root(root)

    def load(self, name: str):
        return read(self.root / name)

    @cached_property
    def metrics(self) -> dict:
        return self.load("metrics.json")

    @cached_property
    def assumptions(self) -> dict:
        return self.load("assumptions.json")

    @property
    def settings(self) -> dict:
        return self.assumptions["settings"]

    @cached_property
    def inputs(self) -> pd.DataFrame:
        return self.load("verdict_inputs.parquet")

    @cached_property
    def verdicts(self) -> pd.DataFrame:
        return self.load("verdicts.parquet")

    @cached_property
    def candidates(self) -> pd.DataFrame:
        return self.load("candidates.parquet")

    @cached_property
    def sites(self) -> pd.DataFrame:
        return self.load("sites.parquet")

    @cached_property
    def sources(self) -> pd.DataFrame:
        return self.load("sources.csv")

    @cached_property
    def states(self):
        return self.load("national_states.parquet")

    @cached_property
    def points(self) -> pd.DataFrame:
        return self.load("national_points.parquet")

    @cached_property
    def districts(self):
        return self.load("mh_districts.parquet")

    @cached_property
    def cells_geo(self) -> dict:
        return self.load("cells.geojson")

    def geojson(self, name: str) -> dict:
        p = self.root / name
        return read(p) if p.exists() else {"type": "FeatureCollection", "features": []}
