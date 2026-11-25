"""Build the VAHAN and national tables the pipeline reads from the manual dashboard exports.

    python scripts/prepare_vahan.py data/raw/vahan/<YYYY-MM-DD> [--national data/raw/national/<YYYY-MM-DD>]

Inputs (downloaded unchanged, in ``<vahan folder>/exports/``):
- ``MH12_<year>.xlsx``, ``MH14_<year>.xlsx``: VAHAN4 dashboard, Y = Vehicle Class, X = Month Wise,
  calendar year, fuel = ELECTRIC(BOV) + PURE EV. One workbook per office and year.
- ``state_fuel_till_today.xlsx``: Y = State, X = Fuel, "Till Today", no filter.

Outputs:
- ``<vahan folder>/registrations.csv`` in the ``registrations`` contract
  (rto_code, state, month, segment, registrations). Vehicle classes are mapped to segments with
  ``SEGMENT_MAP`` below; classes in ``EXCLUDED`` are dropped. The month the export was taken in is
  dropped because it is incomplete (``--drop-from``, default: the folder's month).
- ``<vahan folder>/state_ev_registrations.csv`` (state, ev_registered, as_of): ELECTRIC(BOV) + PURE EV,
  state names as printed by VAHAN (config/state_names.csv maps them).
- with ``--national``: ``state_station_counts.csv`` copied from the chosen transcription
  (``--stations``, default the PIB 2025 all-operator table).
"""
from __future__ import annotations

import argparse
import re
import shutil
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore", message="Workbook contains no default style")

EV_FUELS = ("ELECTRIC(BOV)", "PURE EV")
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

# VAHAN vehicle class -> pipeline segment. A team assumption; documented in SEGMENT_MAP.md.
SEGMENT_MAP = {
    "M-CYCLE/SCOOTER": "e2w",
    "M-CYCLE/SCOOTER-WITH SIDE CAR": "e2w",
    "MOPED": "e2w",
    "MOTOR CYCLE/SCOOTER-USED FOR HIRE": "e2w",
    "MOTORISED CYCLE (CC > 25CC)": "e2w",
    "E-RICKSHAW(P)": "e3w",
    "E-RICKSHAW WITH CART (G)": "e3w",
    "THREE WHEELER (PASSENGER)": "e3w",
    "THREE WHEELER (GOODS)": "e3w",
    "THREE WHEELER (PERSONAL)": "e3w",
    "MOTOR CAR": "ecar",
    "MOTOR CAB": "ecar",
    "MAXI CAB": "ecar",
    "BUS": "ebus",
    "SCHOOL BUS": "ebus",
    "GOODS CARRIER": "egoods",
    "ARTICULATED VEHICLE": "egoods",
}
EXCLUDED = {"ADAPTED VEHICLE", "AGRICULTURAL TRACTOR", "FORK LIFT", "VEHICLE FITTED WITH GENERATOR"}


def _num(v) -> float:
    if pd.isna(v):
        return 0.0
    return float(str(v).replace(",", "").strip() or 0)


def read_class_month(path: Path) -> tuple[str, int, pd.DataFrame]:
    """One VAHAN class x month workbook -> (rto_code, year, long table of class, month, count)."""
    raw = pd.read_excel(path, header=None)
    title = str(raw.iat[0, 0])
    m = re.search(r"-\s*(MH\d+)\s*,.*\((\d{4})\)", title)
    if not m:
        raise ValueError(f"{path.name}: cannot read office and year from title {title!r}")
    rto, year = m.group(1), int(m.group(2))
    header = raw.iloc[3]
    month_cols = {c: MONTHS.index(str(header[c]).strip()) + 1
                  for c in raw.columns if str(header[c]).strip() in MONTHS}
    rows = []
    for _, r in raw.iloc[4:].iterrows():
        cls = r[1]
        if pd.isna(cls):
            continue
        cls = str(cls).strip()
        for c, mon in month_cols.items():
            rows.append({"vehicle_class": cls, "month": f"{year}-{mon:02d}", "registrations": _num(r[c])})
    return rto, year, pd.DataFrame(rows)


def build_registrations(exports: Path, drop_from: str) -> pd.DataFrame:
    parts = []
    for p in sorted(exports.glob("MH*_*.xlsx")):
        rto, _, df = read_class_month(p)
        unknown = set(df["vehicle_class"]) - set(SEGMENT_MAP) - EXCLUDED
        if unknown:
            raise ValueError(f"{p.name}: vehicle classes with no segment mapping: {sorted(unknown)}")
        df = df[df["vehicle_class"].isin(SEGMENT_MAP)]
        df = df.assign(rto_code=rto, segment=df["vehicle_class"].map(SEGMENT_MAP))
        parts.append(df)
    if not parts:
        raise FileNotFoundError(f"no MH*_*.xlsx under {exports}")
    reg = pd.concat(parts, ignore_index=True)
    reg = reg[reg["month"] < drop_from]
    out = (reg.groupby(["rto_code", "segment", "month"], as_index=False)["registrations"].sum()
              .assign(state="Maharashtra"))
    out["registrations"] = out["registrations"].astype(int)
    return out[["rto_code", "state", "month", "segment", "registrations"]]


def build_state_evs(path: Path, as_of: str) -> pd.DataFrame:
    raw = pd.read_excel(path, header=None)
    header = raw.iloc[3]
    cols = [c for c in raw.columns if str(header[c]).strip() in EV_FUELS]
    if len(cols) != len(EV_FUELS):
        raise ValueError(f"{path.name}: expected fuel columns {EV_FUELS}, found {[header[c] for c in cols]}")
    body = raw.iloc[4:]
    body = body[body[1].notna()]
    ev = body[cols].map(_num).sum(axis=1).astype(int)
    return pd.DataFrame({"state": body[1].astype(str).str.strip(), "ev_registered": ev, "as_of": as_of})


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("vahan_folder", type=Path)
    ap.add_argument("--drop-from", help="first month (YYYY-MM) to drop as incomplete; default the folder's month")
    ap.add_argument("--national", type=Path)
    ap.add_argument("--stations", default="state_station_counts_PIB2025.csv")
    a = ap.parse_args(argv)

    as_of = a.vahan_folder.name  # YYYY-MM-DD
    drop_from = a.drop_from or as_of[:7]
    reg = build_registrations(a.vahan_folder / "exports", drop_from)
    reg.to_csv(a.vahan_folder / "registrations.csv", index=False)
    print(f"registrations.csv: {len(reg)} rows, {reg['month'].min()}..{reg['month'].max()}, "
          f"{reg['registrations'].sum():,} EVs (months from {drop_from} dropped)")
    print(reg.groupby(["rto_code", "segment"])["registrations"].sum().to_string())

    st = build_state_evs(a.vahan_folder / "exports" / "state_fuel_till_today.xlsx", as_of)
    st.to_csv(a.vahan_folder / "state_ev_registrations.csv", index=False)
    print(f"state_ev_registrations.csv: {len(st)} states, {st['ev_registered'].sum():,} EVs")

    if a.national:
        shutil.copyfile(a.national / a.stations, a.national / "state_station_counts.csv")
        print(f"state_station_counts.csv <- {a.stations}")


if __name__ == "__main__":
    main()
