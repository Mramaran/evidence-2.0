# 4 Dec 2026: expected-use checkpoint (plan Task 26)

**Status: decided 8 Dec 2026, option B** (section 5; GitHub issue #5). Original pack below, unchanged except section 5 and the corrections in section 6. Prepared by Claude on 3 Dec from the pipeline run of 2 Dec (`data/processed/metrics.json`)
and a scratch run with the fallback switched on. The team fills in the decision at the bottom.
Meeting: 30 minutes, whole team.

**The rule we set ourselves (spec 7.6):** expected use is compared with the reported 1–5% utilisation range (industry estimates, 2026). We do
**not** tune parameters to hit it. If the result can't be defended, we drop Relocate and the expected-use band and use
the fallback in spec section 13.

---

## 1. The numbers

| | Low power (2W/3W) | Car |
|---|---|---|
| City-wide expected use, 2026 (modelled) | **23,987%** | **123%** |
| Published / reported range | 1–5% | 1–5% |
| Same, if our register were complete (÷ by completeness 21%, rough) | about 5,100% | about 26% |
| Public-charging share the model uses (Task 25, cited) | e2w 5–20%, e3w 10–40% | 10–25% (mode 11%) |
| Public-charging share that 1–5% use would imply | 0.0006–0.003% | 0.12–0.59% |
| Cells with a qualified charger in reach (where expected use exists) | 6 | 163 |

**Why it's so high:**
- **The register is incomplete.** We list 54 sites, but the two-source estimate is about 252, so completeness is about 21%: "open data lists about 1 in 5 chargers". Less listed capacity means higher modelled use.
- **Incompleteness doesn't explain it all.** Even with a complete register, car use would be about 26% and low-power use thousands of percent. To reach 1–5%, the public-charging share would have to be about 20 to 200 times lower than every cited source says (cars: 0.1–0.6% against 10–25%).
- **Low power is the extreme case.** Only 6 cells have a qualified low-power charger in reach, and Pune's open data lists very few 2W/3W chargers. Most 2W/3W charging is at home, or at chargers that open data doesn't list.
- **Our modelled use counts demand, not observed sessions.** The 1–5% figures are measured utilisation reported by industry (Rubix, SBI, S&P via news). Our number answers a different question: how much charging would need to happen in public, given the cited shares.

## 2. What expected use does today

| Where | Effect now |
|---|---|
| Verdicts: **Upgrade** | A cell becomes Upgrade when its expected use is at least 15% ("busy"). **173 of 191 Upgrade verdicts** depend on it: 166 only because of it, and 7 together with "extend existing site". |
| Verdicts: **Relocate** | Needs expected use below 2% next to a Build cell. With these levels, **0 cells** are Relocate. |
| Pune map | Expected-use band per cell, labelled "modelled estimate". |
| Screener and briefs | "Expected use of one new standard charger here". |
| Evidence page | City-wide figure, the 1–5% comparison, and the implied public-charging share (shown under both options). |

## 3. The two options

### Option A: keep expected use and Relocate

- **Nothing changes in the build.**
- **On stage:** "The model says Pune's public chargers would be over-subscribed. Either most charging demand is met privately, or open data misses most chargers. The Evidence page shows both."
- **Risk:** a judge asks "123%?" and we defend a number we say we can't calibrate. 166 Upgrade verdicts rest on it, and Relocate never fires, so the verdict promised in the pitch doesn't appear.

### Option B: fallback (spec section 13)

- **Settings:**
  - `features.expected_use: false` in `config/defaults.yaml`
  - `verdict.relocate_rings: 0`
- **Effect, from a scratch run on the same data:**

  | Verdict | Now | Fallback |
  |---|---|---|
  | Build | 915 | 915 |
  | Verify first | 500 | 500 |
  | Upgrade | 191 | **25** |
  | Don't build | 2,366 | **2,532** |
  | Relocate | 0 | 0 (rule switched off) |
  | Mean stability | 0.941 | 0.946 |

  - **Which cells change:** 166 change, all from Upgrade to Don't build. 72 of them say "need served" and 94 say low or below-threshold need.
  - **Unchanged:** every Build and Verify-first cell.
- **Still shown:** the Evidence page keeps the city-wide figure and the implied public-charging share as a **finding** ("open data can't support a utilisation estimate"). The Screener page stays, without the expected-use line.
- **On stage:** "We built the utilisation check, ran it against the reported range, and it failed honestly, so we switched it off instead of tuning it." That's the story spec 7.6 planned for.
- **Risk:** fewer verdict types to show (no Relocate, few Upgrades). The demo script's "Relocate or Don't build cell with a conflict flag" step uses a Don't-build cell.
- **Follow-up work:** two config lines, re-run the pipeline, then update the slide, demo script and methodology text. The tests already cover `features.expected_use: false`.

**Claude's read (input, not the decision):** B is easier to defend. The verdicts that change rest on the one number we already say we can't calibrate, and nothing else moves. Option A only holds up if someone on the team is ready to defend the 123% figure on stage.

## 4. Two smaller decisions for the same meeting (5 min)

**4a. Wording of the 1–5% range** (open item C in GitHub issue #3). The range comes only from news reports of industry
estimates: Rubix via Autocar Professional (1 Sep 2026), SBI 1–3%, S&P Global about 5%. Keep calling it "published"
on the dashboard, or change it to "reported range (industry estimates, 2026)"?
**Decided 3 Dec: "reported range (industry estimates, 2026)".** Dashboard and spec updated.

**4b. What "same site" means for duplicate matching** (from `docs/decisions/2026-12-02-bare-record-match.md`).
- **What happened:** the labelling sheet told annotators that the same mall or building is "same site". The matcher deliberately keeps different operators at one premises apart, because a site's capacity is its largest record, not a sum.
- **Effect on the numbers:** 7 of the 8 Pune misses are this case, so Pune recall reads 0.46.
- **Choose one:**
  - report the metric as it is, with this explanation; or
  - relabel those pairs as "same premises, different installation" (about 1 hour for one person).

## 5. Decision (8 Dec 2026)

- **Expected use:** ☒ **Option B (fallback)**. Applied: `features.expected_use: false`, `verdict.relocate_rings: 0` in `config/defaults.yaml`.
- **Reason:** the city-wide figure divides all modelled demand by the capacity of the few listed chargers, so it measures the register gap rather than charger utilisation, and it cannot be calibrated without operator session data. The Upgrade verdicts that rested on it were weak (111 of the 166 compared 2030 demand with today's supply). B keeps the finding (Evidence page, methodology section 6) without letting it drive decisions. An independent review (8 Dec) reached the same recommendation.
- **1–5% wording:** "reported range (industry estimates, 2026)", decided 3 Dec.
- **Duplicate-label definition:** ☐ report as is with explanation ☐ relabel cross-operator pairs. **Still open**; until decided, the metric is reported as it is, with the explanation (`docs/decisions/2026-12-02-bare-record-match.md`).
- **Outputs after the re-run (8 Dec):** Build 915, Verify first 500, Upgrade 25, Don't build 2,532, Relocate 0 (all cell × class × year); car 2026: Build 195, Verify first 152, Upgrade 2, Don't build 644. Exactly the 166 Upgrade → Don't build changes forecast in section 3. Mean stability 0.946. Candidate rows 6,085 → 5,138. Gate PASS; 228 tests pass (the feature stays tested with it switched on).
- **Updated:** methodology sections 6, 10, 11 and 13; demo script; slide outline (slides 3, 7, 8).

No parameter was changed to move the expected-use number.

## 6. Corrections to this pack and to issue #5 (8 Dec)

- "With a complete register, car use would be about 26%" treated the completeness **upper bound** (21%, counted in sites, not kW) as an estimate; 26% is a ceiling on that correction, not an estimate.
- Issue #5 said 266 Don't-build car cells show "one new charger: high (100%, fully used)". 266 were in the **high band (≥ 15%)**; only **20** were at or above 100% (median 12%). The line appeared in the Screener, not on the card of a Don't-build cell.
- "Relocate: 0 cells, it never happens at these levels" is incomplete: cells below 2% did exist, but none had a Build cell within 2 rings, so the rule could not fire.
