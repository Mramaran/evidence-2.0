# Data collection report, 2026-11-22

Collected on 2026-11-22 (IST) by following `docs/DATA_COLLECTION_PROMPT.md`. Originals are unchanged;
no numbers were estimated. `data/manifest.csv` was NOT updated (not part of the task).

## Files saved

| Path (under `data/raw/`) | Source URL | Size / rows | Licence / terms shown |
|---|---|---|---|
| `vahan/2026-11-22/exports/MH12_2019.xlsx` ... `MH12_2026.xlsx` (8 files) | https://vahan.parivahan.gov.in/vahan4dashboard/vahan/view/reportview.xhtml (page title "VAHAN SEWA\| DASHBOARD") | 9-17 vehicle-class rows x 12 months each; 2026 runs JAN-NOV only | No licence/terms text found on the dashboard. Sister site analytics.parivahan.gov.in has a Copyright Policy: free reproduction if accurate, not misleading, source acknowledged. |
| `vahan/2026-11-22/exports/MH14_2019.xlsx` ... `MH14_2026.xlsx` (8 files) | same | 5-14 rows each; 2026 JAN-NOV only | same |
| `vahan/2026-11-22/exports/state_fuel_till_today.xlsx` | same | 36 states x 36 fuel columns + total | same |
| `vahan/2026-11-22/regional_offices.html` | https://transport.maharashtra.gov.in/1184/Regional-Offices (title "प्रादेशिक कार्यालये - मोटार वाहन विभाग, महाराष्ट्र") | 200,916 bytes | Footer: "© ... सर्व अधिकार सुरक्षित" (all rights reserved), last reviewed 29-10-2026 (as printed). A "terms and conditions" link exists; not read. |
| `vahan/2026-11-22/rto_district_from_page.csv` | same page | 53 rows (see caveat 2) | same |
| `policy/2026-11-22/RS_SQ5_2025-02-03_MoP_annexure_incl_EVCI_Amendment.pdf` | https://www.powermin.gov.in/static/uploads/2025/08/5804f7f17e764f9ba1951183379b8e31.pdf | 73 pages, 1.35 MB | not found |
| `policy/2026-11-22/MoP_EVCI_Guidelines_2024_Amendment_EXTRACT_pp45-46_of_RS_SQ5.pdf` | pages 45-46 of the file above (extract, not the original) | 2 pages | not found |
| `policy/2026-11-22/MoP_Battery_Swapping_Guidelines_2025-01-10.pdf` | https://beeindia.gov.in/WriteReadData/RTF1984/RTF-PDF-20fcf201713eea7c_1783667799.pdf | 3 pages, 1.08 MB | not found |
| `national/2026-11-22/state_station_counts_RS3910.csv` | transcribed from the PDF already in the folder | 37 rows | Parliamentary answer; none printed |
| `national/2026-11-22/PIB_2025-08-01_annexure_doc202581598101.pdf` | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/aug/doc202581598101.pdf | 3 pages, 183 KB | not found |
| `national/2026-11-22/state_station_counts_PIB2025.csv` | transcribed from the PIB PDF | 36 rows | none printed |
| `bee/2026-11-22/UNAVAILABLE.md` | https://evyatra.beeindia.gov.in | n/a | n/a |

## Findings by task

**A (VAHAN MH12 / MH14, 2019-2026).** Dropdown labels: `PUNE - MH12( 25-JAN-2017 )` and
`RTO PIMPRI CHINCHWAD - MH14( 06-FEB-2017 )`. No second MH12 office (no "Pune-2") appears in the VAHAN
dropdown (Maharashtra lists 62 entries with the filter on all offices; only these two matched "pune/pimpri/MH12/MH14").
Settings used: Actual Value, Y = Vehicle Class, X = Month Wise, Calendar Year, Fuel = ELECTRIC(BOV) + PURE EV only,
Vehicle Class and Norms unticked, filter-panel Refresh, then the Excel icon. The workbook title inside each file names
the office and year; files were named from that title. Year totals (sum of the TOTAL column):

| Year | MH12 | MH14 |
|---|---|---|
| 2019 | 997 | 519 |
| 2020 | 1,437 | 1,069 |
| 2021 | 6,139 | 4,377 |
| 2022 | 25,401 | 15,796 |
| 2023 | 33,841 | 17,219 |
| 2024 | 34,394 | 16,319 |
| 2025 | 34,723 | 16,153 |
| 2026 (to Nov) | 47,133 | 20,944 |

