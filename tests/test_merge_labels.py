import pandas as pd
import pytest

from scripts.merge_labels import main


def _sheet(path, col, labels, ids=("x1", "x2", "x3")):
    df = pd.DataFrame({"record_id_a": [f"a:{i}" for i in ids], "record_id_b": [f"b:{i}" for i in ids],
                       "distance_m": [1.0, 2.0, 3.0][:len(ids)], "name_a": "n", "name_b": "n", col: labels})
    df.to_csv(path, index=False)
    return path


def test_merge_joins_both_annotators_by_pair(tmp_path):
    a = _sheet(tmp_path / "A.csv", "label_a", [1, 0, 1])
    b = _sheet(tmp_path / "B.csv", "label_b", [0, 0, 1], ids=("x3", "x2", "x1"))   # different row order
    out = tmp_path / "pairs.csv"
    main(["--a", str(a), "--b", str(b), "--out", str(out)])
    m = pd.read_csv(out).set_index("record_id_a")
    assert list(m.columns[:2]) == ["record_id_b", "distance_m"]
    assert m.loc["a:x1", ["label_a", "label_b"]].tolist() == [1, 1]
    assert m.loc["a:x3", ["label_a", "label_b"]].tolist() == [1, 0]


def test_merge_refuses_mismatched_pairs_and_bad_labels(tmp_path):
    a = _sheet(tmp_path / "A.csv", "label_a", [1, 0, 1])
    b = _sheet(tmp_path / "B.csv", "label_b", [1, 0, 1], ids=("x1", "x2", "x9"))
    with pytest.raises(ValueError, match="same pairs"):
        main(["--a", str(a), "--b", str(b), "--out", str(tmp_path / "o.csv")])
    b2 = _sheet(tmp_path / "B2.csv", "label_b", [1, 2, 1])
    with pytest.raises(ValueError, match="0 or 1"):
        main(["--a", str(a), "--b", str(b2), "--out", str(tmp_path / "o.csv")])
    swapped = _sheet(tmp_path / "S.csv", "label_a", [1, 0, 1])
    with pytest.raises(ValueError, match="label_b"):
        main(["--a", str(a), "--b", str(swapped), "--out", str(tmp_path / "o.csv")])
