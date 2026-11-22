"""Urban 1 km x 1 km grid rule: one result per square."""
import geopandas as gpd
import numpy as np
import pandas as pd


def completeness_cap(completeness, settings) -> str:
    """Confidence ceiling from register completeness; low when unknown."""
    if completeness is None or pd.isna(completeness):
        return "low"
    c = settings["verdict"]["confidence"]
    if completeness >= c["completeness_medium"]:
        return "high"
    if completeness >= c["completeness_low"]:
        return "medium"
    return "low"


def evaluate_urban_grid(squares, sites, completeness, settings) -> gpd.GeoDataFrame:
    """Result per square: pass / unknown / fail_no_listed_station."""
    s = pd.DataFrame(sites)
    s = s[s["lat"].notna() & s["lon"].notna()]
    pts = gpd.GeoDataFrame(
        # An unknown qualification is not qualified supply (missing never passes a square).
        {"qualified": s["qualified"].astype("boolean").fillna(False).astype(bool).to_numpy(),
         "tier": s["tier"].to_numpy()},
        geometry=gpd.points_from_xy(s["lon"].to_numpy(), s["lat"].to_numpy()),
        crs=4326,
    ).to_crs(squares.crs)
    joined = gpd.sjoin(pts, squares[["square_id", "geometry"]], predicate="within")
    qual = set(joined.loc[joined["qualified"], "square_id"])
    any_unq = set(joined.loc[(~joined["qualified"]) | (joined["tier"] == "C"), "square_id"])
    cap = completeness_cap(completeness, settings)

    results, confs = [], []
    for sid in squares["square_id"]:
        if sid in qual:
            results.append("pass"), confs.append("high")
        elif sid in any_unq:
            results.append("unknown"), confs.append("low")
        else:
            results.append("fail_no_listed_station"), confs.append(cap)
    out = squares[["square_id", "geometry"]].copy()
    out["result"] = results
    out["confidence"] = confs
    return gpd.GeoDataFrame(out, geometry="geometry", crs=squares.crs)


def inherit_to_cells(cells, squares_result) -> pd.Series:
    """Cell -> square result by cell centre; unknown when in no square."""
    pts = gpd.GeoDataFrame(
        {"cell": cells["cell"].to_numpy()},
        geometry=gpd.points_from_xy(cells["lon"].to_numpy(), cells["lat"].to_numpy()),
        crs=4326,
    ).to_crs(squares_result.crs)
    j = gpd.sjoin(pts, squares_result[["result", "geometry"]], predicate="within")
    j = j[~j["cell"].duplicated()].set_index("cell")["result"]
    idx = pd.Index(cells["cell"].to_numpy())
    out = pd.Series(j.reindex(idx).fillna("unknown").to_numpy(), index=idx, name="rule_result")
    return out


def audit_agreement(squares_result, audit) -> float:
    """Share of audited squares whose manual_result equals the computed result."""
    if len(audit) == 0:
        return float("nan")
    m = audit.merge(squares_result[["square_id", "result"]], on="square_id", how="left")
    return float((m["manual_result"] == m["result"]).mean())
