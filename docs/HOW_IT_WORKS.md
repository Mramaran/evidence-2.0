# How EVidence 2.0 works

A walkthrough of the problem, the solution and the code path from raw files to one verdict.
Numbers are from the current `data/processed/` run; line references are to the code on branch
`build/pipeline` (9 Dec 2026). For the method behind each engine, see [methodology.md](methodology.md).

## 1. The problem statement

Techfest IIT Bombay, EV Infra & Green Mobility AI Challenge (with the Ministry of Heavy Industries
and ICAT), **Track 1: EV Infra Map India**. The platform has to:

- map India's public EV chargers,
- compare them with VAHAN EV registrations,
- find underserved areas,
- estimate future charger needs.

Deliverables: unified prototype, national GIS map, methodology document, estimation and
recommendation module, dashboard, demo video and scalability roadmap. Synthetic data must be
labelled and AI use disclosed ([EV_Infra_Hackathon_Info.md](../EV_Infra_Hackathon_Info.md)).

The underlying difficulty (deck p2): charger data is fragmented, definitions differ by source,
nobody knows which chargers work, and a map of dots does not tell an investor **what to build,
where, and how confident to be**.

## 2. The solution

EVidence 2.0 gives every H3 resolution-8 cell (about 0.7 km²) of the Pune pilot (PMC + PCMC) a
**verdict** per charger class (`car`, `low_power`) and year (2026, 2030):

| Verdict | Meaning |
|---|---|
| Build | High need, no listed supply in reach |
| Upgrade | A site in or near the cell can be extended |
| Verify first | Only unverified records are in reach; check them before building |
| Relocate (review) | Supply is barely used and a Build cell is nearby (off under option B) |
| Don't build | Need is low, or already served |
| Not enough evidence | No demand input for the cell |

Each verdict carries reason codes, a confidence level, a stability figure and a conflict flag
when the policy rule and the demand verdict disagree. Missing data is shown as unknown, never as
zero.

## 3. The pipeline

One command, `python -m evidence.pipeline`, turns `data/raw/` into `data/processed/`. The
dashboards (`webapp/` + `web/`, fallback `app/`) only read `data/processed/` and make no network
calls. The orchestration is `run()` in [pipeline.py:454](../evidence/pipeline.py).

```
data/raw  ──verify_manifest──▶ _load_raw
                                  │
     ┌────────────────────────────┼─────────────────────────────┐
     ▼                            ▼                             ▼
 TrueCount (supply)        WattNeed (demand)              Boundaries
 normalise → dedup →       fleet → forecast →             cells, 1 km squares
 tiers → completeness      Monte Carlo kWh → allocate          │
     │                            │                             ▼
     │                            │                       NormCheck (rule)
     └──────────────┬─────────────┘                             │
                    ▼                                           │
             Gap: _verdict_inputs (access, reach) ◀─────────────┘
                    ▼
             Verdict engine: decide → stability → headline
                    ▼
             Site Intelligence (candidates), national layer, metrics.json
```

| Step | What it does | Code |
|---|---|---|
| 0. Provenance | Every raw file must match its sha256 in `data/manifest.csv`, or the run stops | [pipeline.py:459](../evidence/pipeline.py), [provenance.py](../evidence/provenance.py) |
| 1. Load | Reads OCM, OSM and BEE chargers, PMC/PCMC boundaries, VAHAN registrations, population raster, candidate layers | `_load_raw`, [pipeline.py:137](../evidence/pipeline.py) |
| 2. TrueCount | Validates coordinates, matches duplicate pairs, clusters them into sites, assigns tier A–D and `qualified`, estimates completeness by capture-recapture | [pipeline.py:476–500](../evidence/pipeline.py), [evidence/truecount/](../evidence/truecount) |
| 3. NormCheck | Tests the MoP 2024 rule (one station per 1 km × 1 km urban square, advisory) per square and passes the result to cells | [pipeline.py:503–505](../evidence/pipeline.py), [urban_grid.py](../evidence/normcheck/urban_grid.py), [rules.yaml](../config/rules.yaml) |
| 4. WattNeed | Active fleet per year, damped Holt forecast to 2030, 2,000-draw Monte Carlo of daily kWh, spread to cells by population | [pipeline.py:507–531](../evidence/pipeline.py), [evidence/wattneed/](../evidence/wattneed) |
| 5. Gap | Per cell: accessibility (Gaussian two-step floating catchment), supply in reach, unmet kWh, rule result | `_verdict_inputs`, [pipeline.py:305](../evidence/pipeline.py), [accessibility.py](../evidence/gap/accessibility.py) |
| 6. Verdict | Decision table, confidence, conflict flag; stability from rescaled demand draws; headline per cell | [pipeline.py:533–541](../evidence/pipeline.py), [engine.py](../evidence/verdict/engine.py), [stability.py](../evidence/verdict/stability.py) |
| 7. Site Intelligence | Ranks fuel, parking and government sites on six weighted criteria; proposal screener | [evidence/sites/](../evidence/sites) |
| 8. Outputs | Processed tables, `metrics.json`, `assumptions.json`, national layer, HTML brief | [pipeline.py:542–](../evidence/pipeline.py), [brief.py](../evidence/brief.py) |

## 4. The verdict decision table

