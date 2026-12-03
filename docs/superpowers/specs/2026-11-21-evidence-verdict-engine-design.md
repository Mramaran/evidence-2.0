# EVidence 2.0: Verdict Engine design

**Team:** Ember Syndicate (`TM-C0B2FA01FB4`), Track 1: EV Infra Map India
**Written:** 21 Nov 2026. **Build freeze:** 12 Dec 2026. **Finale:** 16–18 Dec 2026, IIT Bombay.
**Status:** draft for team approval. Nothing is built yet.

Companion files: [`EV_Infra_Hackathon_Info.md`](../../../EV_Infra_Hackathon_Info.md) (rules, criteria, deliverables) and `EVidence_2.0 EmberSyndicate.pdf` (the Round 1 proposal this design evolves).

---

## 1. Intent and why

Win a top-3 place in Track 1 at the finale. The jury scores a live demo on technical robustness (25%), data quality and integration (20%), practical relevance (20%), innovation (15%), scalability (10%) and presentation (10%). The audience includes MHI and ICAT officials.

The Round 1 proposal answers "where should chargers be built?". Research on 21 Nov 2026 showed that this question alone is weak in the pilot city:

- Pune Municipal Corporation planned 82 public stations and had installed about 40, with very limited use (Free Press Journal, 4 May 2025); in 2026 news reports said PMC paused or was weighing a pause on further expansion. *News only.*
- Pimpri-Chinchwad cancelled its EV charging-station tender for the fourth time; the latest round drew no bids, and in an earlier round the selected agency withdrew (Free Press Journal, 4 Aug 2026). *News only.*
- National public-charger utilisation is reported at 1–5% (Rubix Data Sciences, via Autocar Professional, 1 Sep 2026; SBI estimate 1–3%, S&P Global about 5%). *News only.*
- PM E-DRIVE sets ₹2,000 crore for public charging (Gazette S.O. 4259(E), para 30) and targets 22,100 e-4W, 1,800 e-bus and 48,400 e-2W/3W fast chargers, 72,300 in total (PIB, 11 Sep 2024; the total is our sum). As on 22.07.2026, 6,562 chargers were allocated, none had been installed, and Maharashtra had sent no proposal (Lok Sabha Starred Question 227, answered 04.08.2026). *Primary sources.*

Checked in Task 25 (26 Nov 2026); sources and quotes are in `docs/TASK25_REVIEW.md`. Items marked *news only* go on a slide only with the outlet and date.

So the design changes what EVidence outputs. Each area gets a **verdict**: build, upgrade, verify first, relocate, don't build, or not enough evidence. A planner learns where a charger is needed and also where one would sit unused. The same verdict screens a proposed PM E-DRIVE site before subsidy is released.

## 2. Goals

1. One end-to-end Pune pilot (PMC + PCMC): data, supply register, demand, gap, verdict, ranked sites, exportable brief.
2. A national overview layer, so the "interactive national GIS map" deliverable is met.
3. A measured number for every engine (section 11). The jury scores results, and Round 1 only made promises.
4. All seven official deliverables covered (section 12).
5. The whole demo runs offline on one laptop.
6. Full rule compliance: attribution, synthetic data labelled, AI and third-party tools disclosed.

## 3. Non-goals (deferred, and said so openly in the demo)

- Mixed-integer / facility-location optimisation
- LLM planning assistant
- Bass diffusion model comparison
- Live operator APIs and real-time charger status
- Verified grid capacity and a capex model
- Full Maharashtra and full NH48 / Expressway corridor audits
- Field verification of chargers. Nobody on the team is in Pune, and a check in the team's own city was considered and declined.

## 4. Anti-goals (these make it a failure even if it runs)

- A modelled number shown as if it were measured
- Missing data silently becoming zero supply or confirmed supply
- Synthetic or placeholder data without a visible label
- Any claim that a specific charger is working, broken or unused
- A demo that needs venue Wi-Fi

## 5. Constraints

- 21 days of build time (21 Nov to freeze on 12 Dec), five people, no existing code.
- Public and open data only. No scraping of restricted sources.
- The finale presentation must show how the build evolved from the Round 1 roadmap (section 14).
- Only the team leader submits.

