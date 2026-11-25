"""Write the hand-labelling sheet from the pipeline's candidate pairs."""
import argparse
from pathlib import Path

import pandas as pd

from evidence.truecount.completeness import sample_pairs

FIELDS = ["name", "operator", "lat", "lon", "power_kw"]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--pairs", default="data/processed/pairs_india.parquet")
    ap.add_argument("--out", default="data/labels/pairs_to_label.csv")
    args = ap.parse_args(argv)

    pairs = pd.read_parquet(args.pairs)
    if "in_pilot" in pairs.columns:
        # Every pilot (Pune) pair first; India-wide pairs fill the sheet up to --n, half matches and half not.
        flag = pairs["in_pilot"].astype(bool)
        pilot, rest = pairs[flag], pairs[~flag]
        take = pilot if len(pilot) <= args.n else sample_pairs(pilot, args.n, args.seed)
        parts = [take.assign(label_a=float("nan"), label_b=float("nan"))]
        if args.n > len(take) and len(rest):
            parts.append(sample_pairs(rest, args.n - len(take), args.seed))
        sheet = pd.concat(parts, ignore_index=True).sort_values("distance_m", kind="stable").reset_index(drop=True)
    else:
        sheet = sample_pairs(pairs, args.n, args.seed)
    sheet["map_link"] = ""  # left blank so the sheet works offline
    # The matcher's own prediction (is_match) is never shown: annotators label independently of it.
    cols = ["record_id_a", "record_id_b", "distance_m"]
    cols += [f"{f}_{s}" for s in ("a", "b") for f in FIELDS]
    cols += ["map_link", "label_a", "label_b"]
    required = ["record_id_a", "record_id_b", "distance_m", "name_a", "name_b",
                "operator_a", "operator_b", "lat_a", "lon_a", "lat_b", "lon_b"]
    missing = [c for c in required if c not in sheet.columns]
    if missing:
        raise ValueError(
            f"pairs file {args.pairs} is missing required columns: {missing}")
    # optional columns (power_kw_*) stay tolerant
    sheet = sheet[[c for c in cols if c in sheet.columns]]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.to_csv(out, index=False)


if __name__ == "__main__":
    main()
