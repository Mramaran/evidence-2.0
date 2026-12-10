"""Station locations from the BEE public charging station list.

    python scripts/prepare_bee.py data/raw/bee/<YYYY-MM-DD>/EV_PCS_Data_29277.pdf

Input: Bureau of Energy Efficiency (Ministry of Power), "EV Public Charging Stations Data till 26th October
2025", https://beeindia.gov.in/WriteReadData/RTF1984/EV_PCS_Data_29277.pdf (1,159 pages), saved unchanged.

Output, beside the PDF: ``bee_pcs_locations.csv`` (lat, lon, n_chargers), one row per distinct location
(coordinates to 5 decimals), n_chargers = number of list rows (chargers) at it. Each row of the list is one
charger; distinct locations are stations: Maharashtra gives 4,136 against the official 4,155 (PIB, 1 Aug 2025)
and India 28,789 against the 29,277 in the file name. District and state come later from the boundary files,
by coordinates, the same way open-data stations are counted. Needs ``pdftotext`` (poppler-utils).
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

import pandas as pd

# A latitude and longitude printed side by side, each with at least 4 decimals (pin codes and standard
# numbers such as 17017.2 do not match). India's extent filters out stray pairs.
_PAIR = re.compile(r"(?<![\d.])(\d{1,2}\.\d{4,})\s+(\d{2,3}\.\d{4,})(?![\d.])")
_LAT, _LON = (6.0, 37.5), (68.0, 98.0)


def locations(text: str) -> pd.DataFrame:
    pts = [(round(float(a), 5), round(float(b), 5)) for a, b in _PAIR.findall(text)]
    pts = [(la, lo) for la, lo in pts if _LAT[0] < la < _LAT[1] and _LON[0] < lo < _LON[1]]
    df = pd.DataFrame(pts, columns=["lat", "lon"])
    if df.empty:
        return pd.DataFrame({"lat": pd.Series(dtype=float), "lon": pd.Series(dtype=float),
                             "n_chargers": pd.Series(dtype=int)})
    return df.groupby(["lat", "lon"], as_index=False).size().rename(columns={"size": "n_chargers"})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pdf", type=Path)
    pdf = ap.parse_args().pdf
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True, text=True).stdout
    out = locations(text)
    dest = pdf.parent / "bee_pcs_locations.csv"
    out.to_csv(dest, index=False)
    print(f"{dest}: {len(out):,} locations, {int(out['n_chargers'].sum()):,} chargers")


if __name__ == "__main__":
    main()
