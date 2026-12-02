import numpy as np
import pandas as pd

from evidence.geo import haversine_km
from evidence.truecount.dedup import candidate_pairs, cluster_sites, match_pairs
from evidence.truecount.normalise import validate_coords


def test_alpha_duplicates_merge(tiny_records, tiny_boundary, settings):
    r = validate_coords(tiny_records, tiny_boundary)
    pairs = match_pairs(candidate_pairs(r, 500), settings)
    sid = cluster_sites(r, pairs[pairs["is_match"]])
    assert sid["ocm:1"] == sid["osm:1"]
    assert sid["osm:2"] != sid["ocm:1"]
    assert sid.notna().all() and len(sid) == len(r)


def test_bad_coordinates_never_pair(tiny_records, tiny_boundary):
    pairs = candidate_pairs(validate_coords(tiny_records, tiny_boundary), 10_000_000)
    ids = set(pairs["record_id_a"]) | set(pairs["record_id_b"])
    assert "ocm:2" not in ids and "ocm:3" not in ids


def test_clusters_are_transitive():
    recs = pd.DataFrame({"record_id": ["a", "b", "c"]})
    m = pd.DataFrame({"record_id_a": ["a", "b"], "record_id_b": ["b", "c"]})
    sid = cluster_sites(recs, m)
    assert sid["a"] == sid["b"] == sid["c"]


def _random_records(n, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "record_id": [f"x:{i}" for i in range(n)],
        "name": ["Site"] * n,
        "operator": [""] * n,
        "lat": 18.5 + rng.uniform(0, 0.05, n),
        "lon": 73.8 + rng.uniform(0, 0.05, n),
        "coord_issue": "none",
    })


def _brute(r, max_d):
    out = set()
    for i in range(len(r)):
        for j in range(i + 1, len(r)):
            d = haversine_km(r.lat[i], r.lon[i], r.lat[j], r.lon[j]) * 1000
            if d <= max_d:
                out.add(tuple(sorted((r.record_id[i], r.record_id[j]))))
    return out


def test_blocking_matches_brute_force():
    r = _random_records(120)
    for max_d in (100, 500, 3000):
        got = candidate_pairs(r, max_d)
        keys = list(zip(got["record_id_a"], got["record_id_b"]))
        assert len(keys) == len(set(keys))
        assert all(a < b for a, b in keys)
        assert set(keys) == _brute(r, max_d)
        assert (got["distance_m"] <= max_d).all()


def test_huge_distance_is_finite_and_complete():
    r = _random_records(15, seed=1)
    assert len(candidate_pairs(r, 10_000_000)) == 15 * 14 // 2


def test_match_rule_and_same_operator():
    r = pd.DataFrame({
        "record_id": ["a", "b", "c", "d", "e"],
        "name": ["Zeta Power", "Zeta Power", "Qqq", "", "Other"],
        "operator": ["OpX", " opx ", "", "", "OpX"],
        "lat": [18.5, 18.5 + 0.0004, 18.5 + 0.0008, 18.5 + 0.0000, 18.5 + 0.0007],
        "lon": [73.8] * 5,
        "coord_issue": "none",
    })
    settings = {"truecount": {"dedup_distance_m": 100, "sure_match_distance_m": 25,
                              "name_similarity_min": 80}}
    p = candidate_pairs(r, 500)
    assert p.loc[(p.record_id_a == "a") & (p.record_id_b == "d"), "name_score"].iloc[0] == 0
    ab = p[(p.record_id_a == "a") & (p.record_id_b == "b")].iloc[0]
    assert ab["same_operator"] and ab["name_score"] == 100
    assert not p.loc[(p.record_id_a == "a") & (p.record_id_b == "c"), "same_operator"].iloc[0]
    m = match_pairs(p, settings).set_index(["record_id_a", "record_id_b"])["is_match"]
    assert m[("a", "b")]            # ~44 m, same name
    assert m[("a", "d")]            # 0 m, sure match despite empty name
    assert not m[("a", "c")]        # ~89 m, different name, no operator
    assert m[("a", "e")]            # ~78 m, same operator


