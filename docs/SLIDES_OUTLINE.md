# EVidence 2.0: finale slide outline (Task 11)

**Draft, 7 Dec 2026.** Prepared by Claude; the slide owner builds the deck from it. Every number is from the pipeline
run of 3 Dec (`data/processed/metrics.json`, `docs/methodology.md`). **Re-check all numbers on the frozen build
(12 Dec).** Slide 8 follows the expected-use decision (option B, issue #5, 8 Dec). Slide 9 is filled from the NormCheck audit (issue #4, 8 Dec).

**Slot length is not confirmed yet (Task 10).** This outline assumes about 10 minutes of talk plus a 5-minute live demo.
Slides marked ✂ are the first to drop if the slot is shorter. Slides 15–18 are backup, shown only when asked.

What the jury scores (Round 2): technical and analytical robustness 25%, data quality and integration 20%, relevance and
practical usability 20%, innovation 15%, scalability 10%, presentation 10%. The deck must include a live demo of the
track deliverables and a walkthrough of how the build evolved from the Round 1 roadmap.

Style: one message per slide, as a full-sentence title. Numbers large, sources small at the bottom of the slide. Use the
dashboard's verdict colours. Screenshots come from the web dashboard (`python -m webapp`).

---

## 1. Title

- **EVidence 2.0**: where a public charger is needed, where one would sit unused, and how sure we are.
- Ember Syndicate · TM-C0B2FA01FB4 · Track 1: EV Infra Map India.
- Team names.

*Speaker (10 s):* "We are Ember Syndicate. We built a tool that tells a planner what to do in each part of a city, and shows the evidence for it."

## 2. A charger map does not tell you where to build

- **29,277** public stations in the official state counts against **2,337** in open data across the same states.
- In Pune, open data lists **at most about 1 in 5** chargers: 54 located sites listed, about 252 estimated (two-source overlap, upper bound 21%).
- So a gap on a map may be a real gap, or only a missing listing.
- Visual: the ① The gap page, state map with the official versus open-data gap.

*Speaker:* "Every planning tool starts from the charger register. The register is the problem, so we check it first."

## 3. The question we answer for Pune

- For every area of PMC + PCMC (H3 hexagons of about 0.7 km²), for each charger class and year (2026 and 2030), the area gets one verdict:
  **Build · Upgrade · Verify first · Don't build · Not enough evidence** (Relocate exists in the engine but is switched off with expected use; see slide 8).
- Each verdict comes with its reasons, confidence, stability, the numbers behind it, what is unknown, and the next action.
- Visual: one cell card next to the map.

## 4. How it works: four engines

| Engine | Question | Output |
|---|---|---|
| TrueCount | Which chargers exist, and how sure are we? | De-duplicated register with evidence tiers A–D |
| WattNeed | How much public charging is needed, now and in 2030? | kWh/day per cell, P10 / P50 / P90 |
| Gap + NormCheck | Who can reach a charger? Is the national 1 km grid rule met? | Accessibility per cell; Pass / Fail / Unknown per 1 km square |
| Verdict + Site Intelligence | What should happen here, and where exactly? | Verdict per cell; ranked candidate sites with an indicative configuration |

- Principle from Round 1, kept: **missing data lowers confidence or gives "unknown". It never becomes zero.**

## 5. Live demo (5 min, cuttable to 3)

- Follow `docs/DEMO_SCRIPT.md`: ① The gap → ② Where to build (a Build cell, a Don't-build cell with a rule conflict) → ③ Check a site → download the decision brief → ④ Evidence → close on scale.
- On the slide, a checklist of the track deliverables the demo covers:
  unified view ✔ · national GIS map ✔ · estimation and recommendation module ✔ · decision-support dashboard ✔ · methodology document (handed in) ✔ · demo video (backup) ✔ · scalability roadmap (slide 11) ✔.

## 6. Data quality: measured, not assumed

- **Evidence tiers (Pune register):** A 5.6% · B 37.0% · C 57.4% · D 0%. No record reaches Tier A through an official list, because the BEE register could not be obtained.
- **De-duplication:** precision **0.90**, recall **0.83** on **275** pairs that two people labelled independently.
- **Coordinates:** 100% of pilot records valid. **Median record age: 892.5 days** (run of 10 Dec; grows with the run date) since last update.
- **Provenance:** 80 source files, each dated, with licence and SHA-256 hash; the pipeline stops if one changes.
- Visual: the tier bar from the Evidence page.

*Speaker:* "Most of Pune's listed chargers are Tier C: conflicting, stale or incomplete. We show that instead of counting them as working supply."

## 7. Demand and verdicts: how robust they are

- **Demand is a range, not a number:** Monte Carlo over the cited parameters gives P10 / P50 / P90 per cell. The biggest driver is the **public-charging share** (absolute Spearman 0.73 for e-3W, 0.69 for e-2W).
- **Forecast back-test, stated honestly:** the trend model beats a naive forecast for **e-3W only** (WAPE 0.38 vs 0.43). For e-2W and cars it does not (0.20 vs 0.16; 0.24 vs 0.19).
- **Verdict stability: 0.95.** On average a cell keeps its verdict in 95% of demand draws.
- **Thresholds:** moving each cut-off one step keeps 95–100% of verdicts. **Site ranking:** at least 7 of the top 10 sites stay in the top 10 when any weight moves ±20% (rank stability 0.70).
- **Access is very unequal:** demand-weighted Gini of accessibility 0.98 (car) and 0.99 (2W/3W).

## 8. We tested a utilisation estimate, and switched it off instead of tuning it

- **The check:** modelled use of Pune's listed public chargers against the reported 1–5% industry range (Rubix, SBI, S&P; news reports, 2026).
- **The result:** **123%** for cars, far above the range. To land in 1–5%, the public-charging share would have to be 0.12–0.59%, against 10–25% in every cited source.
- **The diagnosis:** the figure divides all modelled demand by the few chargers open data lists, so it measures the register gap (slides 2 and 9) more than utilisation. It cannot be calibrated without operator session data.
- **The decision (8 Dec):** report it as a finding on the Evidence page; keep it out of the verdicts. No parameter was tuned. Effect: 166 Upgrade verdicts became Don't build (111 of them were 2030 demand against today's supply); every Build and Verify-first verdict is unchanged.
- **The way back:** one config line, once an operator shares utilisation data.

*Speaker:* "We built the utilisation check, tested it, and it failed for a reason we can explain. So we show the finding and keep it out of the decisions."

## 9. NormCheck: the national 1 km rule, checked by hand

- The rule: one charging station in every 1 km × 1 km grid square in urban areas (MoP EVCI Guidelines 2024, Clause 11(1)(a)), checked word for word against the official PDF.
- **816** squares: 778 No listed station, 19 Pass, 19 Unknown.
- **Hand audit: 18 of 30** random squares agree with a person checking the map (60%). All 12 disagreements are squares where the rule says "no listed station" and the auditor found a working public charger that **open data does not list**.
- Message: the disagreements come from the register, not the rule logic. That is why the result says "No listed station", never "no station", and why the register comes first (slide 2). Consistent with "at most about 1 in 5 listed". Limit to say if asked: 30 squares, all from the "no listed station" group, so wrong passes were not tested.
- **Conflicts are flagged, not hidden:** "Rule requires a station, demand does not justify one" (and the opposite). Visual: the conflict callout on a cell card.

## 10. Round 1 roadmap → what we built → what changed, and why

| Round 1 said | Built | Changed, and why |
|---|---|---|
| Pune pilot first; expand only after quality gates | Pune (PMC + PCMC) end to end; data gate passed | — |
| Source inventory and quality report | 80 dated, hashed sources; Evidence page | BEE official station list (26 Oct 2025) obtained 10 Dec, used for Maharashtra district station counts; not yet in the Pune register. Maharashtra RTO-wise EVs: obtained 10 Dec (61 offices, VAHAN dashboard) |
| TrueCount: rules first, classifier only if it beats them | Rule-based matcher, precision 0.90 / recall 0.83 | Classifier not needed; the 300 labelled pairs were achieved |
| WattNeed: Holt baseline; Bass only with enough history | Damped Holt trend + naive back-test; P10–P90 | No Bass model: not enough history; back-test shows the trend helps for e-3W only |
| One NormCheck scorecard | National urban 1 km grid rule | Highway chainage audit (NH48) **deferred**; Maharashtra policy rules not added |
| Explainable candidate ranking + decision brief | Six criteria with visible contributions; missing factors shown; HTML brief | MILP optimisation **deferred**: no cost or grid-capacity data |
| (not in Round 1) | **Verdict engine** with six verdicts; **national layer**; **proposal screener** for PM E-DRIVE sites; live threshold re-run | Added because "where to build" needed an equally clear "where not to build", and the brief asks for a national map |
| LLM planning assistant | Not built | Not needed for the planner workflow; time went into measurement |
| 30 / 60 / 90-day plan | Compressed into about 27 days | Order kept: data → register → demand → rules → ranking → dashboard |

## 11. Scalability roadmap ✂

- **Now:** Pune at H3 resolution 8; India state layer; Maharashtra districts.
- **Next city:** a city is configuration (boundary, RTO codes, locality keywords), not code. A full pipeline run takes about 50 seconds.
- **Maharashtra:** district EV counts are in (61 VAHAN offices, 10 Dec); next is a district-level verdict run.
- **Corridors:** NH48 and the Mumbai–Pune Expressway, with direction-specific chainage gaps.
- **National:** needs the BEE official register (Tier A through an official source), DISCOM data for grid feasibility, and operator APIs for operational status.
- What stays the same at every scale: dated sources, evidence tiers, ranges instead of single numbers, unknowns shown.

## 12. What EVidence does not claim ✂

- That a listed charger is working: operational state is "reported" or "unknown"; no site was visited.
- That substation distance means spare grid capacity.
- That an estimated gap is a confirmed construction requirement.
- That a ranked site is investment-ready before land, DISCOM and operator checks.
- 4 of 18 demand parameters are team assumptions (listed on the Evidence page).

## 13. Disclosure (mandatory)

- **AI tools:** Claude Code (Anthropic) wrote code and tests under team review, and helped with research, design, citation checks and the documents.
- **Libraries:** see `docs/DISCLOSURE.md` (Python: pandas, geopandas, h3, statsmodels, rapidfuzz, FastAPI, Streamlit, …; web: React, deck.gl, Vite; fonts: IBM Plex, SIL OFL).
- **Data and licences:** Open Charge Map (CC BY 4.0), OpenStreetMap (ODbL), GHSL population (CC BY 4.0), DataMeet boundaries (CC BY-SA 2.5 IN), geoBoundaries, VAHAN4, PIB, MoP and PM E-DRIVE documents.

## 14. Close

- One line: "A small system that explains one recommendation end to end, with its evidence, is worth more than a national map built on unverified assumptions." (Our Round 1 position, kept.)
- Thank you; questions.

---

## Backup slides (only when asked)

15. **The 4 team-set parameter ranges:** scrappage rate, pilot share, and the edges of the e-2W / e-3W shares. (E-bus and e-goods public share were cited on 10 Dec: depot charging is private; ICCT truck study's 30% public overnight share.) Range and basis of each (Evidence page, Modelling assumptions).
16. **Why Pune de-duplication recall is 0.46:** 7 of 8 misses are different operators at one premises, which annotators called "same site" and the matcher deliberately keeps apart (decision in issue #5).
17. **Back-test table** per segment (method, training months, model and naive WAPE).
18. **Verdict rules:** the decision order from methodology section 10, and the threshold flip table.

## Open items for the slide owner

- Screenshots: take them from the frozen build (12 Dec), at 1920 × 1080, on the light theme.
- Confirm the slot length (Task 10) before cutting.
