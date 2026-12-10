# EVidence 2.0: team tasks to assign

Status as of **3 Dec 2026**. Code is on the `build/pipeline` branch. Grand Finale: **16–18 Dec 2026, IIT Bombay**.
Only work that needs a person (or a team decision) is listed here. Fill in the **Owner** column and share.

| # | Task | Owner | Due | Time | Needs |
|---|---|---|---|---|---|
| 1 | ~~Label duplicate pairs, annotator **A**~~ **Done** | | 30 Nov | ~45–60 min | Laptop, browser, internet |
| 2 | ~~Label duplicate pairs, annotator **B**~~ **Done** | | 30 Nov | ~45–60 min | Laptop, browser, internet |
| 3 | ~~Post the data-gate summary to the team~~ **Done 8 Dec: posted on issue #1; paste into the team chat too** | Team lead | Now | 5 min | — |
| 4 | ~~Check two RTO → district rows (MH03, MH43)~~ **Done 8 Dec: both mappings confirmed** | | 30 Nov | 10 min | Knows Mumbai / Navi Mumbai |
| 5 | Retry the VAHAN Maharashtra RTO export (optional) | | Any early morning | 15 min | Browser, solves a CAPTCHA |
| 6 | ~~Spot-check the Task 25 verification (8 items), then set `verified: true`~~ **Done** | | 2 Dec | ~20 min | Opens PDFs at given pages |
| 7 | ~~Expected-use decision meeting (Task 26)~~ **Decided 8 Dec: option B (issue #5)** | Whole team | **4 Dec** | 30 min | — |
| 8 | ~~NormCheck hand audit: 30 grid squares (Task 26)~~ **Done 8 Dec: agreement 18 of 30 (issue #4)** | | 8 Dec | 1–1.5 h | Laptop, maps; sheet in `data/labels/` |
| 9 | ~~Offline dashboard check~~ **Done on the dev laptop (7 Dec)**; repeat on the presentation laptop | | 6 Dec | 20 min | Laptop with the repo and data |
| 10 | Ask the portal about finale slot length and uploads | Team lead | This week | 10 min | Portal login |
| 11 | Slides (outline drafted: `docs/SLIDES_OUTLINE.md`) | | 10 Dec | 3–4 h | — |
| 12 | Demo script (5 min, cuttable to 3): draft in `docs/DEMO_SCRIPT.md` | | 10 Dec | 1 h | — |
| 13 | Freeze the build: tag `finale` | Team lead | **12 Dec** | 5 min | — |
| 14 | Record the Pune walkthrough video | | 13 Dec | 1 h | Screen recorder |
| 15 | Two full rehearsals, network off, cold start | Whole team | 14–15 Dec | 2 × 30 min | Presentation laptop |
| 16 | Backups: repo + `data/` on a second laptop and a USB drive | | 15 Dec | 20 min | USB drive |
| 17 | Share the `data/` folder with the team (not in git) | Team lead | This week | 15 min | Drive link |

---

## 1–2. Label duplicate pairs (two people, independently)

**Why:** this measures how accurately our system detects the same charger listed twice. The 30 Nov gate needs at least 150 pairs labelled by both people; we have 300.

**Steps**
1. On GitHub, branch `build/pipeline`, download two files:
   - `tools/labeller.html`
   - **your own** sheet: annotator A takes `data/labels/pairs_to_label_annotator_A.csv`, annotator B takes `data/labels/pairs_to_label_annotator_B.csv`.
   Do not open the other person's file or discuss answers until both are done.
2. Double-click `labeller.html` to open it in Chrome. Click **Open my CSV** and choose your sheet.
3. For each pair: are records **A** (red pin) and **B** (blue pin) the **same physical charging site**?
   Press **1** = same site, **0** = different sites. It moves to the next pair.
   - Names are often blank: use the satellite map. Same building, fuel station, mall or parking lot = **1**. Different premises, even next door = **0**.
   - Press **S** to switch satellite / street map. "0 m (pins overlap)" means both records sit at exactly the same point.
   - Not sure? Give your best guess. Disagreements between the two of you are fine; they are reported separately.
4. Answers save automatically in your browser; you can stop and continue later (same browser, same file).
5. When it shows **300 of 300 labelled**, click **Download labelled CSV**. Send that file to the team lead. Don't open or edit it in Excel first.

**Done when:** both labelled files are back. Claude then combines them (`scripts/merge_labels.py`), re-runs the pipeline and the gate, and reports precision and recall.

**Done 2 Dec.** Both sheets came back complete (300 of 300 each); merged into `data/labels/pairs.csv`. The annotators agree on 275 pairs (κ 0.83). Matching on the 275 agreed pairs: precision **0.90**, recall **0.83** across India; Pune alone (33 pairs, 13 true) 0.86 / 0.46. These include a matcher rule added on 2 Dec after looking at the same labels, so quote them as in-sample: see `docs/decisions/2026-12-02-bare-record-match.md`.

## 3. Post the data-gate summary

Post this in the team channel:

> **30 Nov data gate: PASS** (`python -m evidence.gate`, run 2 Dec). Register tiered: yes. Pairs labelled by both annotators: 300 (needed 150). Demand baseline runs: yes.
> Duplicate matching, 275 agreed pairs: precision 0.90, recall 0.83 across India; Pune 0.86 / 0.46 on 33 pairs (small sample; in-sample after a 2 Dec matcher rule, see `docs/decisions/2026-12-02-bare-record-match.md`).
> Still unavailable: BEE charger list. VAHAN RTO-wise Maharashtra EVs obtained 10 Dec from the VAHAN dashboard (61 offices, no CAPTCHA).
> Task 25 (cited parameters and rule text): done 3 Dec. All 69 quotes checked against their pages, 8-item human spot-check passed, MoP urban-grid rule marked verified (GitHub issue #3, closed).
> Open this week: MH03/MH43 check (#4), expected-use meeting 4 Dec (#7), NormCheck audit by 8 Dec (#8).

## 4. Check two RTO → district rows

**Done 8 Dec.** Both mappings kept, `CHECK` notes replaced in `config/mh_rto_district.csv`. MH03 is registered as "Mumbai (East) - Ghatkopar" and serves the eastern suburbs (Kurla to Mulund, Mumbai Suburban district), although its office is at Wadala in Mumbai City. MH43 (Vashi) serves the NMMC area in Thane district; the Raigad side of Navi Mumbai (Panvel, Kharghar, Kamothe, Kalamboli, Taloja) registers at MH46, already mapped to Raigad. Sources are RTO listing sites and Wikipedia, not a Transport Department notification. The mapping is used only once the RTO-wise VAHAN export exists.

File: `config/mh_rto_district.csv`. Rows marked `CHECK`:
- **MH03 (Mumbai East):** office is in Mumbai City but serves the eastern suburbs. Currently mapped to **Mumbai Suburban**. Correct?
- **MH43 (Vashi, Navi Mumbai):** mapped to **Thane**; Navi Mumbai also extends into Raigad. Correct?
Reply "OK" or the correct district; Claude updates the file.

## 5. Retry the VAHAN Maharashtra RTO export (optional)

It failed on 25 Nov with "504 Gateway Time-out". Try once, early morning:
1. Open https://analytics.parivahan.gov.in/analytics/vahanpublicreport?lang=en
2. Leave the four Active/Archive switches on. Year: Calendar Year **2025** to **2026** (click the boxes, pick from the picker). State: **Maharashtra**. Fuel: **ELECTRIC(BOV)** and **PURE EV**. Click the **Apply** at the bottom of the left panel.
3. Y-Axis **RTO Wise**, X-Axis **Total Consolidated**, type the CAPTCHA, **Apply**.
4. If a table appears, download the Excel and send it. If it times out again, stop; it's recorded as unavailable.
Details: `data/raw/vahan/2026-11-25/MH_RTO_UNAVAILABLE.md`.

## 6. Review the cited parameters and rule text (Task 25)

**Draft ready (26 Nov):** work through the checklist in `docs/TASK25_REVIEW.md`. It covers the MoP rule wording, the PM E-DRIVE category notes, the charger kW values, all 18 demand parameters with their sources, and the news figures in spec section 1. 12 parameters are fully cited; 6 stay marked as team assumptions (that's allowed and visible on the dashboard).
**Your job (updated 2 Dec):** Claude has checked every claim against the sources (quotes proven by a script, demand parameters re-read blind by separate agents). Open `docs/TASK25_REVIEW.md` at the new top section "Verification pass, 2 Dec 2026" and do its 8-item spot-check (~20 min), including one judgement call on a TERI figure. If you agree, set `verified: true` in `config/rules.yaml`.

**Done 3 Dec.** Spot-check passed (item 2 reworded to facts only; item 4: 78 km kept). `MOP-2024-URBAN-GRID` is `verified: true` (commit 133465a); the 1–5% range is now labelled "reported range (industry estimates, 2026)" (commit a2c51b9). GitHub issue #3 closed.

## 7. Expected-use decision meeting (4 Dec)

**Meeting pack ready (3 Dec):** read `docs/decisions/2026-12-04-expected-use.md` before the meeting (5 min). It has the numbers, what each option changes (from a real fallback run: 166 Upgrade cells become Don't build, nothing else moves) and the decision form. Current numbers: city-wide expected use is far above the reported 1–5% range (car 123%, low power 23,987% after the Task 25 cited parameters); open data lists only ~1 in 5 chargers, but that alone does not explain it. Decide as a team: keep expected use and the "Relocate" verdict, or switch to the fallback in spec section 13 (drop them). **Do not tune parameters to move the number.** Write the decision and the numbers in `docs/decisions/2026-12-04-expected-use.md`.

**Also decide (5 min):** the duplicate labels counted "same mall or building" as the same site, but the matcher keeps different operators at one premises apart on purpose (a site's capacity is its largest record, not a sum). 7 of the 8 Pune misses are that case. Report the metric as it is with this explanation, or relabel those pairs as "same premises, different installation"? Details: `docs/decisions/2026-12-02-bare-record-match.md`.

## 8. NormCheck hand audit (30 squares)

**Why:** the rule check says, for every 1 km × 1 km square of Pune, whether it has a public charging station. This measures how often a person looking at the map agrees.

**Sheet ready (2 Dec):** `data/labels/normcheck_to_audit.csv` (made by `scripts/make_normcheck_sheet.py`, seed recorded in the script) and `data/labels/normcheck_to_audit.kml` with the square outlines. Our answer for each square is deliberately not in the sheet.

**Steps**
1. Open https://www.google.com/mymaps, create a map, **Import** `normcheck_to_audit.kml`. Each square shows as a red outline named by its `square_id`.
2. For each row, open `map_link` (Google Maps searching "EV charging station" at the square's centre) and compare with the outline. Check the satellite view and the listing's photos and recent reviews. `listed_in_register` shows what our open data lists in that square, often nothing.
3. Write one value in `manual_result`:
   - `pass`: at least one public charging station inside the square that appears to be operating.
   - `fail_no_listed_station`: no public charging station found inside the square.
   - `unknown`: something is there but you can't tell whether it's public or working, or the map is unclear.
   Add anything useful in `notes` (what you found, where).
4. Save the filled sheet as **`data/labels/normcheck_audit.csv`** (that's the name the pipeline reads; don't save a half-filled sheet under that name) and send it to the team lead. Claude re-runs the pipeline so `normcheck_agreement` appears on the Evidence page.

## 9. Offline dashboard check

**Done 7 Dec on the dev laptop (web dashboard, `python -m webapp`).** The server was started inside a sandbox with no
outside network: cold start to first answer 1.1 s; every page and API call answered; threshold re-run 76 of 993 at need
0.80; brief downloads with no external links. In the browser, every page, layer, class/year switch, all three sliders,
reset, the legend filter, cell search, the brief button and a screener map click were exercised: about 140 requests,
all to localhost, no console errors. Fonts are bundled; the maps use no basemap tiles.
Still to do: repeat once on the **presentation laptop** with Wi-Fi physically off (this is what Task 15 rehearses).

Turn off Wi-Fi. Run `streamlit run app/Home.py`. Open every page, move each slider, select a cell, download a brief. Note anything missing (map, icon, font) or broken.

## 10–16. Finale preparation

- **10:** In the portal's Doubts section, ask: how long is the finale slot, and must the video or methodology document be uploaded before 16 Dec?
- **11 Slides:** problem; the Pune question; live demo; measured numbers; "Round 1 roadmap → what we built → what changed and why"; scalability roadmap; disclosure of every AI tool, library, dataset and framework (see `docs/DISCLOSURE.md`). Credit Open Charge Map (CC BY 4.0) and OpenStreetMap (ODbL).
- **12 Demo script:** India overview → Pune map → one Build cell → one Relocate or Don't-build cell with a conflict flag → move a threshold → Evidence page → export a brief.
- **13:** 12 Dec freeze, tag the commit `finale`. Only fixes after this.
- **14:** record the walkthrough from the frozen build.
- **15:** rehearse twice on the presentation laptop with the network off, from a cold start.
- **16:** copy the repo and `data/` (including `data/processed/`) to a second laptop and a USB drive.

## 17. Share the data folder

`data/raw/` and `data/processed/` are not in git (too large). Zip `data/` and share it by drive link so every teammate can run the pipeline and the dashboard.

---

**Claude prepares, the team reviews:** Task 25 drafts (#6), the NormCheck audit sheet (#8), the methodology document, a slide outline and the demo script draft (#11–12), combining the labels and re-running the gate (#1–2).