def test_distance_cap_overrides_name():
    r = pd.DataFrame({
        "record_id": ["a", "b"], "name": ["Same", "Same"], "operator": ["", ""],
        "lat": [18.5, 18.5 + 0.002], "lon": [73.8, 73.8], "coord_issue": "none",
    })
    settings = {"truecount": {"dedup_distance_m": 100, "sure_match_distance_m": 25,
                              "name_similarity_min": 80}}
    m = match_pairs(candidate_pairs(r, 500), settings)
    assert not m["is_match"].any()


def _bare_rule_records():
    # a: named site; b: no name, no operator, ~67 m; c: no name, "(Unknown Operator)", ~67 m the other way;
    # d: no name but a known operator that differs from a's, ~67 m; e: bare but ~133 m away.
    return pd.DataFrame({
        "record_id": ["a", "b", "c", "d", "e"],
        "name": ["Hotel Alpha", "", " ", "", ""],
        "operator": ["OpX", "", "(Unknown Operator)", "OpY", ""],
        "lat": [18.5, 18.5 + 0.0006, 18.5 - 0.0006, 18.5, 18.5 + 0.0012],
        "lon": [73.8, 73.8, 73.8, 73.8 + 0.000635, 73.8],
        "coord_issue": "none",
    })


def test_bare_flag_marks_pairs_with_a_record_lacking_name_and_operator():
    p = candidate_pairs(_bare_rule_records(), 500).set_index(["record_id_a", "record_id_b"])["bare"]
    assert p[("a", "b")] and p[("a", "c")] and p[("a", "e")]
    assert not p[("a", "d")]                 # d has an operator, so a known name/operator exists on both sides


def test_bare_record_rule_matches_only_when_switched_on_and_within_distance():
    p = candidate_pairs(_bare_rule_records(), 500)
    base = {"dedup_distance_m": 100, "sure_match_distance_m": 25, "name_similarity_min": 80}
    off = match_pairs(p, {"truecount": base}).set_index(["record_id_a", "record_id_b"])["is_match"]
    on = match_pairs(p, {"truecount": {**base, "match_bare_records": True}}).set_index(
        ["record_id_a", "record_id_b"])["is_match"]
    assert not off[("a", "b")] and not off[("a", "c")]     # rule absent from settings: old behaviour
    assert on[("a", "b")] and on[("a", "c")]               # nothing on the bare side contradicts the match
    assert not on[("a", "d")]                              # a different known operator is not bare
    assert not on[("a", "e")]                              # still capped by dedup_distance_m


def test_unknown_operator_is_never_a_shared_operator():
    # Two named sites ~67 m apart whose only common field is OCM's "(Unknown Operator)".
    r = pd.DataFrame({
        "record_id": ["a", "b"], "name": ["Hotel Alpha", "Mall Beta"],
        "operator": ["(Unknown Operator)", " (unknown operator) "],
        "lat": [18.5, 18.5 + 0.0006], "lon": [73.8, 73.8], "coord_issue": "none",
    })
    p = candidate_pairs(r, 500)
    assert not p["same_operator"].iloc[0]
    settings = {"truecount": {"dedup_distance_m": 100, "sure_match_distance_m": 25,
                              "name_similarity_min": 80, "match_bare_records": True}}
    assert not match_pairs(p, settings)["is_match"].iloc[0]


def test_cluster_ids_deterministic_and_singletons():
    recs = pd.DataFrame({"record_id": ["a", "b", "c"]})
    m = pd.DataFrame({"record_id_a": ["a"], "record_id_b": ["b"]})
    s1 = cluster_sites(recs, m)
    s2 = cluster_sites(recs.iloc[::-1].reset_index(drop=True), m)
    assert s1.name == "site_id"
    assert s1["a"] == s1["b"] != s1["c"]
    assert (s1.loc[["a", "b", "c"]] == s2.loc[["a", "b", "c"]]).all()
    assert s1["a"].startswith("S") and len(s1["a"]) == 11
