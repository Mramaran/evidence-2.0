"""Write the NormCheck hand-audit sheet (plan Task 26): grid squares drawn at random, seed recorded.

    python scripts/make_normcheck_sheet.py [--n 30] [--seed 20261202]

Writes data/labels/normcheck_to_audit.csv and a .kml of the same squares (import into Google My Maps or
Google Earth to see each square's outline). The rule's own result is never written: the auditor judges
each square from the map alone. The filled sheet is saved as data/labels/normcheck_audit.csv, the file
the pipeline reads; the blank sheet has a different name so the pipeline never scores empty answers.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape

import geopandas as gpd
import pandas as pd

COLUMNS = ["square_id", "centre_lat", "centre_lon", "sw_lat", "sw_lon", "ne_lat", "ne_lon",
           "n_listed", "listed_in_register", "map_link", "manual_result", "notes"]


def _label(name, operator) -> str:
    name = "" if pd.isna(name) else str(name).strip()
    operator = "" if pd.isna(operator) else str(operator).strip()
    if name and operator:
        return f"{name} ({operator})"
    return name or operator or "unnamed"


def audit_sheet(squares: gpd.GeoDataFrame, sites: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    """n squares sampled uniformly (seeded) with their register listings; no rule result."""
    if n > len(squares):
        raise ValueError(f"asked for {n} squares but the grid has only {len(squares)} squares")
    sq = squares.to_crs(4326)
    take = sq.sample(n=n, random_state=seed).sort_values("square_id").reset_index(drop=True)

    s = sites[sites["lat"].notna() & sites["lon"].notna()]
    pts = gpd.GeoDataFrame({"label": [_label(a, b) for a, b in zip(s["name"], s["operator"])]},
                           geometry=gpd.points_from_xy(s["lon"], s["lat"]), crs=4326)
    joined = gpd.sjoin(pts, take[["square_id", "geometry"]], predicate="within")
    listed = joined.groupby("square_id")["label"].agg(lambda v: "; ".join(sorted(v)))

    rows = []
    for sid, geom in zip(take["square_id"], take.geometry):
        c = geom.centroid
        minx, miny, maxx, maxy = geom.bounds
        rows.append({
            "square_id": sid, "centre_lat": round(c.y, 6), "centre_lon": round(c.x, 6),
            "sw_lat": round(miny, 6), "sw_lon": round(minx, 6), "ne_lat": round(maxy, 6), "ne_lon": round(maxx, 6),
            "n_listed": int((joined["square_id"] == sid).sum()),
            "listed_in_register": listed.get(sid, ""),
            "map_link": f"https://www.google.com/maps/search/EV+charging+station/@{c.y:.6f},{c.x:.6f},16z",
            "manual_result": None, "notes": None,
        })
    return pd.DataFrame(rows, columns=COLUMNS)


def to_kml(sheet: pd.DataFrame, squares: gpd.GeoDataFrame) -> str:
    """KML with one outline per sampled square, named by square_id."""
    sq = squares.to_crs(4326).set_index("square_id")
    marks = []
    for sid in sheet["square_id"]:
        ring = " ".join(f"{x:.6f},{y:.6f},0" for x, y in sq.loc[sid, "geometry"].exterior.coords)
        marks.append(
            f"<Placemark><name>{escape(str(sid))}</name><styleUrl>#sq</styleUrl>"
            f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{ring}</coordinates>"
            f"</LinearRing></outerBoundaryIs></Polygon></Placemark>")
    style = ('<Style id="sq"><LineStyle><color>ff0000ff</color><width>3</width></LineStyle>'
             '<PolyStyle><fill>0</fill></PolyStyle></Style>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
            f"<name>NormCheck audit squares</name>{style}{''.join(marks)}</Document></kml>\n")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--squares", default="data/processed/squares.geojson")
    ap.add_argument("--sites", default="data/processed/sites.parquet")
    ap.add_argument("--out", default="data/labels/normcheck_to_audit.csv")
    args = ap.parse_args(argv)

    squares = gpd.read_file(args.squares)
    sheet = audit_sheet(squares, pd.read_parquet(args.sites), args.n, args.seed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.to_csv(out, index=False)
    out.with_suffix(".kml").write_text(to_kml(sheet, squares), encoding="utf-8")
    print(f"{out}: {len(sheet)} of {len(squares)} squares, seed {args.seed}; outlines in {out.with_suffix('.kml')}")


if __name__ == "__main__":
    main()
