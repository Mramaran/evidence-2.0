# EVidence 2.0: methodology

**Team:** Ember Syndicate (`TM-C0B2FA01FB4`), Track 1: EV Infra Map India
**Status:** DRAFT, 8 Dec 2026. Every number below is from the pipeline run of 8 Dec 2026: the data of 3 Dec, with the
NormCheck audit loaded (section 9) and option B for expected use (section 6, team decision 8 Dec, GitHub issue #5)
(`data/processed/metrics.json` and the processed tables), unless a different source is named. Re-check all numbers
against the frozen build (12 Dec) before submission.

---

## 1. What the system answers

EVidence gives each area of the pilot city a **verdict** for public EV charging: Build, Upgrade, Verify first,
Relocate (review), Don't build, or Not enough evidence. A planner sees where a charger is needed, and also where a new
one would probably sit unused. The same lookup screens a proposed site (for example, a PM E-DRIVE proposal) before money
is committed.

The pilot is **Pune: Pune Municipal Corporation (PMC) and Pimpri-Chinchwad Municipal Corporation (PCMC)**. A national
layer gives the all-India view at state level, and Maharashtra at district level.

The system has four engines, in the order data flows through them:

| Engine | Question | Output |
|---|---|---|
| TrueCount | Which chargers exist, and how sure are we? | De-duplicated supply register with evidence tiers |
| WattNeed | How much public charging is needed, now and in 2030? | Daily energy per cell, with P10 / P50 / P90 |
| Gap and NormCheck | Who can reach a charger, and is the national density rule met? | Accessibility score per cell, rule result per 1 km square |
| Verdict engine and Site Intelligence | What should happen in each cell, and where exactly? | Verdict per cell, class and year; ranked candidate sites |

What the system does **not** claim: that a specific charger is working, broken or unused. A verdict describes a cell,
never a named station. Modelled numbers are always labelled as modelled.

## 2. Geography and keys

- **Analysis cell:** H3 hexagon, resolution 8 (about 0.7 km²). The pilot area has **993 cells**.
- **Rule grid:** a true 1 km × 1 km square grid (UTM zone 43N, EPSG:32643), because the rule is written for 1 km
  squares. The pilot area has **816 squares**. Each hexagon takes the result of the square containing its centre.
- **Distance:** straight-line (haversine) distance × a detour factor of 1.3. Road-network distance was not built.
- **Years:** 2026 (current fleet) and 2030 (forecast; the rule's target year).
- **Charger classes:** low power (e-2W and e-3W, up to 12 kW) and car. A heavy class (bus, goods) was planned as a
  stretch goal and is not in the verdicts.
- **Connector by vehicle type** (information only; `config/connectors.yaml`, shown on the Evidence page). From the
  BIS standards in MoP EVCI Guidelines 2024, Annexure I (PDF p.14), and PM E-DRIVE Operational Guidelines 2025,
  Table 1 (PDF pp.4–5):

  | Vehicles | Charger | Connector standard | Common name | Power |
  |---|---|---|---|---|
  | e-2W, e-3W, e-4W (M1) | Light EV AC (Power Level 1) | IS-17017-2-7, IS-60309, IS-17017-2-2 | LECCS, industrial socket, Type 2 | AC up to 7 kW |
  | e-2W, e-3W | Light EV DC (Power Level 1) | IS-17017-2-6 | LEVDC | DC up to 12 kW |
  | e-2W, e-3W | Light EV AC/DC combo (Power Level 1) | IS-17017-2-7 | LECCS | AC up to 7 kW or DC up to 12 kW |
  | e-3W, e-4W (M1) | Parkbay AC (Power Level 2) | IS-17017-2-2 | Type 2 | AC 11 or 22 kW |
  | e-4W, e-bus, e-truck | DC (Power Level 3) | IS-17017-2-3 | CCS-II | DC 50–250 kW; bus and truck guns at least 120 kW |
  | e-bus, e-truck (M3) | DC high power (Power Level 4) | IS-17017-2-3 | CCS-II | DC 250–500 kW |
  | not tied to a vehicle | Pantograph or induction | none listed (CEA and BIS rules apply) | | not given (MoP Clause 5(6)) |

  "Type 2" and "industrial socket" are our reading of the IEC parts those IS numbers adopt; the PDFs print only the
  IS numbers. The TrueCount classifier (section 4) also accepts CHAdeMO and GB/T as car connectors, which are not in
  the notified list, because open-data listings still report them.

## 3. Data and provenance

Every source file is kept unchanged as a dated snapshot under `data/raw/` and registered in `data/manifest.csv` with
its source name, URL, retrieval date, licence and SHA-256 hash (**80 registered files**). The pipeline stops if a file
is missing or its hash differs. No record in the pilot is synthetic (`n_synthetic_records = 0`).

| Layer | Source (retrieved) | Licence |
|---|---|---|
| Charger listings | Open Charge Map, India export (25 Nov 2026) | CC BY 4.0, Open Charge Map Contributors (48 records CC0 by data-sharing agreement) |
| Chargers, fuel stations, parking, government premises, roads, substations | OpenStreetMap via Geofabrik (22 Nov 2026) | ODbL 1.0, © OpenStreetMap contributors |
| Official charger list | BEE, "EV Public Charging Stations Data till 26th October 2025" (PDF, 1,159 pages; obtained 10 Dec 2026). EV Yatra itself did not load | Used only for the Maharashtra district layer (station counts by coordinates). Not yet in the Pune supply register, so no record reaches Tier A through an official source |
| EV registrations, Pune | VAHAN4 dashboard, RTO MH12 (Pune) and MH14 (Pimpri-Chinchwad), monthly by segment, Jan 2019 – Oct 2026 (22 Nov 2026) | No licence text; analytics.parivahan.gov.in copyright policy allows accurate reproduction with source acknowledged |
| EV registrations, states | VAHAN4 state totals (22 Nov 2026) | As above |
| EV registrations, Maharashtra RTOs | VAHAN4 dashboard, each of the 61 Maharashtra offices, Fuel by Vehicle Category, Till Today, ELECTRIC(BOV) + PURE EV, read from the on-page table (10 Dec 2026). The CAPTCHA-gated RTO-wise public report timed out on 25 Nov | As for Pune |
| Official station counts by state | PIB release annexure (2025), counts as of 1 Aug 2025, transcribed | Government of India publication, source acknowledged |
| Population | GHSL GHS-POP R2023A, epoch 2025, 100 m grid (22 Nov 2026) | CC BY 4.0, © European Union; Pesaresi et al. |
| PMC and PCMC boundaries | DataMeet Municipal Spatial Data, electoral wards (22 Nov 2026) | CC BY-SA 2.5 IN, DataMeet Pune chapter |
| State and district boundaries | geoBoundaries (22 Nov 2026) | ADM1: CC BY 2.5 IN (DataMeet/ECI); districts: ODbL 1.0; credit Runfola et al. 2020 |
| Policy text | MoP EVCI Guidelines 2024; PM E-DRIVE Gazette and Operational Guidelines 2025; Lok Sabha SQ 227 (2026) | Government publications, source acknowledged |
| Demand-parameter citations | 21 reports and pages (NITI Aayog handbook, Census 2011, ICCT, TERI, WRI, CEEW, PIB, Lok Sabha) in `data/raw/citations/2026-11-26/` | Government publications or publisher copyright; kept unchanged for citation checking |

Four news articles are kept only to check the figures quoted from them. They are not redistributed.

## 4. TrueCount: the supply register

**Method.**

1. **Normalise** every record from Open Charge Map and OpenStreetMap to one shape (site, operator, power, connectors,
   state, coordinates, source IDs). Coordinates are validated: inside India, inside the stated area, not a
   placeholder value.
2. **Find duplicates** with deterministic rules. Two records within 100 m are the same site when they have similar
   names (fuzzy score ≥ 80), the same operator, are 25 m or closer, or one of them has neither a name nor a known
   operator (added 2 Dec; see the caveat under the results).
3. **Merge** each group into one site. A site's capacity is the largest capacity any one record reports, never a sum
   across sources.
4. **Tier** each site:
   - **A:** the same site appears in two independent sources (Open Charge Map and OpenStreetMap agree).
   - **B:** one source, valid coordinates, a name or operator, updated within the last 730 days.
   - **C:** one source and stale (no update in 730 days), or with neither a name nor an operator.
   - **D:** cannot be located.

   Tier A and B are **qualified supply**. Planned, sanctioned or under-construction sites never count as supply.
5. **Charger class:** car if it has a car connector (Type 2, CCS2, CHAdeMO, GB/T) or power above 12 kW, low power if
   12 kW or less (PM E-DRIVE Operational Guidelines 2025, Table 1; MoP EVCI Guidelines 2024, Annexure I). Otherwise
   **unknown**: it counts for the rule check (a station is listed there) but not for class-specific accessibility.
6. **Completeness:** a two-source capture–recapture (Lincoln–Petersen) estimate over locatable sites. The two sources
   are not independent, so this is an **upper bound**.

**Results (pilot area).**

| Measure | Value |
|---|---|
| Sites in the register | 54 (51 from one source, 3 from both) |
| By tier | A 3 (5.6%), B 20 (37.0%), C 31 (57.4%), D 0 |
| Qualified supply | 23 sites |
| By class | car 20, low power 1, unknown 33 |
| Operational state | reported operational 21, unknown 33 |
| Coordinate validity | 100% |
| Median record age | 892.5 days (run of 10 Dec) |
| Completeness (upper bound) | **21%**: about 252 sites estimated, 54 listed |

An empty cell therefore means "no listed charger", never "no charger". The completeness figure caps the confidence of
every Build verdict and every rule Fail.

**Duplicate-matching accuracy.** Two team members independently labelled the same 300 candidate pairs (300 of 300
each). They agreed on 275 pairs (Cohen's κ 0.83). Scored on the 275 agreed pairs:

| Scope | Pairs | Precision | Recall |
|---|---|---|---|
| India | 275 | 0.90 | 0.83 |
| Pune | 33 (13 true matches) | 0.86 | 0.46 |

Two limitations apply whenever these numbers are quoted:
- **In-sample.** The bare-record rule (step 2) was added after looking at the misses in these labels, and the same
  labels score it. The gain was 5 more true matches and 0 more false matches across India. A fresh labelled sample
  would give an independent number (`docs/decisions/2026-12-02-bare-record-match.md`).
- **Different definitions of "same site".** The labelling guide counted the same mall or building as the same site.
  The matcher keeps different operators at one premises apart on purpose, because capacity is taken from the largest
  record, not summed. 7 of the 8 Pune misses are this case, so Pune recall understates how well the matcher does what
  it is designed to do. *(Team decision 4 Dec: report as is, or relabel those pairs. Fill in.)*

## 5. WattNeed: demand

**Method.**

- **Segments:** e-2W, e-3W, e-car, e-bus, e-goods (from VAHAN, MH12 + MH14). The verdicts use low power (e-2W + e-3W)
  and car.
- **Active fleet:** every month's registrations since Jan 2019, each surviving at (1 − scrappage rate)^age in years.
- **Daily public-charging energy:**
  `kWh/day = active fleet × km/day × kWh/km × public-charging share × pilot-area share ÷ charging efficiency`
- **Parameters:** each is a triangular range (low / mode / high) with a cited source, in `config/parameters.yaml`.
  14 of the 18 are fully cited. 4 are team assumptions because no source was found, and are listed on the Evidence
  page (section 14).
- **Uncertainty:** 2,000 Monte Carlo draws (seed 20261121) give P10 / P50 / P90.
- **Forecast to 2030:** a damped Holt trend per segment on monthly registrations, tested on the last 6 months held back
  and compared with a naive forecast (the last training month repeated). Error is WAPE (weighted absolute percentage
  error).
- **Spreading to cells:** pilot-area demand is distributed to cells in proportion to GHSL 2025 population. RTO areas
  are larger than PMC + PCMC, so the pilot-area share is itself a parameter (low edge 51.5% from Census 2011; mode and
  high are team assumptions). Both are labelled assumptions.

**Citation check (Task 25).** All 71 quoted evidence entries were checked against their stated page by a script
(`scripts/check_task25_evidence.py`: 71 of 71 OK), the demand parameters were re-read blind by separate agents that
never saw the draft values, and a team member spot-checked 8 items against the PDFs. No number was wrong; two source
descriptions were corrected. The national urban-grid rule text was confirmed against the official PDF and marked
verified (`docs/TASK25_REVIEW.md`).

**Results.**

Forecast backtest (6-month holdout, 88 training months):

| Segment | Model WAPE | Naive WAPE | Better |
|---|---|---|---|
| e-2W | 0.196 | 0.162 | naive |
| e-3W | 0.376 | 0.434 | model |
| e-car | 0.241 | 0.193 | naive |

The trend model beats the naive forecast for e-3W only. For e-2W and cars, recent months are better predicted by
repeating the last month. The 2030 figures are therefore trend extrapolations with large uncertainty, and are shown as
such.

Inputs that move demand most (absolute Spearman correlation with segment energy across the Monte Carlo draws):

1. e-3W public-charging share: 0.73
2. e-2W public-charging share: 0.69
3. e-car km per day: 0.65

The two most influential inputs are both team assumptions at their edges (only the mode is cited). This is the main
weakness of the demand estimate.

## 6. Expected use (reported as a finding, not used in the verdicts)

**Method.** For each cell and class:
`expected use = reachable demand (kWh/day, P50) ÷ reachable deliverable capacity (kW × 18 h × 0.9 availability)`,
shown as a band (very low < 2%, low < 5%, moderate < 15%, high above) and always labelled "modelled estimate".
For a Build cell, the engine also estimates the use of one new standard charger (7.4 kW low power, MoP EVCI Guidelines
2024 Clause 12(1); 50 kW car, PM E-DRIVE Operational Guidelines 2025 Table 1).

**External check.** The city-wide figure (total demand ÷ total capacity, 2026) is compared with the reported range
of 1–5% utilisation (industry estimates, 2026: Rubix Data Sciences via Autocar Professional, 1 Sep 2026; SBI 1–3%;
S&P Global about 5%; news only). Parameters were **not** tuned to reach it.

| Class | City-wide expected use 2026 | Public-charging share that 1–5% would imply |
|---|---|---|
| Car | 123% | 0.12–0.59% |
| Low power | 23,987% | 0.0006–0.003% |

Both are far above the range. The city-wide figure divides **all** modelled public demand by the capacity of the
**listed** chargers, so it also counts demand with no listed charger in reach; and the register lists at most 21% of
sites (section 4), probably fewer (the hand audit in section 9 found unlisted chargers in 12 of 30 squares). The figure
therefore measures the gap in the register at least as much as charger utilisation, and it cannot be calibrated without
operator session data.

**Decision (8 Dec, GitHub issue #5): option B, the fallback in spec section 13.** Expected use is reported here and on
the Evidence page as a finding, and is **not** used in the verdicts: `features.expected_use: false` and
`verdict.relocate_rings: 0` in `config/defaults.yaml`. Parameters were not changed. What changed in the outputs: 166
Upgrade verdicts that rested only on expected use became Don't build (111 of them were 2030 demand against today's
supply); every Build and Verify-first verdict is unchanged; no Relocate verdict existed before or after. The feature
stays in the code and its tests, and switches back on with those two lines once operator utilisation data exist.

## 7. Gap: accessibility and equity

**Method.** A Gaussian two-step floating catchment (2SFCA) score per cell and class:

- Step 1: each site's supply-to-demand ratio, `R_j = S_j ÷ Σ_k D_k · G(d_kj)`, where `S_j` is the site's deliverable
  energy (capacity × 18 h × 0.9) and `D_k` the demand of cell k.
- Step 2: each cell's accessibility, `A_i = Σ_j R_j · G(d_ij)`.
- `G` is a Gaussian distance decay that falls to 0 at the catchment distance: 1.5 km for low power, 3 km for car.

The equity indicator is the **Gini coefficient** of accessibility across cells, weighted by demand (0 = equal access).

**Results.** Gini is **0.993** for low power and **0.976** for cars (2026; 2030 is the same to three decimals).
Access is almost entirely concentrated: most cells have no listed charger within reach. Given the 21% completeness, part
of this concentration reflects missing listings rather than missing chargers.

## 8. NormCheck: rule check

**Rule.** MoP EVCI Guidelines 2024, Clause 11(1)(a): "By FY 2030, there will be at least one charging station within
a 1 km x 1 km grid in urban areas as notified by respective state governments." The clause is introduced as
guidance that "may be adopted", so the result is advisory, not a finding against any operator. The wording was
confirmed against PDF page 7 and the rule is marked verified.

**Method.** For each 1 km square: **Pass** if it holds at least one qualified station; **Unknown** if it holds only
Tier C/D records; **Fail: no listed station** if it holds no records, with confidence capped by register completeness.
It is never worded as "no charger exists".

**Results.**

| Result | Squares |
|---|---|
| Pass | 19 |
| Unknown | 19 |
| Fail: no listed station | 778 |

All 778 Fail squares and all 19 Unknown squares have low confidence, because the register is at most 21% complete.

## 9. NormCheck hand audit

**Method.** 30 squares drawn at random (seed recorded in `scripts/make_normcheck_sheet.py`), inspected by team
members against Google Maps listings, reviews and satellite imagery, without seeing the system's result (GitHub issue
#4, `data/labels/normcheck_audit.csv`, done 8 Dec).

**Result.** **Agreement 60%: 18 of 30 squares.** Every sampled square was "No listed station" in the rule check (as
expected: 778 of the 816 squares are). The auditors found no station in 18 of them and an apparently operating public
charger in 12 (Bolt.Earth, ChargeZone, Jio-bp pulse, Ather Grid, Kazam and others). None of those 12 chargers is in our
register (`n_listed` = 0 in every one).

**What it means.** The disagreements are all in one direction and all come from the register, not the rule logic: the
rule check correctly reports "no **listed** station", but in about 40% of such squares a station exists that open data
does not list (12 of 30; 95% interval about 25–58%). This is an independent check of the completeness estimate in
section 4 (at most 21% listed) and the reason the result is worded "No listed station", never "no station".

**Limits.** 30 squares; one round of auditing with no second annotator; no "Pass" or "Unknown" square was drawn, so the
audit says nothing about wrong passes; Google Maps listings are themselves unverified (no site visit).

## 10. Verdict engine

**Decision table**, applied per cell, class and year, in this order:

| # | Verdict | Condition |
|---|---|---|
| 1 | Not enough evidence | No demand inputs for the cell |
| 2 | Verify first | No qualified supply in reach, unverified records in reach, need not low |
| 3 | Build | High need, low accessibility (below 1.0), no listed site of any class in the cell |
| 4 | Upgrade | Need high or medium, low accessibility, a listed site in the cell that could be extended (the expected-use route is off in this build, section 6) |
| 5 | Relocate (review) | Would be Don't build with very low expected use, and a cell within 2 rings has a Build verdict (second pass). **Off in this build** (section 6) |
| 6 | Don't build | Everything else: low need, or need already served |

"Need" is high or low relative to the city: a cell's P50 demand at or above the 67th percentile of covered cells with
demand is high, below the 33rd is low, and anything between is medium.

Every verdict carries reason codes and their numbers, a confidence (from the P10–P90 spread and the tiers of nearby
supply, capped by completeness), a stability (the share of 200 Monte Carlo draws that give the same verdict), and a
conflict flag where the rule result and the demand verdict disagree. The headline verdict for a cell is the most
action-demanding of its classes.

**Results.**

| Verdicts (cell × class × year) | Count |
|---|---|
| Build | 915 |
| Upgrade | 25 |
| Verify first | 500 |
| Don't build | 2,532 |
| Relocate (review) | 0 |
| Not enough evidence | 0 |

Headline verdict per cell, 2026 (993 cells): Build 267, Upgrade 10, Verify first 127, Don't build 589. In 2030: Build
271, Upgrade 11, Verify first 122, Don't build 589.

Relocate is switched off (section 6). Before the switch it also never fired: the few cells with very low expected use had no Build cell within 2 rings.

- **Stability:** on average, a verdict holds in **95%** of Monte Carlo draws (0.946).
- **Confidence** (all 3,972 verdicts): high 2,982, medium 75, low 915.
- **Conflicts (2026):** 1,239 cell-class verdicts where the rule requires a station but demand does not justify one;
  6 where the rule is met but demand is unmet.
- **Threshold sensitivity:** share of verdicts that stay the same when each cut-off moves one step (10%) up / down:

| Cut-off | Kept (up) | Kept (down) |
|---|---|---|
| High-need quantile | 95.4% | 95.4% |
| Low-need quantile | 99.7% | 99.6% |
| Low-accessibility threshold | 99.97% | 100% |
| Expected-use band "very low" | 100% | 100% |
| Expected-use band "moderate" | 99.8% | 99.8% |

The high-need cut-off is the setting that matters: about 1 verdict in 20 changes when it moves one step.

## 11. Site Intelligence: ranked sites

**Method.** In Build and Upgrade cells, candidate sites are fuel stations, public parking and government premises from
OpenStreetMap, in or next to the cell. Each is scored on six criteria scaled 0–1, with weights: unmet demand 0.30,
coverage gap 0.20, road access 0.15, policy priority 0.15, deployment readiness 0.10, cost/risk 0.10 (subtracted). A
missing criterion is shown as missing and never scored as zero. Each site also gets an indicative configuration (ports
and kW) sized to a 15% target use.

**Results.** 5,138 candidate rows across classes and years. **Rank stability: 0.70**: when any one weight changes by
±20%, at least 7 of the top 10 sites stay in the top 10.

**Proposal screener.** A user gives a location, a site category and a charger class, and gets that cell's verdict,
expected-use band and rule result, plus the PM E-DRIVE category note. The note is information, not an eligibility
decision.

## 12. National layer

- **State shading:** cumulative EV registrations (VAHAN, 22 Nov 2026) per public charging station (official counts as
  of 1 Aug 2025), for 36 states and UTs. A screening indicator only; not used for sizing.
- **Charger points:** 2,341 open-data listings, coordinate-checked and de-duplicated but not tiered, labelled
  "open-data listings, not a census".
- **Maharashtra districts (36):** official public charging stations, open-data stations, and registered EVs per
  district. Official stations: the BEE list (26 Oct 2025), one row per charger; rows are collapsed to distinct
  locations (`scripts/prepare_bee.py`) and placed in districts by coordinates, like the open-data count. Maharashtra
  gives 4,135 locations against the official 4,155 (PIB, 1 Aug 2025). EVs: VAHAN, all years to 10 Dec 2026,
  ELECTRIC(BOV) + PURE EV, per office; offices are assigned to districts in `config/mh_rto_district.csv` (all 61
  map except the Transport Commissioner office, MH99, 0 EVs). The 61 offices sum to 12,79,578 EVs, 2% above the
  state total saved on 22 Nov (12,53,934). EVs per station use the official count. 16 districts have no open-data
  station at all (also none in a live OpenStreetMap pull on 10 Dec), yet 7 to 57 official stations each.

The gap between the two counts is shown, not hidden: **29,277** stations in the official state counts against
**2,337** open-data stations across the same states. This is the national version of the TrueCount argument.

## 13. Limitations

- **The register is incomplete.** At most 21% of Pune's chargers are listed in open data, and the official BEE list was
  not obtained. Every Build verdict and rule Fail carries this caveat in its confidence.
- **No field verification.** No charger was visited. Operational state is "reported operational" or "unknown".
- **Demand rests on a few uncertain inputs.** The public-charging shares are the most influential inputs and are team
  assumptions at their edges. 4 of 18 parameters are team assumptions (section 14).
- **The forecast is weak.** The trend model beats a naive forecast for e-3W only.
- **Duplicate-matching accuracy is in-sample**, and Pune recall rests on 13 true pairs.
- **Distances are straight-line × 1.3**, not road-network distances.
- **Demand is spread by population only.** Commercial activity, workplaces and through-traffic are not modelled.
- **Heavy vehicles (bus, goods) are not in the verdicts.**
- **Expected use has no ground truth** and is far above the reported industry range, so it is reported but not used in the verdicts (section 6).
- **"No listed station" is often wrong on the ground:** in the hand audit, 12 of 30 such squares had a public charger that open data does not list (section 9).

## 14. Team-set parameter ranges

These are listed on the Evidence page as well. The "cited" part is the mode where one exists.

| Parameter | Range (low / mode / high) | What is cited |
|---|---|---|
| e-2W public-charging share | 0.05 / 0.10 / 0.20 | Mode: NITI handbook 2021 p.40 (10%). Edges: mode × 0.5 and × 2 |
| e-3W public-charging share | 0.10 / 0.20 / 0.40 | Mode: NITI handbook 2021 p.41 (20%). Edges: mode × 0.5 and × 2 |
| Annual scrappage rate | 0.02 / 0.04 / 0.06 | None found; only vehicle lifetimes are published |
| Pilot-area share of RTO demand | 0.515 / 0.70 / 0.90 | Low: Census 2011 (PMC + PCMC share of Pune district) |

## 15. Reproducing the results

```bash
python -m pytest -q
python scripts/check_task25_evidence.py
python -m evidence.pipeline
python -m webapp            # web dashboard at http://127.0.0.1:8000 (fallback: streamlit run app/Home.py)
```

The pipeline reads only `data/raw/` and `config/`, checks every file against `data/manifest.csv`, and writes
`data/processed/` in about 50 seconds. The dashboard reads only `data/processed/` and makes no network call.

## 16. Disclosure

AI assistance (Claude Code, Anthropic) wrote code and tests under team review, and was used for research, the design,
the build plan, the citation checks and this draft. Libraries and frameworks are listed in `docs/DISCLOSURE.md`.
Data sources and licences are in section 3. Open Charge Map (CC BY 4.0) and OpenStreetMap (ODbL) are credited
wherever their data is shown.
