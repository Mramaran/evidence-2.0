"""Cells (H3), the 1 km square grid and distances."""
from __future__ import annotations

import math

import geopandas as gpd
import h3
import numpy as np
import pandas as pd
from shapely.geometry import MultiPolygon, Polygon, box


def cells_for_boundary(boundary: Polygon | MultiPolygon, resolution: int) -> gpd.GeoDataFrame:
    """H3 cells whose centres fall in the boundary. EPSG:4326; lat/lon are centres."""
    ids = sorted(h3.geo_to_cells(boundary, resolution))
    centres = [h3.cell_to_latlng(c) for c in ids]
    polys = [Polygon([(lng, lat) for lat, lng in h3.cell_to_boundary(c)]) for c in ids]
    return gpd.GeoDataFrame(
        {
            "cell": ids,
            "lat": [c[0] for c in centres],
            "lon": [c[1] for c in centres],
        },
        geometry=polys,
        crs="EPSG:4326",
    )


def square_grid(boundary: Polygon | MultiPolygon, utm_epsg: int, size_m: int = 1000) -> gpd.GeoDataFrame:
    """Squares of size_m (origin snapped to multiples of size_m) that intersect the boundary."""
    proj = gpd.GeoSeries([boundary], crs="EPSG:4326").to_crs(epsg=utm_epsg).iloc[0]
    minx, miny, maxx, maxy = proj.bounds
    x_start = int(math.floor(minx / size_m)) * size_m
    y_start = int(math.floor(miny / size_m)) * size_m
    ids, geoms = [], []
    for x in range(x_start, int(math.ceil(maxx)), size_m):
        for y in range(y_start, int(math.ceil(maxy)), size_m):
            sq = box(x, y, x + size_m, y + size_m)
            if sq.intersects(proj):
                ids.append(f"E{x // 1000}_N{y // 1000}")
                geoms.append(sq)
    return gpd.GeoDataFrame({"square_id": ids}, geometry=geoms, crs=f"EPSG:{utm_epsg}")


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km; numpy-broadcastable."""
    lat1, lon1, lat2, lon2 = (np.radians(np.asarray(v, dtype=float)) for v in (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * np.arcsin(np.sqrt(a))


def cell_of(lat: float, lon: float, resolution: int) -> str:
    return h3.latlng_to_cell(lat, lon, resolution)


def square_of(cells: pd.DataFrame, squares: gpd.GeoDataFrame) -> pd.Series:
    """square_id containing each cell centre, indexed by cell; NaN where in no square."""
    pts = gpd.GeoDataFrame(
        {"cell": cells["cell"].to_numpy()},
        geometry=gpd.points_from_xy(cells["lon"], cells["lat"]),
        crs="EPSG:4326",
    ).to_crs(squares.crs)
    joined = gpd.sjoin(pts, squares[["square_id", "geometry"]], how="left", predicate="within")
    joined = joined.drop_duplicates("cell")
    return pd.Series(joined["square_id"].to_numpy(), index=joined["cell"].to_numpy(), name="square_id")