`_first_pass` in [engine.py:97](../evidence/verdict/engine.py), checked in this order:

1. No demand input, or cell outside coverage → **Not enough evidence**.
2. No qualified supply in reach, unverified supply in reach, need not low → **Verify first**.
3. Need high, access below `access_low` (1.0), no site in the cell → **Build**.
4. Need high or medium with low access and a site in the cell, or expected use busy → **Upgrade**.
5. Otherwise → **Don't build** (`low_need`, `need_served` or `need_below_build_threshold`).
6. Second pass: a Don't build with barely used supply and a Build cell within `relocate_rings`
   becomes **Relocate**. Under option B `relocate_rings` is 0, so this never fires.

**Need** is relative: for each class and year, the 33rd and 67th percentiles of P50 demand over
covered cells set the low and high cut-offs (`need_thresholds`, [engine.py:30](../evidence/verdict/engine.py)).

**Confidence** ([engine.py:155](../evidence/verdict/engine.py)):

- starts from the demand range: P90/P10 above 6 is low, above 3 is medium, otherwise high;
- a Build is capped by register completeness: below 0.5 low, below 0.8 medium ([urban_grid.py:7](../evidence/normcheck/urban_grid.py));
- supply-based verdicts are capped at medium when a site in reach has unknown state or no Tier A site is in reach.

**Conflict flag**: Build where the rule passes, or Don't build where the rule fails.

**Stability**: the share of 200 rescaled demand draws that give the same verdict.

Settings live in [config/defaults.yaml](../config/defaults.yaml) (`verdict:` block).

## 5. Worked example: the demo Build cell

Cell `8860885007fffff`, centre 18.5257, 73.8758, class `car`, year 2026.

**Raw inputs used** (`metrics.json` → `input_files`):

| Input | File |
|---|---|
| Chargers | `raw/ocm/2026-11-25/ocm_india.json`, `raw/osm/2026-11-22/charging_station.geojson` (BEE empty) |
| Boundary | `raw/boundaries/2026-11-22/pmc.geojson` + `pcmc.geojson` |
| Fleet | `raw/vahan/2026-11-22/registrations.csv` |
| Population | `raw/population/2026-11-22/GHS_POP_E2025_GLOBE_R2023A_54009_100_V1_0_R7_C26.tif` |

**Supply (TrueCount).** The pilot register has 54 sites (3 Tier A, 20 Tier B, 31 Tier C; 23
qualified). The nearest site is MobiLane Bluegrass Business Park (Tier B, qualified), 3.35 km
straight line, about 4.4 km with the 1.3 detour factor: outside the 3 km car catchment, and its
charger class is `unknown` in any case. The next sites are Tier C, 3.7–5.3 km away. Capture-recapture
over OCM and OSM estimates 252 sites, so completeness is at most 54 / 252 = **0.214**.

**Rule (NormCheck).** No listed station in its 1 km square: `fail_no_listed_station`.

**Demand (WattNeed).** P10 / P50 / P90 = **81 / 123 / 197 kWh per day** (2030: P50 705 kWh).

**Verdict inputs:** `access` 0.0, `n_qualified_reach` 0, `n_unverified_reach` 0,
`site_in_cell` false, `unreached_kwh` 123.2, `expected_use` NaN (option B).

**Decision:**

| Check | Value | Result |
|---|---|---|
| Need | P50 123 kWh vs high cut-off 22.05 kWh | high |
| Verify first? | no unverified supply in reach | no |
| Build? | high need, access 0 < 1.0, no site | **Build**, `high_need\|no_listed_supply_in_reach` |
| Confidence from range | P90/P10 = 2.42 (< 3) | high |
| Completeness cap | 0.214 < 0.5 | **low** |
| Conflict | Build with a failed rule agrees | none |
| Stability | 200 of 200 draws | **1.0** |

The same verdict, confidence and stability hold for `low_power` and for 2030.

**Reading:** the verdict is robust to demand uncertainty (demand is more than five times the
cut-off), but not to supply gaps: with the open register at most about a fifth complete, an
unlisted charger could be within reach. On stage: *"Build, stable in every draw, low confidence
because the open data lists only about a fifth of Pune's chargers."*

## 6. Current outputs and known weak points

- Verdict counts: Build 915, Verify first 500, Upgrade 25, Don't build 2,532, Relocate 0.
- Expected use is off in the verdicts (option B, [decision 4 Dec](decisions/2026-12-04-expected-use.md)):
  the model gave 123 % city-wide use for cars against a reported 1–5 %.
- Duplicate matching ([decision 2 Dec](decisions/2026-12-02-bare-record-match.md)): precision 0.90,
  recall 0.83, scored on the same labels the rule came from.
- NormCheck hand audit agreement: 18 of 30 squares.
- Forecast backtest (WAPE, lower is better): the damped Holt model beats the naive baseline only
  for e3w (0.376 vs 0.434). It loses for e2w (0.196 vs 0.162) and ecar (0.241 vs 0.193).
- Task 25 parameter review: 61 claims matched, 6 team assumptions, 2 reworded; the teammate
  spot-check of 8 items passed on 3 Dec. On 10 Dec the e-bus and e-goods public shares were cited from the
  saved sources, leaving 4 team assumptions ([TASK25_REVIEW.md](TASK25_REVIEW.md)).
