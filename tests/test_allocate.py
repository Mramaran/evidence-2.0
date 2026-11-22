import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from evidence.wattneed.allocate import allocate, cell_weights, population_per_cell


def test_weights_and_conservation():
    w = cell_weights(pd.Series({"a": 300.0, "b": 100.0, "c": np.nan}))
    assert abs(w.sum() - 1.0) < 1e-9 and np.isnan(w["c"]) and w["a"] == 0.75
    summ = pd.DataFrame([{"charger_class": "car", "year": 2026, "kwh_p10": 80, "kwh_p50": 100, "kwh_p90": 140}])
    d = allocate(summ, w)
    assert abs(d["kwh_p50"].sum() - 100) < 1e-9
    c = d[d["cell"] == "c"].iloc[0]
    assert not c["in_coverage"] and np.isnan(c["kwh_p50"])     # missing, not zero


def test_zero_population_is_refused():
    with pytest.raises(ValueError):
        cell_weights(pd.Series({"a": 0.0}))


def test_population_per_cell_zonal_sum_and_nodata(tmp_path):
    # 4x2 raster of 1-degree pixels, CRS 4326. Left 2 columns = 10 each, right 2 = nodata.
    data = np.array([[10, 10, -1, -1], [10, 10, -1, -1]], dtype="float32")
    path = tmp_path / "pop.tif"
    with rasterio.open(
        path, "w", driver="GTiff", height=2, width=4, count=1, dtype="float32",
        crs="EPSG:4326", transform=from_origin(0, 2, 1, 1), nodata=-1,
    ) as dst:
        dst.write(data, 1)
    cells = gpd.GeoDataFrame(
        {"cell": ["has_pop", "no_data"]},
        geometry=[box(0.1, 0.1, 1.9, 1.9), box(2.1, 0.1, 3.9, 1.9)],
        crs="EPSG:4326",
    )
    pop = population_per_cell(path, cells)
    assert pop["has_pop"] == 40.0
    assert np.isnan(pop["no_data"])

def test_coarse_raster_is_split_so_no_cell_is_empty_or_doubled(tmp_path):
    """Final review I5: a ~1 km (30 arcsec) raster against ~0.74 km2 H3 res-8 cells."""
    from evidence.geo import cells_for_boundary
    cells = cells_for_boundary(box(73.80, 18.45, 73.90, 18.55), 8)
    deg = 30 / 3600
    n = int(0.3 / deg)
    path = tmp_path / "pop_1km.tif"
    with rasterio.open(path, "w", driver="GTiff", height=n, width=n, count=1, dtype="float32",
                       crs="EPSG:4326", transform=from_origin(73.75, 18.60, deg, deg), nodata=-1) as dst:
        dst.write(np.full((1, n, n), 1000.0, dtype="float32"))
    pop = population_per_cell(path, cells)
    assert pop.notna().all()                                       # every cell gets people
    assert pop.max() / pop.min() < 1.3                             # uniform density stays near-uniform
    assert pop.attrs["upsample"] > 1 and 800 < pop.attrs["pixel_m"] < 1000
