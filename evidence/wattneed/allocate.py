"""Spread citywide demand to analysis cells by population weight."""
import math
import warnings

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import from_bounds
from rasterstats import zonal_stats

_KWH = ["kwh_p10", "kwh_p50", "kwh_p90"]
_MIN_PIXELS_PER_CELL = 3    # below this, pixel-centre sums leave cells empty or doubled: split pixels
_SUBPIXELS_PER_CELL = 64    # target number of sub-pixels per cell after the split


def _pixel_area_m2(src, zones) -> float:
    """Area of one raster pixel in m2 (geographic rasters: at the zones' mean latitude)."""
    rx, ry = abs(src.transform.a), abs(src.transform.e)
    if src.crs is not None and src.crs.is_geographic:
        lat = float(np.mean([zones.total_bounds[1], zones.total_bounds[3]]))
        return rx * 111_320.0 * math.cos(math.radians(lat)) * ry * 110_574.0
    return rx * ry


def _zonal_sum(geoms, raster, **kw) -> list[float]:
    with warnings.catch_warnings():
        # rasterstats uses the affine `*` operator, deprecated in affine 3.
        warnings.filterwarnings("ignore", category=PendingDeprecationWarning, module=r"rasterstats\.")
        stats = zonal_stats(geoms, raster, stats="sum", **kw)
    return [s["sum"] if s["sum"] is not None else float("nan") for s in stats]


def population_per_cell(raster_path, cells: gpd.GeoDataFrame) -> pd.Series:
    """People per cell (zonal sum). NaN where the raster has no valid pixel.

    The zonal sum counts a pixel for the cell holding its centre. When a cell spans fewer than
    `_MIN_PIXELS_PER_CELL` pixels (a 1 km product against ~0.74 km2 H3 res-8 cells), some cells
    would hold no pixel centre (NaN) and others two. The raster is then split into k x k equal sub-pixels, each carrying
    1/k2 of the pixel's people (people spread evenly within a pixel), so every cell gets its share by
    area. `.attrs` records the pixel size in metres and the split factor `upsample`.
    """
    with rasterio.open(raster_path) as src:
        zones = cells.to_crs(src.crs) if cells.crs is not None and src.crs is not None else cells
        metric = cells if cells.crs is None else cells.to_crs(cells.estimate_utm_crs())
        cell_area = float(metric.geometry.area.mean()) if len(cells) else float("nan")
        pixel_area = _pixel_area_m2(src, zones)
        k = 1
        if cell_area > 0 and pixel_area > 0 and cell_area / pixel_area < _MIN_PIXELS_PER_CELL:
            k = max(2, math.ceil(math.sqrt(_SUBPIXELS_PER_CELL * pixel_area / cell_area)))
        if k == 1:
            values = _zonal_sum(zones.geometry, str(raster_path), nodata=None)
        else:
            left, bottom, right, top = zones.total_bounds
            pad_x, pad_y = abs(src.transform.a), abs(src.transform.e)
            win = from_bounds(left - pad_x, bottom - pad_y, right + pad_x, top + pad_y, src.transform)
            win = win.round_offsets().round_lengths().intersection(
                rasterio.windows.Window(0, 0, src.width, src.height))
            h, w = int(win.height) * k, int(win.width) * k
            data = src.read(1, window=win, out_shape=(h, w), resampling=Resampling.nearest,
                            masked=True).astype("float64")
            nodata = src.nodata if src.nodata is not None else -1.0e30
            arr = np.where(np.ma.getmaskarray(data), nodata, np.ma.getdata(data) / (k * k))
            affine = src.window_transform(win) @ rasterio.Affine.scale(1.0 / k, 1.0 / k)
            # Round off the float noise of summing k2 shares (well below one person).
            values = [round(v, 6) for v in _zonal_sum(zones.geometry, arr, affine=affine, nodata=nodata)]
    out = pd.Series(values, index=cells["cell"].to_numpy(), name="population", dtype="float64")
    out.attrs = {"pixel_m": round(math.sqrt(pixel_area), 1) if pixel_area > 0 else None, "upsample": k}
    return out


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
