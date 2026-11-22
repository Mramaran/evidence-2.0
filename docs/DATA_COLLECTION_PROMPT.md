# Data collection: prompt for a browser-capable model

Use this with a model that can drive a web browser (for example Claude in Chrome). Copy everything
inside the "Prompt" block. Steps marked **[PERSON]** must be done by a team member: the model must
stop and ask. Everything here was checked on 22 Nov 2026; sites change, so the model must report what
it actually saw.

Already collected (do not repeat): OpenStreetMap layers, PMC/PCMC boundaries, state and district
outlines, GHSL population, the main policy PDFs, Rajya Sabha USQ 3910 PDF. See `data/manifest.csv`.

---

## Prompt

```
You are helping an Indian hackathon team collect PUBLIC data for an EV-charging planning tool piloted
in Pune (Pune Municipal Corporation = RTO MH12, Pimpri-Chinchwad Municipal Corporation = RTO MH14).
Today's date is <TODAY, YYYY-MM-DD>. Use it as <DATE> in every folder name below.

RULES (follow all of them)
1. Never invent, estimate or fill in numbers. If a value is not on the page, leave it out and say so.
2. Save every downloaded or exported file UNCHANGED. Name it clearly. Never edit an original file.
3. Stop and ask me (the person) for: creating any account, entering any password, any CAPTCHA,
   accepting terms, or anything that asks for payment or personal details. Do not try to solve CAPTCHAs.
4. Never write an API key into any file, folder name, URL you save, or your report.
5. Do not scrape hidden/back-end URLs or bypass a site that blocks you. If a site does not load,
   record exactly what happened (time, error text) and move on.
6. For every file, note: source URL, the page title, the date shown on the page (if any), and the
   licence or terms text shown on the site (or "not found").
7. At the end, give me a report: a table of files saved (path, source URL, rows/size, licence) and a
   list of everything that failed or needs me.

TASK A — VAHAN monthly EV registrations for MH12 and MH14  (MOST IMPORTANT)
Site: https://vahan.parivahan.gov.in/vahan4dashboard/vahan/view/reportview.xhtml (no login).
For EACH office (Pune MH12; Pimpri-Chinchwad MH14) and EACH calendar year from 2019 to <current year>:
  - Type: Actual Value
  - State: Maharashtra; then RTO: the Pune office (MH12) or the Pimpri-Chinchwad office (MH14).
    Write down the exact RTO label shown in the dropdown. If a second MH12 office appears
    (e.g. "Pune-2 vehicle conversion"), export it too and say so.
  - Y-Axis: Vehicle Class.  X-Axis: Month Wise.  Year Type: Calendar Year.  Year: the year.
  - Left filter panel, Fuel: tick ONLY "ELECTRIC(BOV)" and "PURE EV". Leave Vehicle Class and Norms unticked.
  - Click the Refresh button, wait for the table, then use the Excel/export icon above the table.
    If there is no export icon, copy the whole table exactly into a CSV.
  - Save as data/raw/vahan/<DATE>/exports/<RTO>_<YEAR>.xlsx (or .csv), e.g. MH12_2024.xlsx.
If the old dashboard is gone, use the new Public Report at
https://analytics.parivahan.gov.in/analytics/vahanpublicreport?lang=en — it has a CAPTCHA: [PERSON]
solves it. It has an "RTO Wise" axis and CSV/XLSX download buttons that appear after the report runs.

TASK B — State-wise and Maharashtra RTO-wise EV totals (cumulative, all years)
B1. State-wise: same VAHAN site, State = All, Y-Axis = State, X-Axis = Fuel, Year = Till Today
    (check that these options exist; report what you used). Save the export unchanged as
    data/raw/vahan/<DATE>/exports/state_fuel_till_today.xlsx.
B2. Maharashtra RTO-wise: on the new Public Report (CAPTCHA = [PERSON]) choose State = Maharashtra,
    one axis = RTO Wise, EV type/fuel = ELECTRIC(BOV) + PURE EV, all years. Save unchanged as
    data/raw/vahan/<DATE>/exports/mh_rto_ev.xlsx. If not possible, say why.

TASK C — Open Charge Map (OCM) API key  [PERSON]
The person creates a free account at https://openchargemap.org, signs in, opens
My profile > My apps > "Register An Application", and keeps the API key private.
The model does NOT create the account and does NOT see or store the key. (Downloading with the key
is done by the script in the "OCM download" section of docs/DATA_COLLECTION_PROMPT.md.)

TASK D — BEE EV Yatra charging-station list
Open https://evyatra.beeindia.gov.in (it may only work from an Indian network).
Look for an official download (CSV/Excel) or documented API of public charging stations, and its terms
of use. If an official file exists, download it unchanged to data/raw/bee/<DATE>/.
If not, do NOT scrape. Write data/raw/bee/<DATE>/UNAVAILABLE.md saying what you tried, when, and what
you saw (screens, error text).

TASK E — Ministry of Power amendment PDF
Find the official amendment (about 10 January 2025) to the "Guidelines for Installation and Operation of
Electric Vehicle Charging Infrastructure-2024", on beeindia.gov.in or powermin.gov.in.
(The link https://beeindia.gov.in/sites/default/files/Amendment_in_EVCI_Guidelines.PDF returned 404.)
Save it unchanged to data/raw/policy/<DATE>/MoP_EVCI_Guidelines_2024_Amendment.pdf and report its
date and file number as printed in it.

TASK F — Maharashtra RTO code -> district table
Open the official page https://transport.maharashtra.gov.in/1184/Regional-Offices and copy, for every
office, the RTO code (e.g. MH12) and the district it serves, exactly as the page shows. Do not guess a
district that the page does not state. Save the page as data/raw/vahan/<DATE>/regional_offices.html
(unchanged) and the table as data/raw/vahan/<DATE>/rto_district_from_page.csv with columns
rto_code,district,office_name. Note offices that share a code (MH12 appears twice).

TASK G — Official state-wise station count table (transcription; a person decides which one to use)
The PDF is already at data/raw/national/2026-11-22/RS_USQ3910_2026-03-27_state_OMC_charging_stations.pdf
(Rajya Sabha unstarred question 3910, Ministry of Heavy Industries, answered 27.03.2026, data as on
01.03.2026; it counts oil-company stations only). Transcribe its annexure (pages 3-4) exactly into
data/raw/national/<DATE>/state_station_counts_RS3910.csv with columns:
state,stations,as_of,source_ref   (stations = the "operational" column; as_of = 2026-03-01;
source_ref = "Rajya Sabha USQ 3910, answered 27.03.2026, MHI").
Keep 'Ladakh' and 'Leh' as separate rows exactly as printed; do not add or merge rows. Then re-check
every number against the PDF a second time and report any you are unsure of.
Optionally also find the all-operator table in the PIB annexure of 1 Aug 2025:
https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/aug/doc202581598101.pdf — download
unchanged and transcribe the same way to state_station_counts_PIB2025.csv (as_of = 2025-08-01).
```

