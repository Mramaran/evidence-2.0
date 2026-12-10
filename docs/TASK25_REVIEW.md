# Task 25 review: cited parameters, rule text and policy notes

Drafted by Claude on 26 Nov 2026. **Status: done 3 Dec 2026.** The 8-item spot-check passed (commit 133465a, GitHub issue #3 closed) and `MOP-2024-URBAN-GRID` is `verified: true`. Sections 2, 3 and 5 were covered by the automated quote check (`scripts/check_task25_evidence.py`, 69 of 69 entries OK) rather than ticked by hand. **10 Dec 2026:** the e-bus and e-goods public-charging shares were cited from sources already saved here (section 4); 4 team assumptions remain and the checker now reports 71 of 71.

Files changed: `config/parameters.yaml`, `config/rules.yaml`, `config/pm_edrive.yaml`, `config/defaults.yaml` (charger kW), spec section 1.

## Verification pass, 2 Dec 2026 (start here)

Claude re-checked its own draft against the saved sources before your review. **Your job is now the 8-item spot-check
below (about 20 minutes), not the whole checklist.** If the spot-check agrees, set `verified: true` in
`config/rules.yaml` and tick the boxes below.

**How it was checked.** Every claim has an entry in `docs/task25_evidence.yaml` with the verbatim quote, the file and
the PDF page. `scripts/check_task25_evidence.py` proves each quote really is on that page and recomputes the cab share
and the pilot share from the raw spreadsheets. Every quote contains the value it supports; for table rows the header row
is quoted too, and which column belongs to which vehicle is read by order (stated in the entry's note). Arithmetic such as
2.5 / 80 = 0.031 is written in the notes, not checked by the script. Because Claude wrote the draft, three separate
agents also re-read the sources for 17 of the 18 demand parameters **without seeing the draft's numbers**
(`docs/task25_blind_read.yaml`; the pilot share was recomputed by the script instead). Every cited number matched their
reading; they disagreed with the draft in two places, listed under "Blind-read disagreements".

| Result | Entries |
|---|---|
| Match | 61 |
| Team assumption (no source, shown on the Evidence page) | 6 |
| Corrected (wording only, no number changed) | 2 |
| Not found | 0 |

**Corrections** (no parameter value changed, so no result changed; pipeline re-run 2 Dec: only the source text in
`assumptions.json` differs, gate PASS):
- `ecar` kWh/km high 0.1285: the draft called 12.85 kWh/100 km the "lowest published Indian car LCA value". It is
  Agarwal (2023)'s value for the Hyundai Kona EV; the review's Table 7 (PDF p.9) lists lower test-cycle values.
  Fixed in `config/parameters.yaml`.
- `standard_kw.car` 50: the draft called 50 kW "the BEE benchmark rating". Table 4 lists CCS-II ratings 50, 100, 240
  and 360 kW but gives benchmark costs only for 50 kW (7.25 lakh) and 100 kW (11.68 lakh); 240 and 360 kW show "-".
  The value rests on Table 1 ("DC 50 kW to 250 kW").
  Fixed in `config/defaults.yaml`.

**Needs your judgement:** `egoods` km/day high = 78. The TERI report contradicts itself about Surat textile
four-wheelers. For about 78 km: Table 4 "Input parameters for TCO analysis" (PDF p.50, "Four-wheeler: 77.8 km",
average across seven zones), the survey text (PDF p.46, mini trucks 78 km, pick-ups 96 km) and the roadmap (PDF p.100,
"4W-78KM"). For about 38 km: Table 3 "Inputs for the different use cases studied in the TCO" (PDF p.85, 38.49 km) and the
prose on the same page ("lowest from Surat for four-wheelers (38 km)"). Both sides are TCO inputs. We kept 78. If you
think 38.49 is right, the high edge would drop to 71 (Bengaluru).
**Decided 3 Dec:** the reviewer chose 78. No change.

**Blind-read disagreements and how they were settled** (by reading the page text with `pdftotext`, both modes):
- b7, `ecar` kWh/km high: the agent found that Table 7 (PDF p.9) has lower values than 12.85 kWh/100 km. The number
  stands (it is Agarwal 2023's value, PDF p.31); the description was wrong and is corrected above.
- c3, `egoods` km/day high: the agent found the 78 km / 38.49 km contradiction inside the TERI report. Not settled by
  us: it is the judgement item above.

**Page numbers.** The evidence file uses PDF page numbers (what a PDF viewer shows). This checklist sometimes cites
printed page numbers, which can be 1–2 lower (for example ICCT25 printed p.30 = PDF p.31).

### Spot-check (open the PDF at the page, find the quote)

- [x] **MoP rule wording**: `MoP_EVCI_Guidelines_2024.pdf`, PDF p.7: "Urban Areas: By FY 2030, there will be at least
  one charging station within a 1 km x 1 km grid in urban areas as notified by respective state governments."
- [x] **Car energy use**: `ICCT_IITR_Car_LCA_Review_India_2025-06.pdf`
  - PDF p.31: "Agarwal (2023) modelled the same vehicle as a representative BEV but reported a much lower energy
    consumption value of 12.85 kWh/100 km."
  - PDF p.9, Table 7 (MJ/km): Bieker (2021) row, SUV BEV column = 0.3; Bieker (2021) Hatchback BEV = 0.4;
    Abdul-Manan et al. (2022) SUV BEV = 0.4; Agarwal (2023) SUV BEV = 0.4.
- [x] **Corrected**: `PM_EDRIVE_EV_PCS_Operational_Guidelines_2025-09-26.pdf`, PDF p.5 ("DC 50 kW to 250 kW") and
  Table 4 on PDF p.6.
- [x] **Judgement**: `TERI_Urban_Freight_Electrification_Part_II_2020.pdf`, PDF p.50 ("Four-wheeler: 77.8 km") against
  PDF p.85 (38.49 km).
- [x] **Column by order**: `Lok_Sabha_SQ227_2026-08-04_FAME_PM_EDRIVE.pdf`, PDF p.2, Table-3: "No proposal received"
  sits in the Maharashtra column of "EV chargers allocated" (cells in header order Karnataka 1,571; Bengaluru
  "Allocation not made city wise"; Maharashtra "No proposal received"; Jalgaon "-").
- [x] **Random 1**: `PM_EDRIVE_EV_PCS_Operational_Guidelines_2025-09-26.pdf`, PDF p.5: subsidy on benchmark "or the
  actual costs, whichever is lower."
- [x] **Random 2**: `ICCT_LCV_Fuel_Consumption_India_2024-11.pdf`, PDF p.14, Table 4: Tata Ace EV 21.3 kWh, 154 km.
- [x] **Random 3**: `NITI_EV_Charging_Handbook_2021.pdf`, PDF p.41: E-2W row 40 km/day, 2.5 kWh, 80 km.

The three random entries were drawn with `random.Random(20261202)` from the 57 other quoted matches.
Re-run the checker after any edit: `.venv/bin/python scripts/check_task25_evidence.py` (must end "71 of 71 entries OK" since 10 Dec).

## 1. MoP urban-grid rule (`config/rules.yaml`)

Source: `data/raw/policy/2026-11-22/MoP_EVCI_Guidelines_2024.pdf`, page 7, Clause 11(1)(a).

- [x] Wording matches: "By FY 2030, there will be at least one charging station within a 1 km x 1 km grid in urban areas as notified by respective state governments."
- [x] Clause 11 opens with "may be adopted", so the rule is advisory. The dashboard should not call a square "non-compliant" in a legal sense.
- [x] Date: the covering letter says the guidelines take effect from issue, 17 Sep 2024.
- [x] The 10 Jan 2025 amendment (`..._Amendment_EXTRACT_pp45-46...pdf`) changes Clauses 4(g), 4(h), 6(4), 7(c) and 20(2), and does not touch Clause 11.
- [x] **When all four boxes are ticked, set `verified: true` in `config/rules.yaml`.** Done 3 Dec 2026 (commit 133465a).

## 2. PM E-DRIVE notes (`config/pm_edrive.yaml`)

Source: `PM_EDRIVE_EV_PCS_Operational_Guidelines_2025-09-26.pdf`, Table 2 (pp. 3–4).

- [ ] Category A: Govt. premises, 100% upstream + 100% EVSE, free public access required.
- [ ] Category B: public sector OMC outlets, municipal parking, railway/metro/STU bus stations etc.: 80% upstream + 70% EVSE.
- [ ] Category C: everything else (streets, malls, markets): 80% upstream.
- [ ] Category D: battery swapping/charging stations: 80% upstream.

## 3. Charger power (`config/defaults.yaml`)

- [ ] `low_power_max_kw: 12`: PM E-DRIVE Table 1 ("Up to 12 kW" for e-2W/e-3W) and MoP Annexure I. **Unchanged.**
- [ ] `standard_kw.low_power` **3.3 → 7.4**: MoP Clause 12(1), operators "will preferably provide a minimum 7.4 kW AC or DC EV chargers".
- [ ] `standard_kw.car` **60 → 50**: PM E-DRIVE Table 1 (e-4W CCS-II "DC 50 kW to 250 kW"). (Draft also said "Table 4 (BEE benchmark rating 50 kW)"; corrected 2 Dec: Table 4 gives CCS-II benchmark costs for 50 and 100 kW only.)
- [ ] `standard_kw.heavy` 120: PM E-DRIVE Table 1 footnote, "minimum 120 kW" per gun. **Unchanged.**

## 4. Demand parameters (`config/parameters.yaml`)

Each value in the table below is cited unless it is in *italics*, which marks a team assumption. 14 of the 18 parameters are now fully cited (e-bus and e-goods public share were cited on 10 Dec 2026). The 4 that still contain an assumption stay flagged on the Evidence page.

| Parameter | low / mode / high | Where to check |
|---|---|---|
| e2w km/day | 25 / 40 / 75 | WRI20 ("less than 25 km" private; commercial modelled at 75); HB21 p.41 table |
| e2w kWh/km | 0.0175 / 0.031 / 0.032 | WRI20 (57 and 31 km/kWh); HB21 p.41 (2.5 kWh, 80 km) |
| e2w public share | *0.05* / 0.10 / *0.20* | HB21 p.40 Step 4, "10% of their charging needs" |
| e3w km/day | 51 / 120 / 160 | TERI20 Table 4 (PDF p.50, 50.78 km); HB21 p.41; CEEW25 ("between 100 and 160 km") |
| e3w kWh/km | 0.053 / 0.070 / 0.070 | Mahindra Treo page (7.4 kWh, 139 km ARAI); HB21 p.41 (7 kWh, 100 km) |
| e3w public share | *0.10* / 0.20 / *0.40* | HB21 p.41, Step 4–7 table, 20% |
| ecar km/day | 40 / 43.9 / 100 | HB21 p.41 personal 40, commercial 100; mode weighted by Pune cab share 6.44% |
| ecar kWh/km | 0.097 / 0.098 / 0.1285 | HB21 p.41 (30.2/312, 21.2/181); ICCT25 p.30 (12.85 kWh/100 km) |
| ecar public share | 0.10 / 0.11 / 0.25 | HB21 p.41 personal 10%, commercial 25%; mode weighted by cab share |
| ebus km/day | 148 / 200 / 225 | ICCT26 (median 148 km); ICCT24 (6,000 km/month); ICCT22 p.10 (PMPML "225 assured kilometers") |
| ebus kWh/km | 0.8 / 1.0 / 1.3 | ICCT24 table of tender upper limits |
| ebus public share | 0 / 0 / 0 | HB21 PDF p.26 (fleet charging "for captive use is considered private"); ICCT26 PDF p.14 ("All buses are served by depot-based DC fast chargers"). Cited 10 Dec |
| egoods km/day | 46 / 71 / 78 | TERI20 PDF pp.80, 36, 50 |
| egoods kWh/km | 0.138 / 0.20 / 0.268 | ICCT24L Table 4 (Ace EV, Switch IeV4); ICCT26 p.12 ("0.20 kWh/km") |
| egoods public share | 0 / 0.30 / 0.30 | Low ICCT26 PDF p.17 (trucks charge at "the depot or a fixed charging point"); mode/high ICCT25T PDF p.9 ("the remaining 30% at public chargers"). Cited 10 Dec |
| efficiency | 0.85 / 0.90 / 0.90 | ICCT25 p.10 ("15% charging losses"); ICCT26 Table A3; ICCT25T p.8 |
| scrappage rate | *0.02 / 0.04 / 0.06* | No annual rate published; only lifetimes (bus 12 y and trucks 15 y: ICCT HDV LCA 2024, p.4; bus 10 y: NITI/RMI 2019, p.28) |
| pilot share | 0.515 / *0.70* / *0.90* | Census 2011 PCA, District Pune (codes 27-521, 802814, 802811) |

How the derived values were made:
- **Cab share 6.44%.** Our VAHAN class exports for MH12 and MH14, 2019–2026, list 29,665 MOTOR CAR, 2,040 MOTOR CAB and 1 MAXI CAB. The ecar modes are the Handbook's personal and commercial values, weighted 93.56% / 6.44%.
- **kWh/km from rated range.** Battery kWh ÷ rated range is a test-cycle figure, so real-world use is higher; ICCT25 gives factors of 1.34–1.46. These values lean low.
- **Pilot share low edge.** PMC + PCMC is 51.5% of Pune district's population. The fleet comes from MH12 + MH14, which cover less than the whole district, so the true share is at least this. As a cross-check, GHSL 2025 gives 56.4%.

**Offline copies:** every source in this checklist (the PDFs, web pages, Census file, Lok Sabha answer, PIB releases and news articles) is saved unchanged in `data/raw/citations/2026-11-26/` and registered in `data/manifest.csv` (21 files). The policy PDFs for sections 1–3 are in `data/raw/policy/2026-11-22/`. You get both folders with the shared `data.zip`.

Sources (all opened and read on 25–26 Nov 2026):
- **HB21**: NITI Aayog, MoP, DST, BEE, WRI India, *Handbook of EV Charging Infrastructure Implementation* v1 (2021). https://niti.gov.in/sites/default/files/2023-02/EV_Handbook_Final_14Oct.pdf
- **WRI20**: WRI India, *Powering India's Shift to Electric Mobility: Two-Wheelers* (21 Oct 2020). https://wri-india.org/node/41653
- **CEEW25**: CEEW, *India's EV Revolution is on 3 Wheels* (29 Aug 2025). https://www.ceew.in/node/4654
- **TERI20**: TERI, *Road Map for Electrification of Urban Freight in India, Part II* (2020). https://www.teriin.org/sites/default/files/2020-12/Report_PART-II_0.pdf
- **ICCT22**: ICCT, *Electric Buses in Maharashtra* (Sep 2022). https://theicct.org/wp-content/uploads/2022/08/Maharashtra-e-buses_FINAL.pdf
- **ICCT24**: ICCT blog, *First 3,825 electric buses under PM-eBus Sewa* (5 Nov 2024). https://theicct.org/emissions-reduction-and-benefits-of-the-first-3825-electric-buses-under-pm-ebus-sewa-nov24
- **ICCT24L**: ICCT, *Fuel Consumption from LCVs in India FY2021–22 to 2023–24* (Nov 2024). https://theicct.org/wp-content/uploads/2024/10/ID-238-–-LCV-FC-India_final.pdf
- **ICCT25**: ICCT and IIT Roorkee, *Review of GHG LCAs of Passenger Cars in India* (Jun 2025). https://theicct.org/wp-content/uploads/2025/05/ID-364-–-high-Systematic-LCA-working-paper-A4-70148-DIGITAL.pdf
- **ICCT25T**: ICCT, *Charging Infrastructure for India's Battery Electric Trucks by 2050* (Aug 2025). https://theicct.org/wp-content/uploads/2025/08/ID-434-–-high-India-charging-requirements-working-paper-A4-50199-v4.pdf
- **ICCT26**: ICCT, *Electrifying Urban Public Fleets: Indore* (Oct 2026). https://theicct.org/wp-content/uploads/2026/10/ID-710-–-Urban-fleets-Indore_report_final-v3.pdf
- **Mahindra Treo**: https://mahindralastmilemobility.com/treo (accessed Nov 2026)
- **Census 2011 PCA, District Pune**: https://censusindia.gov.in/nada/index.php/catalog/6712

## 5. News figures (spec section 1)

| Claim | Result | Source |
|---|---|---|
| PMC paused expansion "50 to 82" | **Reworded**: 82 planned, about 40 installed, low use; pause only "reported" | FPJ 4 May 2025; Convergence-Now 17 Apr 2026. "About 50" removed (its only source returned an error and could not be read) |
| PCMC tender no bidders ×4 | **Reworded**: cancelled four times, latest round no bids | FPJ 4 Aug 2026 |
| Utilisation 1–5% | News only | Autocar Professional 1 Sep 2026 (Rubix report) |
| 72,300 chargers, ₹2,000 crore | **Primary** | PIB 11 Sep 2024 (22,100 + 1,800 + 48,400; total is our sum); Gazette S.O. 4259(E) para 30 |
| 6,562 sanctioned, none deployed | **Primary**, wording corrected to "allocated … none installed" | Lok Sabha SQ 227, 04.08.2026, Table-3. Maharashtra: "No proposal received" |

- [ ] Reviewer agrees with the new wording in spec section 1.

## 6. Effect on the Pune results (pipeline re-run 26 Nov 2026)

| Metric | Before | After |
|---|---|---|
| Placeholder parameters | 18 | 6 |
| City-wide expected use 2026, car | 155% | 123% |
| City-wide expected use 2026, low power | 23,090% | 23,987% |
| Verdicts: don't build / build / verify first / upgrade | 2,354 / 916 / 500 / 202 | 2,366 / 915 / 500 / 191 |
| Mean verdict stability | 0.945 | 0.941 |
| Most influential inputs | public share e2w, e3w, ecar | public share e3w, e2w; ecar km/day |

Expected use is still far above the 1–5% range. This is for the 4 Dec decision (Task 26); no parameter was chosen to move it.
