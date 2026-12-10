# EVidence 2.0: demo script (Task 12)

**Draft, 7 Dec 2026.** Prepared by Claude from the dashboard running on the 3 Dec pipeline output; the team reviews.
Every cell ID and number below was checked live on 7 Dec. **Re-check them on the frozen build (12 Dec)**, since a
pipeline re-run can change cells and counts.

Length: **5 minutes**, with a **3-minute cut** (steps marked ✂ are dropped in the short version).

---

## Before you start (on the presentation laptop)

1. Network off. Start the web dashboard (React front end, local Python server) from a cold terminal, then open
   http://127.0.0.1:8000:
   ```bash
   .venv/bin/python -m webapp
   ```
   **Fallback:** if it fails, the Streamlit dashboard shows the same numbers: `.venv/bin/streamlit run app/Home.py`.
   The step names below are for the web dashboard; the Streamlit fallback has the same pages in its sidebar
   (Home, Pune Map, Evidence, Screener).
2. Open every page once, in nav order (① The gap, ② Where to build, ③ Check a site, ④ Evidence), so nothing loads
   slowly on stage.
3. On **② Where to build**: Charger class **Car**, Year **2026 today**, layer **Verdict** only, Thresholds panel saying
   "pipeline defaults" (press **Reset to pipeline defaults** if it says "moved").
   Shortcut: open `http://127.0.0.1:8000/pune?cell=8860885007fffff` to land on the Build cell directly.
4. Keep these two cell IDs on a sticky note. Type the first digits into **Find a cell** (or click the hexagon):
   - **Build:** `8860885007fffff` (centre 18.5257, 73.8758; check the locality name on the map before the finale)
   - **Don't build, conflict:** `8860884007fffff` (centre 18.6208, 73.7616, PCMC side; check the locality name too)
5. Browser zoom about 110–125% so the back row can read the card.

---

## Script

The nav is the pitch: ① The gap → ② Where to build → ③ Check a site → ④ Evidence. Say the step name as you click it.

### 0:00–0:30 · ① The gap

> "Planners decide where to put public chargers from a register that is incomplete and out of date. Our question for
> Pune: where is a charger needed, and where would a new one probably sit unused?"

Point at the headline tile, **register completeness ≤ 21%** (54 Pune sites listed in open data, about 252 estimated),
then at the state map. "That gap is the register problem. It is why we built TrueCount first."

### 0:30–1:00 · ② Where to build

> "Pune: PMC and PCMC, in hexagons of about 0.7 km². Each one gets a verdict per charger class and year: Build, Upgrade,
> Verify first, Don't build, or Not enough evidence."

For Car 2026 the 993 cells split into 195 Build, 152 Verify first, 2 Upgrade and 644 Don't build. Green is Build;
the pale grey majority is Don't build. Relocate is switched off in this build (decision of 8 Dec), so don't promise it.

### 1:00–2:00 · One Build cell, `8860885007fffff`

Select it. Read from the card:

- **Why:** high need, low accessibility, no qualified site of any class in the cell.
- **Need:** car 81 – 123 – 197 kWh/day (P10 – P50 – P90). "This is a range, not one number."
- **Stability:** same verdict in 100% of demand draws.
- **Confidence: low.** Say it before a judge asks: "Low because the register is incomplete. Nothing is listed here,
  and we cannot prove that no charger exists. That is why the next action is a site check."
- **Indicative configuration:** 1–2 ports at 50 kW (car), 6–13 ports at 7.4 kW (low power).
- Scroll to **Ranked candidate sites**. "Each column is a criterion's contribution. An empty cell is a missing factor,
  not a zero."

### ✂ 2:00–2:40 · One Don't-build cell with a conflict, `8860884007fffff`

Select it. Read from the card:

- **Verdict:** Don't build, need P50 only 3 kWh/day for car. Confidence high, stability 100%.
- **Conflict: "Rule requires a station, demand does not justify one."**

> "The national density rule says this square should have a station. Our demand model says need here is only about
> 3 kWh/day, below the city's low-need cut-off. We do not hide that disagreement. We flag it for a planner to decide."

