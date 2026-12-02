# 2 Dec 2026: match records that carry neither a name nor a known operator

**Setting:** `truecount.match_bare_records: true` in `config/defaults.yaml` (set `false` to restore the old rule).
**Code:** `evidence/truecount/dedup.py` (`candidate_pairs` adds `bare`, `match_pairs` uses it).

## The rule

Two records within `dedup_distance_m` (100 m) were a match only with evidence: similar name (score ≥ 80),
the same operator, or 25 m or closer. Now a pair also matches when **one record has no name and no known
operator** (blank, or Open Charge Map's literal "(Unknown Operator)"). Such a record carries nothing that
contradicts the match, and most OpenStreetMap charging points have no name (1 of 30 in PMC + PCMC).
A record with a known operator is never bare, so two named operators at one mall stay separate sites.

## Why, and the caveat to state whenever accuracy is quoted

The rule came from looking at the misses in the 2 Dec hand labels (300 pairs, two annotators,
275 agreed). **The same labels then score it**, so the "after" numbers are in-sample, not an independent
test. The gain is small: 5 more true matches across India and 0 more false matches.

| Agreed pairs | Precision before → after | Recall before → after |
|---|---|---|
| India, 275 | 0.89 → 0.90 | 0.79 → 0.83 |
| Pune, 33 (13 true pairs) | 0.83 → 0.86 | 0.38 → 0.46 |

Pune recall rests on 13 true pairs (6 of 13 found): treat it as a rough figure.
A fresh labelled sample would give an independent number.

## Effect on outputs (pipeline re-run 2 Dec)

- India candidate pairs matched: 323 → 381 (58 added by this rule, median 55 m apart).
  No bare record links two partners with different known operators.
- Pune: 54 sites, tiers and every verdict unchanged.
- Open-data stations by state: 2,373 → 2,337. Delhi 157 → 138, Kerala 693 → 685,
  Karnataka 432 → 429, Tamil Nadu 293 → 290, Uttar Pradesh 55 → 52. Maharashtra unchanged.

## Related fix: "(Unknown Operator)" is not a shared operator

Before, two records that both said "(Unknown Operator)" counted as the same operator. Now
`same_operator` ignores it. On the 2 Dec data this flips 22 candidate pairs; the 11 within 100 m are all
within 25 m and still match on distance, so no match, site, verdict or metric changed.

## Not fixed by this rule (for the 4 Dec meeting)

All 7 remaining Pune misses are different operators at one premises (Westend Mall; the MG Motor and
Garve Hyundai showrooms; Nanded City); for one Westend Mall record the operator is known only from its
OSM `brand` tag, which the normaliser does not read. 5 of the 7 are also more than 100 m apart.
The labelling instructions called the same mall or building "same site", but a site's capacity is the
largest single record's, not a sum (`truecount/tiers.py`, `_capacity`), so merging different operators would
undercount supply: the matcher keeps them apart on purpose. The showroom labels also contradict each other:
each showroom is labelled the same site as one OSM record, yet the two showrooms are labelled different sites.
Decide whether to report the metric as it is, with this explanation, or to relabel such pairs as
"same premises, different installation".
