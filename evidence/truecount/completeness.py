"""Register completeness (two-source capture-recapture) and pair sampling."""
import numpy as np
import pandas as pd


def capture_recapture(n1: int, n2: int, m: int) -> dict:
    """Lincoln-Petersen estimate. Sources are not independent, so this is an upper bound."""
    register_size = n1 + n2 - m
    if m == 0:
        return {"register_size": register_size, "n_est": None, "completeness_upper": None}
    n_est = n1 * n2 / m
    return {
        "register_size": register_size,
        "n_est": n_est,
        "completeness_upper": min(1.0, register_size / n_est),
    }


def register_completeness(sites: pd.DataFrame, source_a: str, source_b: str) -> dict:
    """Capture-recapture over locatable (tier != D) sites; counts sites, not records."""
    loc = sites[sites["tier"] != "D"]
    srcs = loc["sources"].astype(str).str.split("|")
    in_a = srcs.apply(lambda s: source_a in s)
    in_b = srcs.apply(lambda s: source_b in s)
    out = capture_recapture(int(in_a.sum()), int(in_b.sum()), int((in_a & in_b).sum()))
    out["source_a"] = source_a
    out["source_b"] = source_b
    return out


def _spread(df: pd.DataFrame, k: int) -> pd.DataFrame:
    df = df.sort_values("distance_m", kind="stable")
    if k >= len(df):
        return df
    idx = np.unique(np.linspace(0, len(df) - 1, k).round().astype(int))
    return df.iloc[idx]


def sample_pairs(pairs: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    """Half matches, half non-matches, each spread evenly across distance.

    The seed picks which half gets the odd extra row, so the draw is
    deterministic for a seed.
    """
    rng = np.random.default_rng(seed)
    matches = pairs[pairs["is_match"].astype(bool)]
    others = pairs[~pairs["is_match"].astype(bool)]
    k_match = n // 2 + (n % 2 if rng.random() < 0.5 else 0)
    k_other = n - k_match
    out = pd.concat([_spread(matches, k_match), _spread(others, k_other)])
    out = out.sort_values("distance_m", kind="stable").reset_index(drop=True)
    out["label_a"] = np.nan
    out["label_b"] = np.nan
    return out
