# Task 25 Verification Pass Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove every claim in `docs/TASK25_REVIEW.md` against the saved sources (quote, file, page), blind-re-read the 18 demand parameters, fix what the sources contradict, and hand a short spot-check list to a teammate.

**Architecture:** A YAML evidence file holds one entry per checklist item; a checker script proves each quote occurs on its stated page and recomputes the two derived values. Three blind subagents re-extract the demand parameters without seeing the draft's numbers; disagreements are settled by reading the page image.

**Tech Stack:** Python 3.12 (project `.venv`), `pdftotext` (poppler), stdlib `html.parser`, `openpyxl`, `pyyaml`, pytest.

**Spec:** `docs/superpowers/specs/2026-12-02-task25-verification-design.md`

## Global Constraints

- No GPU: pipeline runs as `CUDA_VISIBLE_DEVICES="" nice -n 15 .venv/bin/python -m evidence.pipeline`.
- No new dependencies (no matplotlib, reportlab or PyMuPDF in the venv: test PDFs are written by hand).
- `verified: true` in `config/rules.yaml` is NOT set by this work.
- A config value changes only where a source contradicts it; never to move expected use.
- Statuses are exactly: `match`, `corrected`, `not_found`, `assumption`.
- Sources live in `data/raw/citations/2026-11-26/` and `data/raw/policy/2026-11-22/`; evidence paths are relative to the repo root.

## Review Focus

1. A quote that spans a PDF line break or a hyphenated word must still match (normalisation joins `-` + newline and collapses whitespace).
2. A quote present in the file but on another page must FAIL (page-scoped match).
3. Multi-column PDFs: a quote passes if it occurs in either the default or the `-layout` extraction of that page.
4. HTML `<script>`/`<style>` text must not count as page text.
5. VAHAN totals are strings with thousands separators ("2,513"); parse as integers.

---

### Task 1: Evidence checker script

**Files:**
- Create: `scripts/check_task25_evidence.py`
- Test: `tests/test_task25_evidence.py`

**Interfaces:**
- Produces:
  - `normalise(text: str) -> str`: NFKC; curly quotes to straight; en/em dashes, non-breaking hyphen and minus sign to `-`; drop soft hyphens; join `-` + newline; collapse whitespace; casefold.
  - `pdf_page_texts(path: Path, page: int) -> list[str]`: that page from `pdftotext` default mode and `-layout` mode (1-based).
  - `html_text(path: Path) -> str`: visible text, skipping `script`, `style`, `noscript`.
  - `quote_on_page(path: Path, page: int | None, quote: str) -> bool`: PDFs need `page`; HTML ignores it.
  - `cab_share(export_dir: Path) -> dict` with `motor_car`, `motor_cab`, `maxi_cab`, `share` = (cab + maxi) ÷ (car + cab + maxi), summing each class's last-column total over `MH12_*.xlsx` and `MH14_*.xlsx`.
  - `pilot_share(census_xlsx: Path) -> dict` with `pmc`, `pcmc`, `district`, `share`: `TOT_P` of the `TOWN` rows with Town/Village code `802814` and `802811`, over the `DISTRICT` row with TRU `Total`.
  - `check(evidence_path: Path) -> list[dict]`: one `{id, ok, reason}` per entry.
  - CLI `python scripts/check_task25_evidence.py [--evidence docs/task25_evidence.yaml]`: prints a table and both derived values; exit 1 if any entry fails.

- [ ] **Step 1: Write the failing tests.** Fixtures in `tmp_path`: a helper `_pdf(path, pages: list[str])` writes a minimal PDF (one Helvetica `Tj` text line per page, correct xref offsets); an HTML file; tiny xlsx files via `openpyxl`.

```python
def test_normalise_joins_hyphenated_breaks_and_quotes():
    assert normalise("Charging  sta-\ntion “7.4 kW” – AC") == normalise('charging station "7.4 kw" - ac')

def test_quote_matches_only_its_own_page(tmp_path):     # page 1 "alpha beta gamma", page 2 "delta epsilon"
    assert quote_on_page(pdf, 1, "beta gamma") and not quote_on_page(pdf, 2, "beta gamma")

def test_html_ignores_script_text(tmp_path):             # <p>visible words</p><script>var x = "hidden words"</script>
    assert quote_on_page(page, None, "visible words") and not quote_on_page(page, None, "hidden words")

def test_cab_share_sums_string_totals(tmp_path):         # MH12_2024: MOTOR CAR "2,513", MOTOR CAB "178"; MH14_2024: MAXI CAB "1"
    r = cab_share(tmp_path)
    assert (r["motor_car"], r["motor_cab"], r["maxi_cab"]) == (2513, 178, 1) and abs(r["share"] - 179 / 2692) < 1e-12

def test_pilot_share_uses_town_rows_over_district_total(tmp_path):  # DISTRICT Total 100; TOWN 802814 30; TOWN 802811 20; WARD 802814 5
    assert pilot_share(xlsx) == {"pmc": 30, "pcmc": 20, "district": 100, "share": 0.5}

def test_check_flags_missing_quote_and_bad_status(tmp_path):  # entries: good; quote not on page; status "maybe"
    assert [r["ok"] for r in check(ev)] == [True, False, False]
```

