"""Matching accuracy against two-annotator hand labels."""
import pandas as pd


def _binary(values: pd.Series, name: str) -> pd.Series:
    """0/1 labels (bools or 0.0/1.0 too); raise listing any other value."""
    num = pd.to_numeric(values, errors="coerce")
    bad = values[num.isna() | ~num.isin([0, 1])]
    if len(bad):
        raise ValueError(f"{name} must be 0 or 1; found {sorted(set(map(str, bad)))[:5]}")
    return num.astype(int)


def matching_metrics(labelled: pd.DataFrame) -> dict:
    """Precision and recall of is_match against labels both annotators agree on.

    Rows where either label is missing are ignored; rows where the annotators
    disagree are counted in n_disagreed and excluded from scoring.
    """
    df = labelled.dropna(subset=["label_a", "label_b"])
    a = _binary(df["label_a"], "label_a")
    b = _binary(df["label_b"], "label_b")
    agreed = a == b
    n_disagreed = int((~agreed).sum())
    truth = a[agreed]
    pred = df.loc[agreed, "is_match"].astype(int)
    tp = int(((pred == 1) & (truth == 1)).sum())
    fp = int(((pred == 1) & (truth == 0)).sum())
    fn = int(((pred == 0) & (truth == 1)).sum())
    return {
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "n_scored": int(agreed.sum()),
        "n_disagreed": n_disagreed,
    }
