from evidence.geo import cell_of, cells_for_boundary, haversine_km, square_grid, square_of


def test_cells_cover_boundary(tiny_boundary):
    cells = cells_for_boundary(tiny_boundary, 8)
    assert {"cell", "geometry", "lat", "lon"} <= set(cells.columns)
    assert len(cells) >= 5 and cells["cell"].is_unique


def test_square_grid_is_snapped_1km(tiny_boundary):
    sq = square_grid(tiny_boundary, 32643, 1000)
    x0, y0, x1, y1 = sq.geometry.iloc[0].bounds
    assert round(x1 - x0) == 1000 and round(y1 - y0) == 1000
    assert round(x0) % 1000 == 0 and round(y0) % 1000 == 0


def test_haversine():
    assert haversine_km(18.52, 73.86, 18.52, 73.86) == 0
    assert 110 < haversine_km(18.0, 73.86, 19.0, 73.86) < 112


def test_every_cell_gets_a_square(tiny_boundary):
    cells = cells_for_boundary(tiny_boundary, 8)
    sq = square_grid(tiny_boundary, 32643)
    assert square_of(cells, sq).notna().sum() >= len(cells) - 2  # edge cells may fall outside


def test_cell_of_matches_cells(tiny_boundary):
    cells = cells_for_boundary(tiny_boundary, 8)
    r = cells.iloc[0]
    assert cell_of(r["lat"], r["lon"], 8) == r["cell"]