## 6. Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | Build Round 1 as written, add measured numbers and a national layer | Lowest risk. Still only says "build here", so it has no answer to Pune's unused chargers and resembles other teams' gap maps. |
| **B** | **Keep the three engines; Site Intelligence outputs a verdict with an expected-use band** | **Answers the hardest jury question about the pilot city and fits MHI's live decision. Expected use is a modelled estimate with no ground truth. Needs scope cuts.** |
| C | National-first PM E-DRIVE screener, Pune as a light example | Closest to MHI's decision. Breaks the "one Pune pilot" roadmap, shallow everywhere, depends on national data that may not arrive. |

**The team picked B.** B is A plus one extra output, so A is the fallback (section 13).

## 7. Design

### 7.1 Geography and keys

- **Pilot area:** PMC and PCMC municipal boundaries.
- **Analysis cell:** H3 hexagons at resolution 8 (about 0.7 km² each), as in the Round 1 "canonical key" principle.
- **National layer:** state/UT level for all India. District level for Maharashtra only. *(My call: VAHAN reports by RTO, and mapping every RTO in India to a district is too much for 21 days. Maharashtra's RTOs are a manageable set, and this shows the scaling path Pune → Maharashtra → India.)*

### 7.2 Data layer

Every source file is kept as an immutable raw snapshot with a manifest row: source name, URL, retrieval date, licence, file hash. Every derived record carries its source IDs. Any synthetic or placeholder record carries `is_synthetic = true` and is marked in the dashboard.

| Layer | Source | Checked 21 Nov 2026 | Fallback |
|---|---|---|---|
| EV registrations | VAHAN4 dashboard, by RTO × vehicle class × fuel × month (manual export) | Site responds | State-level series; third-party VAHAN repackagers if licence allows |
| Charger list (official) | BEE EV Yatra | **Did not respond from the test machine. Unverified.** | PIB / parliamentary totals for counts only |
| Charger list (open) | Open Charge Map | Needs a free API key | — |
| Chargers, fuel stations, substations, roads, boundaries | OpenStreetMap | **Query servers gave no usable answer from the test machine. Unverified.** | Geofabrik India extract, which also works offline |
| Population per cell | A gridded population dataset (GHSL or WorldPop) | Not checked | Census 2011 wards, labelled as dated |
| Policy text | MoP EVCI Guidelines 2024 and amendment; Maharashtra EV Policy 2025; PM E-DRIVE operational guidelines | Not checked (news summaries only) | — |

**Data gate, 24 Nov:** one person downloads each source for Pune. If the BEE list cannot be obtained, the supply register is built from Open Charge Map and OpenStreetMap only, no record can reach Tier A through an official source, and the methodology document says so.

### 7.3 TrueCount: supply register

Unchanged in purpose from Round 1.

- Normalise every record to the Round 1 ontology: site, EVSE, connector, port, power.
- Validate coordinates (inside India, inside the stated district, not a placeholder).
- Find duplicates with deterministic rules: records within a configurable distance (start at 100 m), similar operator/site names, compatible connector and power.
- Assign evidence tier A–D exactly as defined in the Round 1 proposal.
- Keep operational state as a separate field. With no field check, most records will be "reported operational" or "unknown".
- A supervised matcher is out of scope.

**Which records count as qualified supply** *(my call)*:

- **Tier A:** the same site appears in two independent sources. Open Charge Map and OpenStreetMap agreeing counts as Tier A. So does BEE agreeing with either, if BEE is obtained.
- **Tier B:** one source, with valid coordinates, a name or operator, and no conflict.
- **Tier C:** one source and stale, conflicting or implausible. **Tier D:** cannot be located.
- Tier A and B are **qualified supply**. Tier C and D are shown separately as unverified.
- Records whose state is planned, sanctioned or under construction are never qualified supply. Records with unknown state count, and lower the confidence of any verdict that depends on them.
- A qualified record with no power or connector data gets class "unknown". It counts for the rule check (a station is listed there) but not for class-specific accessibility or expected use.

**How complete is the register?** *(my call)* Open maps are not a census, so an empty cell means "no listed charger", never "no charger". The register reports a completeness estimate for the pilot area using the overlap between sources (a two-source capture–recapture estimate: records in source 1 × records in source 2 ÷ records in both). The sources are not fully independent, so this overstates completeness and is reported as an upper bound. It is cross-checked against any published municipal or state totals. The completeness estimate caps the confidence of every Build and Fail result (sections 7.7 and 7.8).

### 7.4 WattNeed: demand

- **Segments:** e-2W, e-3W, e-car, e-bus, e-goods.
- **Active fleet:** cumulative registrations × a documented survival assumption.
- **Daily public-charging energy:** active fleet × km/day × kWh/km × public-charging share ÷ charging efficiency. Each parameter is a range with a cited source.
- **Uncertainty:** Monte Carlo over the parameter ranges, giving P10 / P50 / P90.
- **Forecast:** one simple trend model per segment, tested on a time-based holdout (the most recent months held back) and compared with a naive baseline.
- **Spreading demand to cells:** RTO-level demand is distributed to cells by population weight, with a commercial-activity weight from OpenStreetMap places if time allows. This is an assumption and is labelled as one. RTO areas are larger than the municipal boundary, so the share assigned to PMC + PCMC is also an assumption.
- **Segment to charger class:** e-2W / e-3W → low-power points (up to 12 kW); cars → AC and DC fast; buses and goods → high-power DC. Take the exact power classes from the official PM E-DRIVE guidelines.

### 7.5 Gap: accessibility

Replace Round 1's "intersect demand with supply" with a **Gaussian two-step floating catchment** score per cell and per charger class. This is the standard published method for charger accessibility.

- Catchment distance per class is configurable. Straight-line distance with a detour factor is the baseline; road-network distance is a stretch goal.
- Report a **Gini coefficient** of accessibility across cells, weighted by demand, as the equity indicator.

### 7.6 Expected use

For each cell and charger class:

`expected use = reachable demand (kWh/day, P50) ÷ reachable deliverable capacity (kW × operating hours × availability)`

Shown as a band (very low / low / moderate / high) with configurable cut-offs. It is **always labelled "modelled estimate"**. For a Build cell, the engine also estimates the expected use of one new standard charger placed there.

**The external check, and what happens if it fails** *(my call)*:

- The city-wide figure is total public-charging demand ÷ total deliverable capacity for the current year. It is compared with the reported 1–5% range (industry estimates, 2026; news only, see section 1).
- Parameters are **not** tuned to hit that range. Tuning would be a modelled number dressed as a measured one.
- If the figure lands far outside the range, it is reported as it is, with the likely causes (an incomplete register inflates it; the public-charging share is the least certain input). The dashboard also shows the reverse calculation: the public-charging share that 1–5% utilisation would imply.
- Bands are shown both as absolute percentages and as a rank within the city, so the map stays useful if the absolute level is off.
- **Checkpoint, 4 Dec:** if the result cannot be defended, drop Relocate and the expected-use band and continue with the fallback in section 13.

### 7.7 NormCheck: rule check

- A rule registry file. Each rule has: ID, source document, clause, effective date, geography, unit, requirement, version.
- **Must-have rule:** the national urban density requirement (reported as at least one public station per 1 km × 1 km grid by 2030). Evaluated on a true 1 km square grid, because that is what the rule says. Each hexagon inherits the result of the square containing its centre.
- **Result:** Pass if the square holds at least one qualified station. Unknown if it holds only Tier C/D records. If it holds no records, the result is "Fail: no listed station", and its confidence is capped by the register's completeness estimate (section 7.3). It is never worded as "no charger exists".
- **Stretch goal:** highway spacing on one stretch inside the pilot area, evaluated under both the national rule (reported 20 km) and the Maharashtra rule (reported 25 km), to show the same road getting two different results.
- **Rule wording must be read from the official notifications before the registry is frozen.** Everything above is from news summaries.

### 7.8 Verdict engine

**What a verdict describes** *(my calls)*:

- **Per cell and per charger class.** Two classes are must-have: low-power (e-2W / e-3W) and car. Heavy vehicles (bus, goods) are a stretch goal. The map shows one class at a time through a selector, with car as the default.
- **Headline verdict per cell:** the most action-demanding class verdict, in the order Build, Upgrade, Verify first, Relocate, Don't build. The cell card lists each class separately.
- **Two years, through a selector:** today (current active fleet) and 2030 (the WattNeed forecast, matching the rule's 2030 target and the track's "future requirements"). The expected-use check in section 7.6 applies to today only. A cell that is Don't build today and Build in 2030 is a result worth showing.

A deterministic decision table, applied per cell and class in this order:

| # | Verdict | Condition |
|---|---|---|
| 1 | **Not enough evidence** | Demand inputs for the cell are missing, or the cell is outside data coverage |
| 2 | **Verify first** | No qualified supply in reach, but unverified (Tier C/D) records exist that would change the verdict if they are real |
| 3 | **Build** | High need for this class, low accessibility, and no listed site of any class in the cell. Confidence is capped by the completeness estimate |
| 4 | **Upgrade** | Need for this class is unmet but a listed site of another class sits in the cell and could be extended, or expected use for this class is high |
| 5 | **Relocate (review)** | Supply in reach, expected use very low, and a nearby cell has a Build verdict |
| 6 | **Don't build** | Everything else: low need, or need already served |

Every verdict carries:

- **Reason codes** and the numbers behind them.
- **Confidence** (high / medium / low), from the width of the P10–P90 range and the tier mix of nearby supply.
- **Stability:** the share of Monte Carlo draws that give the same verdict.
- **Conflict flag:** "Rule requires a charger, demand does not justify one" (NormCheck Fail with Don't build), or "Rule met, demand unmet" (NormCheck Pass with Build).

"Relocate" is worded as "review for relocation". It is a statement about a cell, never about a named station.

### 7.9 Site Intelligence: ranked sites

Runs only for Build and Upgrade cells.

- **Candidates:** fuel stations, public parking and government premises from OpenStreetMap, in or next to the cell.
- **Score:** the Round 1 formula (unmet demand, coverage gap, accessibility, policy priority, deployment readiness, minus cost/risk), each criterion on a 0–1 scale with its contribution shown. A missing factor is displayed as missing and is never scored as zero.
- **Indicative configuration:** port count and kW range, from unmet daily energy by class.
- **Proposal screener:** the user gives a location, a site category and a charger class, and gets that cell's verdict, expected-use band and rule check. It reuses the same lookups. Subsidy categories are quoted from the official PM E-DRIVE guidelines and labelled as information, not an eligibility decision.

### 7.10 National layer *(my calls; owned by the data lane)*

Two things are shown and kept visibly separate, because station totals from different sources are not interchangeable:

- **State shading:** registered EVs (cumulative VAHAN registrations) per public charging **station**, using official state-wise station counts from a dated government reply. Labelled with both dates. It is presented as a screening indicator and is not used for sizing, which stays with WattNeed.
- **Charger points:** open-data listings, coordinate-checked and de-duplicated but not tiered, labelled "open-data listings, not a census".
- **Maharashtra districts:** open-data station counts per district against VAHAN registrations mapped from RTO to district, with the same label.

The gap between the official counts and the open-data counts is itself shown. It is the national version of the TrueCount argument.

### 7.11 Dashboard

Python with Streamlit. *(My call: five people can build and demo it offline in the time available. Change it if the team is stronger in something else.)* All pages read precomputed files, so nothing is calculated against a live service during the demo. The map must draw without internet, so the basemap is either local boundary and road layers or tiles cached in advance.

Pages:

1. **India overview:** states shaded by EVs per public charger; charger points; drill-down to Maharashtra districts.
2. **Pune map:** cells coloured by verdict; toggles for chargers by tier, demand, accessibility and rule check; a threshold panel that shows how many verdicts flip when a cut-off moves.
3. **Cell card:** verdict, why, numbers, unknowns, next action, ranked candidate sites.
4. **Evidence and quality:** source table, tier shares, duplicate-matching accuracy, forecast backtest, assumption list, synthetic-data flags.
5. **Proposal screener.**
6. **Export:** a one-page decision brief per cell.

Sketch of the Pune map page (illustrative, not real data):

```
┌ Pune: verdict map ──────────────────────────────┬ Cell 14 ───────────────┐
│ Layers: [x] Verdict [ ] Demand [ ] Chargers     │ Verdict: RELOCATE      │
│                                                 │ Confidence: medium     │
│      ⬡ ⬡ ⬢ ⬡ ⬡        ■ Build                   │ Stable in 81% of runs  │
│     ⬡ ⬢ ⬢ ⬡ ⬡ ⬡       ■ Upgrade                 │ Need: low              │
│      ⬡ ⬡ ⬡ ⬢ ⬡        ■ Verify first            │ Supply: 3 stations (A) │
│     ⬡ ⬡ ⬡ ⬡ ⬡ ⬡       ■ Relocate                │ Expected use: very low │
│                       ■ Don't build             │   (modelled estimate)  │
│ Thresholds: need [──●──]  use [─●───]           │ Rule check: Pass       │
│ Moving "use" by 1 step flips 12 of 410 cells    │ [Export brief]         │
└─────────────────────────────────────────────────┴────────────────────────┘
```

## 8. What the team decided

- Approach B (verdicts with expected use).
- No field verification, in Pune or in the team's own city. "Repair" is therefore "Verify first".
- Improve the idea before building anything.
- Pune is the only pilot city. Coimbatore was considered, both as a replacement and as a light second run, and declined.

## 9. Calls made by the designer (reject any of these)

- Python + Streamlit.
- National layer at state level, with Maharashtra at district level.
- Six verdicts and their order in the decision table.
- A conflict flag between the rule check and the verdict.
- NormCheck on a true 1 km square grid, with hexagons inheriting the result.
- Highway rule comparison as a stretch goal only.
- Cut list in section 3.
- Dates and gates in section 13.
- Five work lanes in section 13.

Added after a builder's review of this document:

- Open Charge Map and OpenStreetMap agreeing makes Tier A; a clean single-source record is Tier B.
- A completeness estimate caps the confidence of Build and Fail results.
- Verdicts are per cell and charger class, with a headline per cell; two classes are must-have.
- Verdicts are shown for today and for 2030.
- Expected use is never tuned to match published figures; a 4 Dec checkpoint decides whether it stays.
- The national layer uses official station counts for shading and open-data points for display, kept separate.
- The 30 Nov gate has a measurable test.

## 10. Left to the builder

- Library choices, file formats, repository layout.
- Boundary and population data sources, with attribution.
- All default values: duplicate distance, catchment distances, band cut-offs, need thresholds, Monte Carlo sample size, holdout length. Every one must be configurable and listed on the Evidence page.
- The name-similarity method for duplicate detection.
- The exact RTO codes that cover PMC and PCMC.
- How the brief is exported.

## 11. Numbers that must be measured before the finale

| Engine | Number | How |
|---|---|---|
| TrueCount | Duplicate-matching precision and recall | Hand-label candidate pairs (target 300, minimum 150), two people independently |
| TrueCount | Share of records by tier; coordinate validity rate; record age | Computed from the register |
| TrueCount | Register completeness (upper bound) | Two-source overlap estimate, cross-checked with published totals |
| Expected use | City-wide figure against the reported 1–5% range | Total demand ÷ total capacity, current year, reported untuned |
| WattNeed | Forecast error per segment against a naive baseline | Time-based holdout |
| WattNeed | Which inputs move the result most | Sensitivity ranking from the Monte Carlo runs |
| Gap | Gini coefficient of accessibility | Computed |
| NormCheck | Agreement with a manual audit | 30 sampled grid squares checked by hand |
| Verdict | Stability under threshold changes | Share of cells that keep their verdict when each cut-off moves one step |
| Site ranking | Rank stability | Top-10 overlap when each weight changes by ±20% |

If a number cannot be produced, the dashboard and the methodology document state the limitation in its place.

## 12. Official deliverables

| Deliverable | Covered by |
|---|---|
| Unified-view prototype | Dashboard pages 1–3 |
| Interactive national GIS map | Page 1, with Pune detail on page 2 |
| Methodology document | Round 1 document rewritten with section 7 and the section 11 results |
| Requirement estimation and recommendation module | WattNeed, verdict engine, Site Intelligence |
| Decision-support dashboard | Pages 2–6 |
| Demo video, one geography | Recorded Pune walkthrough, which is also the backup for the live demo |
| Scalability roadmap | Pune → Maharashtra districts → India states, plus what a national rollout needs (RTO-to-district mapping, the BHEL National Unified Hub as a future official source) |

## 13. Schedule, gates and lanes

| Dates | Work | Gate |
|---|---|---|
| 21–24 Nov | Download every source; repository and snapshot manifest; boundaries; read the official policy texts | **24 Nov data gate** (section 7.2) |
| 25–30 Nov | Supply register and labelled pairs; demand baseline and backtest; national layer data | **30 Nov: Pune register works, or fall back to A** |
| 1–6 Dec | Accessibility, expected use, rule check, verdict engine; dashboard skeleton | End-to-end run on Pune |
| 7–11 Dec | Site ranking, screener, brief export, section 11 numbers, methodology document | All deliverables present |
| 12–15 Dec | Freeze. Demo script, backup video, offline rehearsal, slides | — |

**What the 30 Nov gate tests.** It is a schedule check. It passes when all three are true: the Pune register is de-duplicated and tiered; at least 150 candidate pairs are hand-labelled; the demand baseline runs for Pune's RTOs. If it fails, fall back to A to protect the remaining time.

**If the register itself is too thin** (for example, only a few dozen locatable records for PMC + PCMC), synthetic supply is not an option, because it would undercut the product's premise. The team widens the pilot area to Pune district, shows the completeness estimate prominently, and lets most cells read "Not enough evidence". That is still a truthful demo of the method.

**4 Dec checkpoint:** see section 7.6.

**Fallback to A:** drop expected use, Relocate and the screener. Keep Build, Verify first, Don't build and Not enough evidence, driven by the accessibility gap alone.

**Five lanes, one owner each:** (1) data and provenance, including the national layer, (2) TrueCount, (3) WattNeed, (4) gap + NormCheck + verdict, (5) dashboard and demo. The team leader also owns the methodology document and the submission. Lane 4 is the heaviest and may need a second person from 1 Dec.

**Team capacity (answered 21 Nov):** most of the five members have Python or map-data experience. So Python + Streamlit stays, all five lanes are staffed as listed, and all six dashboard pages are in scope. Hours per person were not stated; the plan assumes every member is available through 12 Dec. If someone has exams or travel, cut in this order: proposal screener, brief export, heavy-vehicle class, highway rule comparison.

**Still open:**

- The length of the finale slot, and whether the video or methodology document must be uploaded before 16 Dec. The rules file does not say. Ask in the portal's Doubts section. Until answered, plan for a short slot (a demo script of about five minutes that still works if cut to three) and treat 12 Dec as the deadline for everything.

## 14. How this evolved from the Round 1 roadmap (for the finale slide)

- The 30/60/90-day plan is compressed into 21 build days. Scope was cut to fit, and the cuts are listed.
- Site Intelligence now outputs a verdict, and the Round 1 priority score still ranks sites inside Build and Upgrade cells.
- Gap assessment uses a published accessibility method.
- A national overview layer was added to meet the national-map deliverable.
- Optimisation, the LLM assistant and field validation moved to the post-finale roadmap.

## 15. Known risks

| Risk | Handling |
|---|---|
| The official charger list cannot be obtained | 24 Nov gate; register built from open sources and labelled accordingly |
| Expected use has no ground truth | Always labelled as modelled; sanity-checked against the reported range; stability shown |
| Policy facts are from news summaries | Read the official text before freezing the rule registry |
| VAHAN export is manual and limited | Scope the pull to Pune RTOs, Maharashtra and state totals |
| RTO areas do not match municipal boundaries | Stated allocation assumption, included in sensitivity |
| Scope creep | Section 3 cut list; 30 Nov fallback |

## 16. Disclosure

AI assistance (Claude) was used for research and for drafting this design. The finale slides must list every AI tool, library, dataset and framework used in the build, as the rules require.