---

## After the model finishes

### OCM download (run by a person, with the key in an environment variable)

```bash
export OCM_API_KEY='...'   # paste in your own terminal; never commit it
D=data/raw/ocm/$(date +%F); mkdir -p "$D"; last=0; n=1
while :; do
  f="$D/page_$(printf %03d $n).json"
  curl -sSf -H "X-API-Key: $OCM_API_KEY" -A "evidence-hackathon" \
    "https://api.openchargemap.io/v3/poi/?output=json&countrycode=IN&maxresults=1000&compact=false&verbose=false&sortby=id_asc&greaterthanid=$last" -o "$f"
  count=$(.venv/bin/python -c "import json,sys; print(len(json.load(open(sys.argv[1]))))" "$f")
  [ "$count" -eq 0 ] && { rm "$f"; break; }
  last=$(.venv/bin/python -c "import json,sys; print(max(p['ID'] for p in json.load(open(sys.argv[1]))))" "$f")
  echo "$f: $count POIs, last ID $last"; [ "$count" -lt 1000 ] && break; n=$((n+1)); sleep 2
done
```

Expect about 2,000 POIs (about 3 pages). Keep `compact=false`: the pipeline needs the nested objects.

### Register every new file in the manifest

The pipeline refuses to run while any file under `data/raw/` is unregistered (Markdown notes are exempt).

```bash
.venv/bin/python -c "
from evidence.provenance import register_snapshot as r
r('data/raw/vahan/<DATE>/exports/MH12_2024.xlsx', 'vahan', '<URL>', 'Parivahan copyright policy: free reuse, accurate, source acknowledged', '<DATE>')
"
```

Then check: `.venv/bin/python -c "from evidence.provenance import verify_manifest; print(verify_manifest('data/manifest.csv'))"` must print `[]`.

### Hand back to Claude Code

Ask Claude Code to: convert the VAHAN exports into `data/raw/vahan/<DATE>/registrations.csv`
(columns `rto_code,state,month,segment,registrations`) using the class mapping below, build
`state_ev_registrations.csv`, `mh_rto_ev_registrations.csv` and `config/mh_rto_district.csv`, then run
`python -m evidence.pipeline` and `python -m evidence.gate`.

### VAHAN vehicle class → segment (researched; check against the labels you actually see)

| Segment | VAHAN vehicle classes |
|---|---|
| e2w | M-CYCLE/SCOOTER, M-CYCLE/SCOOTER-WITH SIDE CAR, MOPED, MOTORISED CYCLE (CC > 25CC), MOTOR CYCLE/SCOOTER-USED FOR HIRE, MOTOR CYCLE/SCOOTER-SIDECAR(T), MOTOR CYCLE/SCOOTER-WITH TRAILER |
| e3w | E-RICKSHAW(P), THREE WHEELER (PASSENGER), THREE WHEELER (PERSONAL), E-RICKSHAW WITH CART (G), THREE WHEELER (GOODS) |
| ecar | MOTOR CAR, MOTOR CAB, LUXURY CAB, MAXI CAB, QUADRICYCLE (PRIVATE), QUADRICYCLE (COMMERCIAL) |
| ebus | BUS, SCHOOL BUS, EDUCATIONAL INSTITUTION BUS, OMNI BUS, OMNI BUS (PRIVATE USE), PRIVATE SERVICE VEHICLE |
| egoods | GOODS CARRIER, ARTICULATED VEHICLE and other 4+ wheel goods classes |

Fuel: include ELECTRIC(BOV) and PURE EV. Exclude STRONG HYBRID EV, PLUG-IN HYBRID EV, FUEL CELL HYDROGEN.
Write the mapping actually used into `data/raw/vahan/<DATE>/SEGMENT_MAP.md`.
