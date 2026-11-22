"""Build the boundary files the pipeline reads from downloaded source files.

    python scripts/prepare_boundaries.py data/raw/boundaries/<YYYY-MM-DD>

Inputs (in that folder, downloaded unchanged):
- pune-electoral-wards_2022.geojson   DataMeet Municipal_Spatial_Data/Pune (CC BY-SA 2.5 IN)
- pcmc-electoral-wards.geojson        DataMeet Municipal_Spatial_Data/PCMC (CC BY-SA 2.5 IN)
- geoBoundaries-IND-ADM1_simplified.geojson   geoBoundaries gbOpen IND ADM1 (CC BY 2.5 IN)
- geoBoundaries-IND-ADM2_simplified.geojson   geoBoundaries gbOpen IND ADM2 (ODbL 1.0)

Outputs (same folder):
- pmc.geojson, pcmc.geojson: the wards dissolved into one outline each. Interior holes smaller
  than MIN_HOLE_HA are filled (gaps between traced wards); larger holes are kept, because they
  can be real enclaves such as cantonments. No other edit is made: in particular the PMC wards
  still include Fursungi and Uruli Devachi, which a person must review.
- india_states.geojson: a `state` column holding the canonical name from config/state_names.csv
  (accents removed from the geoBoundaries names), plus `source_name`.
- maharashtra_districts.geojson: districts whose representative point lies in Maharashtra, with a
  `district` column (accents removed) plus `source_name`.
"""
from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import MultiPolygon, Polygon

MIN_HOLE_HA = 1.0
UTM = 32643
ROOT = Path(__file__).resolve().parent.parent


def plain(name: str) -> str:
    """Remove accents: 'Mahārāshtra' -> 'Maharashtra'."""
    return "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))


def _fill_small_holes(geom, min_area_m2: float):
    def fix(p: Polygon) -> Polygon:
        return Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area >= min_area_m2])
    if isinstance(geom, MultiPolygon):
        return MultiPolygon([fix(p) for p in geom.geoms])
    return fix(geom)


def dissolve_wards(path: Path, name: str) -> tuple[gpd.GeoDataFrame, dict]:
    wards = gpd.read_file(path)
    wards = wards.set_geometry(shapely.force_2d(wards.geometry)).set_crs(4326, allow_override=True)
    outline = shapely.make_valid(wards.to_crs(UTM).union_all())
    parts = list(outline.geoms) if isinstance(outline, MultiPolygon) else [outline]
    holes_before = sum(len(p.interiors) for p in parts)
    filled = _fill_small_holes(outline, MIN_HOLE_HA * 1e4)
    fparts = list(filled.geoms) if isinstance(filled, MultiPolygon) else [filled]
    out = gpd.GeoDataFrame({"name": [name]}, geometry=[filled], crs=UTM).to_crs(4326)
    info = {"wards": len(wards), "parts": len(fparts), "holes_before": holes_before,
            "holes_kept": sum(len(p.interiors) for p in fparts), "area_km2": round(filled.area / 1e6, 1)}
    return out, info


def main(folder: str) -> None:
    d = Path(folder)
    for src, dst, name in (("pune-electoral-wards_2022.geojson", "pmc.geojson", "PMC"),
                           ("pcmc-electoral-wards.geojson", "pcmc.geojson", "PCMC")):
        out, info = dissolve_wards(d / src, name)
        out.to_file(d / dst, driver="GeoJSON")
        print(dst, info)

    canon = pd.read_csv(ROOT / "config" / "state_names.csv")
    canonical = set(canon["canonical"])
    adm1 = gpd.read_file(d / "geoBoundaries-IND-ADM1_simplified.geojson")
    adm1["state"] = adm1["shapeName"].map(plain)
    unmatched = sorted(set(adm1["state"]) - canonical)
    if unmatched:
        raise ValueError(f"state names not in config/state_names.csv: {unmatched}")
    states = adm1[["state", "shapeName", "geometry"]].rename(columns={"shapeName": "source_name"})
    states.to_file(d / "india_states.geojson", driver="GeoJSON")
    print("india_states.geojson", len(states), "states/UTs")

    mh = adm1.loc[adm1["state"] == "Maharashtra", "geometry"].union_all()
    adm2 = gpd.read_file(d / "geoBoundaries-IND-ADM2_simplified.geojson")
    inside = adm2[adm2.geometry.representative_point().within(mh)].copy()
    inside["district"] = inside["shapeName"].map(plain)
    districts = inside[["district", "shapeName", "geometry"]].rename(columns={"shapeName": "source_name"})
    districts.to_file(d / "maharashtra_districts.geojson", driver="GeoJSON")
    print("maharashtra_districts.geojson", len(districts), "districts:", sorted(districts["district"]))


if __name__ == "__main__":
    main(sys.argv[1])
