import pandas as pd

from evidence.truecount.metrics import matching_metrics


def test_metrics_exclude_disagreements():
    lab = pd.DataFrame({"is_match": [1, 1, 0, 0, 1], "label_a": [1, 0, 1, 0, 1], "label_b": [1, 0, 1, 0, 0]})
    m = matching_metrics(lab)
    assert m["n_disagreed"] == 1 and m["n_scored"] == 4
    assert m["precision"] == 0.5 and m["recall"] == 0.5


def test_metrics_ignore_unlabelled_rows():
    lab = pd.DataFrame({"is_match": [1, 0], "label_a": [1, None], "label_b": [1, 0]})
    m = matching_metrics(lab)
    assert m["n_scored"] == 1 and m["precision"] == 1.0