- [ ] **Step 2:** `.venv/bin/python -m pytest -q tests/test_task25_evidence.py` → FAIL (module not found).
- [ ] **Step 3:** Implement the interfaces in `scripts/check_task25_evidence.py`. `pdftotext` via `subprocess.run([...,"-f",str(page),"-l",str(page),str(path),"-"], check=True, capture_output=True)`. An `assumption` entry without `file` passes with no quote check.
- [ ] **Step 4:** Run the tests → PASS.
- [ ] **Step 5:** Commit `scripts/check_task25_evidence.py tests/test_task25_evidence.py`: `feat: Task 25 evidence checker (page-scoped quotes, derived values)`.

### Task 2: Blind read of the demand parameters

**Files:**
- Create: `docs/task25_blind_read.yaml` (raw answers, unchanged)

**Interfaces:**
- Produces: per question `id` (e.g. `e2w.km_day.low`), `value`, `file`, `page`, `quote`, `agent`.

- [ ] **Step 1:** Dispatch 3 `general-purpose` subagents in one message: read-only, CPU only, quote verbatim, 1-based PDF page. They get questions only, never the draft's values or `config/parameters.yaml`. Groups:
  - **A (2W/3W):** WRI20, HB21 pp. 40–41, CEEW25, TERI20, Mahindra Treo page: e2w km/day private and commercial; e2w km/kWh figures and HB21 e2w battery and range; HB21 public-charging share for e2w and e3w; e3w km/day (HB21, CEEW25, TERI20 Surat 3W); e3w battery and range (Treo, HB21).
  - **B (car, bus):** HB21 p. 41 personal and commercial car km/day, battery and range, public share; ICCT25 lowest Indian car kWh/100 km; ICCT26 bus median km/day and measured kWh/km; ICCT24 assured km/month and kWh/km tender limits by bus length; ICCT22 PMPML assured km/day.
  - **C (goods, shared):** TERI20 driver-survey km/day (Delhi unorganised, Bengaluru organised, Surat 4W); ICCT24L Table 4 Tata Ace EV and Switch IeV4 battery and range; ICCT26 goods kWh/km; charging efficiency or losses in ICCT25, ICCT26 Table A3, ICCT25T; vehicle lifetimes in ICCT24, ICCT HDV LCA 2024, NITI/RMI 2019.
- [ ] **Step 2:** Save all answers to `docs/task25_blind_read.yaml` as returned.
- [ ] **Step 3:** Commit: `data: Task 25 blind read of demand-parameter sources`.

### Task 3: Evidence file, reconciliation and fixes

**Files:**
- Create: `docs/task25_evidence.yaml`
- Modify only where a source contradicts: `config/parameters.yaml`, `config/rules.yaml` (never `verified`), `config/pm_edrive.yaml`, `config/defaults.yaml`, spec section 1 of `docs/superpowers/specs/2026-11-21-evidence-verdict-engine-design.md`

**Interfaces:**
- Consumes: Task 1 CLI; Task 2 `docs/task25_blind_read.yaml`.
- Produces: entries `{id, claim, file, page, quote, value, status, note}` with ids `rule.*`, `pmedrive.*`, `kw.*`, `<segment>.<param>.<edge>`, `shared.*`, `news.*`, `derived.cab_share`, `derived.pilot_share`.

- [ ] **Step 1:** Entries for sections 1 and 3 (rule wording, "may be adopted", effective date, amendment scope; the four charger kW values), quotes copied from `pdftotext` output of the cited page.
- [ ] **Step 2:** Entries for section 2 (Categories A–D) and section 5 (news; HTML sources `page: null`).
- [ ] **Step 3:** Entries for every edge of the 18 parameters; team-assumption edges get `status: assumption` and no file. Compare each cited value with the blind read; where they differ, read the page image (Read tool, `pages: "N"`) and record both readings in `note`.
- [ ] **Step 4:** `.venv/bin/python scripts/check_task25_evidence.py` → all OK; cab share prints 0.0644 (2,041 of 31,706) and pilot share 0.515, or the derived entry is `corrected`.
- [ ] **Step 5:** Apply config corrections for every `corrected` entry; `nice -n 15 .venv/bin/python -m pytest -q` → all pass.
- [ ] **Step 6:** Commit: `data: Task 25 evidence file and source corrections`.

### Task 4: Re-run, report and hand-over

**Files:**
- Modify: `docs/TASK25_REVIEW.md` (new top section "Verification pass, 2 Dec"), `docs/TEAM_TASKS.md` section 6

- [ ] **Step 1:** If any config value changed: pipeline (Global Constraints command) and `python -m evidence.gate`; record changes in city-wide expected use, verdict counts and stability.
- [ ] **Step 2:** Top section: counts by status; every correction (old → new, file, page); blind-read disagreements and how each was settled; spot-check list (MoP rule wording, every corrected item, three entries drawn with `random.Random(20261202)`); the checker command.
- [ ] **Step 3:** `TEAM_TASKS.md` §6: the reviewer's job is now the spot-check list (~20 min), then `verified: true`.
- [ ] **Step 4:** Commit: `docs: Task 25 verification pass report and spot-check list`.
