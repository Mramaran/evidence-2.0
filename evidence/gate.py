"""30 Nov register gate (spec 13): three schedule checks on the processed outputs.

    python -m evidence.gate [--out-root data/processed] [--labels data/labels/pairs.csv]

Prints one line per check, then `GATE: PASS` (exit 0) or `GATE: FAIL` (exit 1).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

_TIERS = {"A", "B", "C", "D"}
MIN_LABELLED_PAIRS = 150


def _register_tiered(out_root: Path) -> bool:
    path = out_root / "sites.parquet"
    if not path.exists():
        return False
    sites = pd.read_parquet(path, columns=["tier"])
    return len(sites) > 0 and bool(sites["tier"].isin(_TIERS).all())


def _pairs_labelled(labels: Path) -> bool:
    """At least MIN_LABELLED_PAIRS rows with both labels, and every given label is 0 or 1
    (the pipeline's matching_metrics refuses anything else, so the gate must too)."""
    if not labels.exists():
        return False
    df = pd.read_csv(labels)
    if not {"label_a", "label_b"} <= set(df.columns):
        return False
    lab = df[["label_a", "label_b"]]
    num = lab.apply(pd.to_numeric, errors="coerce")
    if (lab.notna() & ~num.isin([0, 1])).any().any():
        return False
    return int(lab.notna().all(axis=1).sum()) >= MIN_LABELLED_PAIRS


def _demand_baseline_runs(out_root: Path) -> bool:
    path = out_root / "demand_cells.parquet"
    if not path.exists():
        return False
    cov = pd.read_parquet(path, columns=["in_coverage"])["in_coverage"]
    return bool(cov.astype("boolean").fillna(False).any())


def gate_report(out_root="data/processed", labels="data/labels/pairs.csv") -> dict:
    out_root, labels = Path(out_root), Path(labels)
    report = {
        "register_tiered": _register_tiered(out_root),
        "pairs_labelled_150": _pairs_labelled(labels),
        "demand_baseline_runs": _demand_baseline_runs(out_root),
    }
    report["passed"] = all(report.values())
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="30 Nov register gate")
    ap.add_argument("--out-root", default="data/processed")
    ap.add_argument("--labels", default="data/labels/pairs.csv")
    args = ap.parse_args(argv)
    report = gate_report(args.out_root, args.labels)
    for key in ("register_tiered", "pairs_labelled_150", "demand_baseline_runs"):
        print(f"{key}: {'yes' if report[key] else 'no'}")
    print("GATE: PASS" if report["passed"] else "GATE: FAIL")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
