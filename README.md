# EVidence 2.0

Where is a public EV charger needed, where would a new one sit unused, and how sure are we?
Ember Syndicate (`TM-C0B2FA01FB4`) · Techfest 2026–27 EV Infra & Green Mobility AI Challenge · Track 1: EV Infra Map India.

EVidence gives every area of the Pune pilot (PMC + PCMC, H3 cells of about 0.7 km²) a verdict for public charging, for
each charger class and year: **Build, Upgrade, Verify first, Don't build** or **Not enough evidence**, with the reasons,
confidence, stability, the numbers behind it, what is unknown and the next action. It checks the charger register first
(TrueCount), sizes demand as a range (WattNeed), checks access and the national 1 km grid rule (Gap, NormCheck), then
ranks candidate sites (Site Intelligence). A national layer shows the same register gap for all states.

## Try the dashboard (about 5 minutes)

You need Python 3.11 or 3.12 and git. The processed data (`data/processed/`, 8 MB) is in the repository, so the
dashboard runs without downloading anything else, and without internet once installed.

Linux / macOS:

```bash
git clone https://github.com/Mramaran/evidence-2.0.git
cd evidence-2.0
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[web,dev]"
python -m webapp
```

Windows (PowerShell):

```powershell
git clone https://github.com/Mramaran/evidence-2.0.git
cd evidence-2.0
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[web,dev]"
python -m webapp
```

Then open **http://127.0.0.1:8000**. Four pages:

- **India overview:** headline numbers; states and Maharashtra districts, official against open-data station counts.
- **Pune verdict map:** click a hexagon or search a cell; move the thresholds; download a decision brief.
  Try `http://127.0.0.1:8000/pune?cell=8860885007fffff` (a Build cell) and `?cell=8860884007fffff` (a Don't-build cell
  with a rule conflict).
- **Evidence:** every measured number, placeholder and default behind the map.
- **Screener:** click the map to check a proposed site.

Fallback dashboard (same numbers, older look): `streamlit run app/Home.py`.

## Check the install

```bash
python -m pytest -q
```

Expected: all tests pass (228 on 8 Dec). The tests use a small synthetic city, not the real data.

## Re-run the pipeline (only if you change data or config)

The raw inputs (`data/raw/`, about 2 GB) are not in git; the team lead shares them as `data.zip` (Task 17). Unzip into
the repository folder, check the files against the manifest (expected output `[]`), then run the pipeline and the gate:

```bash
python -c "from evidence.provenance import verify_manifest; print(verify_manifest('data/manifest.csv'))"
python -m evidence.pipeline
python -m evidence.gate
```

The pipeline takes about 50 seconds and rewrites `data/processed/`. The gate should print `GATE: PASS`.

## Change the web front end (optional)

The built front end (`web/dist/`) is in git, so Node.js is not needed to run the dashboard. To change it you need
Node.js 20 or newer:

```bash
cd web
npm install
npm run dev      # development server on http://localhost:5173 (run python -m webapp alongside it)
npm run build    # writes web/dist/, which python -m webapp serves
```

## Repository map

| Path | What it is |
|---|---|
| `evidence/` | The pipeline: TrueCount, WattNeed, gap and NormCheck, verdict engine, site ranking, national layer |
| `webapp/` | Local API server for the web dashboard (FastAPI); reads only `data/processed/` |
| `web/` | Web dashboard front end (React, deck.gl, Vite); `web/dist/` is the built version |
| `app/` | Streamlit dashboard (fallback) |
| `config/` | Settings (`defaults.yaml`), demand parameters with citations, rules, PM E-DRIVE notes |
| `data/processed/` | Pipeline output the dashboards read |
| `data/labels/` | Hand labels: duplicate pairs, NormCheck audit |
| `docs/methodology.md` | Methodology document (the analytical write-up) |
| `docs/HOW_IT_WORKS.md` | Walkthrough: problem, solution, pipeline code path and one Build cell traced end to end |
| `docs/DEMO_SCRIPT.md`, `docs/SLIDES_OUTLINE.md` | Finale demo script and slide outline |
| `docs/TEAM_TASKS.md` | Team task list |
| `docs/decisions/` | Recorded team decisions |
| `docs/DISCLOSURE.md` | AI tools, libraries and data sources used |

## Status (8 Dec 2026)

Working end to end on real data. Data gate PASS. Decisions recorded: expected use is reported but not used in the
verdicts (option B, issue #5); NormCheck hand audit 18 of 30 (issue #4). Open before the finale: slides (10 Dec), build
freeze and `finale` tag (12 Dec), walkthrough video, rehearsals. See `docs/TEAM_TASKS.md`.

## Data and credits

Open Charge Map (CC BY 4.0), © OpenStreetMap contributors (ODbL), GHSL population (CC BY 4.0, © European Union),
DataMeet boundaries (CC BY-SA 2.5 IN), geoBoundaries, VAHAN4, PIB and Ministry of Power publications. Full list with
licences in `docs/methodology.md` section 3 and `docs/DISCLOSURE.md`. AI assistance (Claude Code) is disclosed there.