### 2:40–3:30 · ③ Check a site

Enter the Build cell's centre, **18.52571, 73.87579**, as a proposed PM E-DRIVE site.

> "Before money is committed, a planner checks a proposed site. Same evidence, same verdict: Build here, the national
> rule check finds no listed station, and nothing conflicts."

(Checked 7 Dec: Build; rule check "No listed station"; no conflict. Re-check on the frozen build.)

### 3:30–3:50 · Download the brief

Back on **② Where to build** with the Build cell selected, click **Download decision brief** and open the file.

> "This is what a planner takes into a meeting: the verdict, the numbers, the unknowns and the next action."

### ✂ 3:50–4:30 · ④ Evidence

> "Everything behind the map is on one page: source table, the evidence-tier shares, de-duplication precision 0.90 and
> recall 0.83 on 275 labelled pairs, demand back-tests, and every modelling assumption, listed."

Point to **Data integrity** (all checks pass), then scroll to **Modelling assumptions**. "Every assumption is listed with its range and basis."

### 4:30–5:00 · Close on scale (back to ① The gap)

> "We built it for Pune and kept every step national: the same pipeline runs on any district's open data. Pune, then
> Maharashtra, then the national highways."

---

## The 3-minute version

① The gap (30 s) → ② Where to build + Build cell (75 s) → ③ Check a site (45 s) → download the brief (30 s).

---

## Questions to expect, and the honest answer

| Question | Answer (all numbers from `metrics.json`, 3 Dec run) |
|---|---|
| "Are all the inputs measured?" (or "Any placeholders?") | 14 of 18 demand parameters are cited. 4 use a team-set range where no published figure exists (e-2W / e-3W public-share edges, scrappage rate, pilot share), and every parameter is sampled across its range, so the verdicts carry that uncertainty. Open the Evidence page, Modelling assumptions: each range and its basis is listed. |
| "Why is every Build confidence low?" | Open data lists about 1 in 5 chargers (register 54 vs about 252 estimated, completeness ≤ 21%). With supply that uncertain we will not call a Build high-confidence. |
| "How good is the de-duplication?" | Precision 0.90, recall 0.83 on 275 pairs labelled by two people. Pilot-only recall is lower: 0.46 on 33 pairs. |
| "Is the demand model better than naive?" | Not for every segment. e-3W beats naive (WAPE 0.38 vs 0.43); e-2W and car do not (0.20 vs 0.16, 0.24 vs 0.19). Say so. |
| "Why is there no utilisation or Relocate?" | We built it and tested it against the reported 1–5% range: the model gives 123% for cars, because it divides all demand by the few chargers open data lists. That measures the register gap, not utilisation, so we report it on the Evidence page and keep it out of the verdicts instead of tuning it. One config line turns it back on once operators share session data. |
| "How stable are the verdicts?" | Mean stability 0.95 across demand draws. |
| "Can a planner change the cut-offs?" | Yes. On ② Where to build open **Thresholds** and drag **Need: high above this quantile** from 0.67 to 0.80: 76 of 993 car cells change verdict, and the card notes the moved threshold so a screenshot cannot pass as the default. **Press Reset to pipeline defaults afterwards.** |

**Expected use is off in this build** (option B, issue #5): the card and the Screener no longer show an expected-use line.

---

## If something breaks on stage

- Map blank or slow: stay on the card text. The cell selector and the card work without the map tiles.
- App crashes: restart with the command above (about 10 s), or switch to the recorded walkthrough video (Task 14).
- Keep a pre-downloaded brief, `brief_8860885007fffff_2026.html`, on the desktop as a backup for the last step.

## Checked before the demo

- Screener with the Build cell's centre (18.52571, 73.87579), checked 7 Dec on the web dashboard: Build; one new car charger "high (100%)"; rule check "No listed station"; no conflict.

## Still to check in rehearsal

- Locality names for both cells. Confirm them on the map; do not guess them on stage.
- Map tiles with the network off (Task 9, offline check).