**B1.** Options exist: Y-Axis = State, X-Axis = Fuel, Year = "Till Today" (Year Type set to Calendar Year). No fuel
or class filter was applied (X-axis shows every fuel). 36 states, 36 fuel columns.

**D.** EV Yatra host times out from this network. See `bee/2026-11-22/UNAVAILABLE.md`.

**E.** See caveat 3.

**F.** See caveat 2.

**G.** Totals cross-check against the PDF: operational column sums to 22,753 (printed 22,753); "installed in last
five years" sums to 27,737 (printed 27,737); FY columns sum to the printed 314 / 2,344 / 4,658 / 7,649 / 11,246.
A second extraction mode (`pdftotext -raw`) gave the same last two columns for all 37 rows. Printed spellings kept
(Jharkand, Lakshwadeep, Pondicherry). Ladakh (23) and Leh (0) are separate rows. Leh's printed row has
decommissioned = 5 and total = 0, so its operational is 0 as printed. PIB table total 29,277 matches the sum of
its 36 rows. The two tables count different things (OMC-only, operational vs all operators, "installed"); do not mix them.

## Caveats and failures (need a person or a decision)

1. **B2 not done: CAPTCHA.** https://analytics.parivahan.gov.in/analytics/vahanpublicreport?lang=en loads and shows a
   CAPTCHA field next to Apply. A team member must solve it, set State = Maharashtra, Y/X = RTO Wise, fuel/EV type =
   ELECTRIC(BOV) + PURE EV, all years, then download and save as `vahan/2026-11-22/exports/mh_rto_ev.xlsx`.
   (That report also has Active/Archive type filters; say which were used.)
2. **Task F: the page does not state districts.** The table columns are Sr. No., Name of Office, Office code,
   Office Address, Google Maps, phone, email. There is no district column, so `district` is empty in all 53 rows
   (nothing guessed). `office_name` is the Marathi text as printed and `rto_code` is as printed ("MH-12", with hyphen).
   Shared codes: MH-03 (Mumbai East-1 and East-2), MH-04 (Thane-1, Thane-2), MH-12 (Pune-1 and
   "पुणे - २ (वाहन रूपांतरण / बदल)", i.e. Pune-2 vehicle conversion). A few names repeat their own text on the page
   (e.g. Thane-2 four times) and are kept as printed. Addresses mention districts in some rows (e.g. "जि. रायगड"), but that is an address, not a stated service area.
3. **Task E: the standalone amendment PDF is not available.** The beeindia.gov.in link still returns 404
   (also tried `.pdf` lowercase and `www`); powermin.gov.in has no standalone page. The official text exists as an annexure on
   pages 45-46 of the Ministry of Power's Rajya Sabha Starred Question 5 answer (3 Feb 2025). Printed there:
   "No. 12/2/2018-EV (Comp No. 241852)", dated "New Delhi, the 10th January, 2025", subject "Amendment in Guidelines for Installation and Operation of Electric Vehicle Charging Infrastructure-2024 - reg.",
   signed Saket Kumar Sinha, Under Secretary. It amends Clause 4(g) and 4(h), inserts Clause 6(4) and 7(c), and replaces Clause 20(2).
   I did not save anything under the requested name `MoP_EVCI_Guidelines_2024_Amendment.pdf`, because the only copy is an
   extract of a parliamentary document. Rename the extract if the team accepts it.
4. **Task C** is a person step (OCM account and key); nothing was done.
5. **VAHAN notices.** The old dashboard banner says Vahan4Dashboard "will be discontinued after 15 August 2026"
   (it still worked today). Office start dates in the dropdown (25-JAN-2017, 06-FEB-2017) suggest Vahan4 data begins then; 2019 onward is after that.
6. **Clipboard.** The browser pane warned that the VAHAN page wrote to the OS clipboard during scripted clicks. Check it before pasting.
7. **Process note.** My first MH12 2024 export ignored the fuel filter (I had ticked boxes without using the filter panel's own Refresh)
   and was all fuels. It was discarded (kept outside the repo) and re-exported correctly; every saved file was checked for EV-sized totals.
