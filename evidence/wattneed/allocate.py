"""Spread citywide demand to analysis cells by population weight."""
import warnings

import geopandas as gpd
import pandas as pd
import rasterio
from rasterstats import zonal_stats

_KWH = ["kwh_p10", "kwh_p50", "kwh_p90"]


def population_per_cell(raster_path, cells: gpd.GeoDataFrame) -> pd.Series:
    """People per cell (zonal sum). NaN where the raster has no valid pixel."""
    with rasterio.open(raster_path) as src:
        raster_crs = src.crs
    zones = cells.to_crs(raster_crs) if cells.crs is not None else cells
    with warnings.catch_warnings():
        # rasterstats 0.20 uses the affine `*` operator, deprecated in affine 3.
        warnings.filterwarnings("ignore", category=PendingDeprecationWarning, module=r"rasterstats\.")
        stats = zonal_stats(zones.geometry, str(raster_path), stats="sum", nodata=None)
    values = [s["sum"] if s["sum"] is not None else float("nan") for s in stats]
    return pd.Series(values, index=cells["cell"].to_numpy(), name="population", dtype="float64")


def cell_weights(population: pd.Series) -> pd.Series:
    """Share of the citywide total per cell. NaN population stays NaN."""
    total = population.sum(skipna=True)
    if not total > 0:
        raise ValueError("total population is 0; cannot compute cell weights")
    return population / total


def allocate(summary: pd.DataFrame, weights: pd.Series) -> pd.DataFrame:
    """The `demand_cells` table: one row per cell x summary row."""
    rows = []
    for _, s in summary.iterrows():
        for cell, w in weights.items():
            missing = pd.isna(w)
            rows.append(
                {
                    "cell": cell,
                    "charger_class": s["charger_class"],
                    "year": s["year"],
                    **{k: float("nan") if missing else w * s[k] for k in _KWH},
                    "in_coverage": not missing,
                }
            )
    return pd.DataFrame(
        rows, columns=["cell", "charger_class", "year", *_KWH, "in_coverage"]
    )
