"""Combine the two annotators' labelled sheets into the file the pipeline and gate read.

    python scripts/merge_labels.py --a <annotator A csv> --b <annotator B csv> [--out data/labels/pairs.csv]

Pairs are matched on (record_id_a, record_id_b), so row order may differ. Both files must hold the same
pairs, A must carry label_a and B label_b, and every given label must be 0 or 1. Blank labels stay blank
(the gate counts only rows with both labels). Disagreements are kept as they are: the metric reports them.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

KEY = ["record_id_a", "record_id_b"]


def _read(path: str, col: str) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"record_id_a": str, "record_id_b": str})
    if col not in df.columns:
        raise ValueError(f"{path}: expected a {col} column (is this the right annotator's file?)")
    if df.duplicated(KEY).any():
        raise ValueError(f"{path}: a pair appears twice")
    lab = pd.to_numeric(df[col], errors="coerce")
    bad = df[col].notna() & ~lab.isin([0, 1])
    if bad.any():
        raise ValueError(f"{path}: {col} must be 0 or 1 (found {df.loc[bad, col].iloc[0]!r})")
    df[col] = lab.astype("Int64")
    return df


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--out", default="data/labels/pairs.csv")
    args = ap.parse_args(argv)

    a, b = _read(args.a, "label_a"), _read(args.b, "label_b")
    if set(map(tuple, a[KEY].to_numpy())) != set(map(tuple, b[KEY].to_numpy())):
        raise ValueError("the two files must hold the same pairs")
    out = a.drop(columns=["label_b"], errors="ignore").merge(b[KEY + ["label_b"]], on=KEY, how="left")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False)

    both = out[["label_a", "label_b"]].notna().all(axis=1)
    agree = both & (out["label_a"] == out["label_b"])
    print(f"{args.out}: {len(out)} pairs, {int(both.sum())} labelled by both, "
          f"{int(agree.sum())} agree, {int((both & ~agree).sum())} disagree")


if __name__ == "__main__":
    main()
