"""Matching accuracy against two-annotator hand labels."""
import pandas as pd


def matching_metrics(labelled: pd.DataFrame) -> dict:
    """Precision and recall of is_match against labels both annotators agree on.

    Rows where either label is missing are ignored; rows where the annotators
    disagree are counted in n_disagreed and excluded from scoring.
    """
    df = labelled.dropna(subset=["label_a", "label_b"])
    a = df["label_a"].astype(int)
    b = df["label_b"].astype(int)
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
