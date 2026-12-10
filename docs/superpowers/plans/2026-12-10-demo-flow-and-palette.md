# Demo Flow and EV-Plate-Green Palette Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put the approved page order, labels and palette into the web dashboard, the Streamlit fallback and the decision brief, and rewrite the demo script to the new flow, so UI UX Pro Max restyles on top of the decided colours.

**Architecture:** Colours are set in three places today: `web/src/theme.ts` and `web/src/styles.css` (web), `app/lib.py` (Streamlit), and the brief template's inline CSS. A new Python test pins all of them to the spec's hex values and checks the TypeScript palette against the Python one, because the web front end has no JS test runner. Routes stay unchanged; only nav labels and order move.

**Tech Stack:** React 18 + Vite + deck.gl 9 (`web/`), Streamlit (`app/`), Jinja2 (brief), pytest.

**Spec:** `docs/superpowers/specs/2026-12-10-demo-flow-and-palette-design.md`

## Global Constraints

- Light theme only; page `#F6F7F4`, surface `#FFFFFF`, sunk `#ECEFEA`, ink `#0E1513`, ink-2 `#4F5A56`, rule `#D6DCD8`, rule-strong `#BCC4BF`, accent `#0A6B47`, warn `#FBEFD9` / `#7A4205`, conflict `#FBE9E7` / `#8A1C14`.
- Verdicts: build `#0A6B47`, upgrade `#2B4C9B`, verify_first `#C26A00`, relocate `#7A5C99`, dont_build `#D2D8D4`, not_enough_evidence no fill + outline `#8A8F8C`.
- Tiers: A `#1E3A6E`, B `#5C7FC0`, C `#A9B9DB`, drawn with a 1 px ink outline. Rule check: pass `#0A6B47`, unknown `#C26A00`, fail_no_listed_station `#B3261E`.
- Nav, in order: ① The gap `/` · ② Where to build `/pune` · ③ Check a site `/screener` · ④ Evidence `/evidence`. Routes unchanged.
- Keep IBM Plex Sans / Mono. No text below 12 px; body 16 px; legend and card labels 14 px.
- No change to the pipeline, `data/processed/`, verdict logic or numbers.
- Plan's calls (not in the spec): the topbar is dark (`--ink`) and `#0A6B47` on it is only 2.8:1, so the active-nav underline and wordmark tint on the dark bar use `#3FAF7F` (6.7:1 on ink), the same green lifted. deck.gl draws dashed strokes only with `@deck.gl/extensions`, which is not installed; so on the map Not enough evidence is no fill + a solid 1.5 px `#8A8F8C` outline, and it is dashed in the legend, swatch and pill (CSS). Streamlit page files keep their names and order (renaming breaks the tests' page paths); only their colours change.

## Review Focus

1. A colour changed in `theme.ts` but not in `app/lib.py` (or the reverse): the map, the fallback and the brief disagree on stage. Pinned by `test_web_and_streamlit_palettes_match` in Task 1.
2. A verdict key missing from a palette (for example `relocate`, which is off in this build): the map falls back to grey and the legend loses a row. Pinned by `test_palettes_cover_every_verdict` in Task 1.
3. Text on a verdict pill unreadable on the projector: `onColour` must give white on Build and Upgrade and ink on Verify first and Don't build. Pinned by `test_pill_text_colour_per_verdict` in Task 1 (the luminance rule is ported to Python in the test).
4. The `/pune?cell=8860885007fffff` demo shortcut or an old bookmark stops working after the nav change. Pinned by `test_nav_order_labels_and_routes` in Task 2 (routes asserted unchanged).
5. The brief, opened alone on another laptop, still carries the old yellow warning colours. Pinned by `test_brief_uses_palette_colours` in Task 3.

---

### Task 1: One palette for the web app and the Streamlit fallback

**Files:**
- Create: `tests/test_palette.py`
- Modify: `app/lib.py:17-32` (`VERDICT_COLOURS`, `TIER_COLOURS`, `RULE_COLOURS`)
- Modify: `web/src/theme.ts:4-17` (`VERDICT_RGB`, `TIER_RGB`, `RULE_RGB`)

**Interfaces:**
- Produces: `app.lib.VERDICT_COLOURS / TIER_COLOURS / RULE_COLOURS` (unchanged names and `list[int]` RGB values); `theme.ts` exports unchanged (`VERDICT_RGB`, `TIER_RGB`, `RULE_RGB`, `onColour`, `verdictCss`). Later tasks only read these.

- [ ] **Step 1: Write the failing tests in `tests/test_palette.py`**

Parse `web/src/theme.ts` with a regex (`(\w+):\s*\[(\d+),\s*(\d+),\s*(\d+)\]` inside each `export const X_RGB` block) into `dict[str, list[int]]`.

```python
SPEC = {
    "verdict": {"build": "#0A6B47", "upgrade": "#2B4C9B", "verify_first": "#C26A00", "relocate": "#7A5C99",
                "dont_build": "#D2D8D4", "not_enough_evidence": "#8A8F8C"},
    "tier": {"A": "#1E3A6E", "B": "#5C7FC0", "C": "#A9B9DB"},
    "rule": {"pass": "#0A6B47", "unknown": "#C26A00", "fail_no_listed_station": "#B3261E"},
}

def test_streamlit_palette_matches_spec():          # app.lib dicts == SPEC converted to RGB lists
def test_web_and_streamlit_palettes_match():        # parsed theme.ts blocks == app.lib dicts, key for key
def test_palettes_cover_every_verdict():            # set(VERDICT_COLOURS) == set(evidence.verdict.engine.VERDICT_LABELS)
def test_pill_text_colour_per_verdict():
    # port onColour: the higher WCAG contrast of ink #0E1513 and white against the fill
    assert text_on("build") == "white" and text_on("upgrade") == "white"
    assert text_on("verify_first") == "ink" and text_on("dont_build") == "ink"
```

- [ ] **Step 2: Run them and confirm they fail**

Run: `.venv/bin/python -m pytest tests/test_palette.py -v`
Expected: the spec and match tests FAIL on `build` ([215, 48, 39] != [10, 107, 71]); coverage may already pass.

- [ ] **Step 3: Set the spec values in `app/lib.py` and `web/src/theme.ts`**

Same keys, RGB lists from the Global Constraints. `not_enough_evidence` holds the outline colour `[138, 143, 140]`; Task 2 makes the map draw it as an outline. `#C26A00` has relative luminance 0.22, under today's 0.35 cut, so `onColour` would give white (3.9:1) where the spec says ink (4.7:1). Change `onColour(c: RGB): string` in `theme.ts` to return whichever of ink `#0E1513` and `#ffffff` has the higher WCAG contrast against `c`, and port the same rule in the test.

- [ ] **Step 4: Run the tests and the existing Streamlit page tests**

Run: `.venv/bin/python -m pytest tests/test_palette.py tests/test_app_pages.py tests/test_app_pune.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add tests/test_palette.py app/lib.py web/src/theme.ts
git commit -m "feat(ui): EV-plate-green verdict, tier and rule colours, pinned across web and Streamlit"
```

### Task 2: Web shell: tokens, logo, nav order and the map's outline cells

**Files:**
- Modify: `web/src/styles.css:3-17` (tokens) and the hard-coded colours at lines 56, 59, 63, 67, 68, 107, 139, 203, 205
- Modify: `web/src/App.tsx:17` (logo fill), `:26-29` (nav array)
- Modify: `web/src/pages/PuneMap.tsx:131-136` (cell fill), `:160` (tier point outline); `web/src/components.tsx:19-26` (pill and swatch for `not_enough_evidence`)
- Test: `tests/test_palette.py` (append)
- Build: `web/dist/` via `npm run build`

**Interfaces:**
- Consumes: `VERDICT_RGB`, `TIER_RGB` from Task 1.
- Produces: CSS custom properties `--paper --surface --sunk --ink --ink-2 --ink-3 --rule --rule-strong --accent --accent-on-dark --focus --warn-bg --warn-ink --warn-rule --conflict-bg --conflict-ink --map-bg` for the UI UX Pro Max restyle.

- [ ] **Step 1: Write the failing tests (append to `tests/test_palette.py`)**

```python
def test_nav_order_labels_and_routes():
    # regex over web/src/App.tsx nav array: [(to, label), ...]
    assert nav == [("/", "The gap"), ("/pune", "Where to build"), ("/screener", "Check a site"), ("/evidence", "Evidence")]
    # and the <Route path=...> values are unchanged: "/", "/pune", "/evidence", "/screener", "*"

def test_css_tokens_match_spec():
    # parse :root in web/src/styles.css
    assert tokens["--paper"] == "#f6f7f4" and tokens["--ink"] == "#0e1513" and tokens["--accent"] == "#0a6b47"
    assert tokens["--accent-on-dark"] == "#3faf7f"
    assert "#d73027" not in app_tsx.lower() and "#f46d43" not in css.lower()   # no old red/orange left
```

- [ ] **Step 2: Run and confirm they fail**

Run: `.venv/bin/python -m pytest tests/test_palette.py -k "nav or css" -v`
Expected: FAIL on the nav labels and `--paper`.

- [ ] **Step 3: Implement**

- `styles.css`: tokens from the Global Constraints (`--ink-3: #6B7570`, `--map-bg: #E4E8E5`, `--warn-rule: #E9CF98` kept); add `--accent` and `--accent-on-dark`; `--focus: var(--accent)`; `.nav a.active` underline and the wordmark tint use `var(--accent-on-dark)`; `.slider .moved` and `.changed strong` use `var(--conflict-ink)`; table hover uses `var(--sunk)`; topbar greys derive from ink. Add `.swatch.outline, .pill.outline { background: transparent; border: 1.5px dashed #8A8F8C; }`. Body text 16 px if below it.
- `App.tsx`: logo path fill `#0A6B47`; nav array in the order and labels above, with the step number as a separate `<span className="step">` so the label string stays plain (the test reads the label).
- `PuneMap.tsx`: when the verdict is `not_enough_evidence`, fill alpha 0 and line colour `[138, 143, 140, 255]` at 1.5 px (per-feature `getLineColor` / `getLineWidth`, `lineWidthUnits: "pixels"`, add both to `updateTriggers`); tier points get `getLineColor: [14, 21, 19]`, 1 px.
- `components.tsx`: pill and swatch add the `outline` class for `not_enough_evidence`.

- [ ] **Step 4: Type-check, build and run the tests**

Run: `cd web && npm run build` — Expected: `✓ built`, no TypeScript errors.
Run: `.venv/bin/python -m pytest tests/test_palette.py tests/test_webapp.py -q` — Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add web/src web/dist tests/test_palette.py
git commit -m "feat(web): planner-workflow nav, EV-plate-green tokens and logo, outline for not-enough-evidence cells"
```

### Task 3: Decision brief colours

**Files:**
- Modify: `evidence/templates/brief.html.j2:7-14` (`:root` and `.warn`)
- Test: `tests/test_brief.py` (append)

**Interfaces:**
- Consumes: nothing from earlier tasks (the brief carries its own inline CSS so it stands alone).

- [ ] **Step 1: Write the failing test**

```python
def test_brief_uses_palette_colours(brief_fixture):
    html = render_brief(**brief_fixture).lower()
    for hex_ in ("#0e1513", "#4f5a56", "#d6dcd8", "#fbefd9", "#7a4205"):
        assert hex_ in html
    assert "#fff8c5" not in html and "#d4a72c" not in html
```

- [ ] **Step 2: Run it and confirm it fails**

Run: `.venv/bin/python -m pytest tests/test_brief.py::test_brief_uses_palette_colours -v` — Expected: FAIL.

- [ ] **Step 3: Set `--ink #0E1513; --muted #4F5A56; --line #D6DCD8; --warn-bg #FBEFD9; --warn-line #E9CF98`, and `.warn { color: #7A4205 }`**

- [ ] **Step 4: Run `.venv/bin/python -m pytest tests/test_brief.py -q`** — Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add evidence/templates/brief.html.j2 tests/test_brief.py
git commit -m "feat(brief): EV-plate-green palette in the downloadable decision brief"
```

### Task 4: Demo script and slide outline in the new order

**Files:**
- Modify: `docs/DEMO_SCRIPT.md` (Before you start, Script, 3-minute version)
- Modify: `docs/SLIDES_OUTLINE.md` (page names)

- [ ] **Step 1: Rewrite the Script section to the spec's timeline**

0:00 ① The gap → 0:30 ② Where to build (Car, 2026, Verdict layer) → 1:00 Build cell `8860885007fffff` → 2:00 conflict cell `8860884007fffff` → 2:40 ③ Check a site with the Build cell's centre (18.52571, 73.87579) → 3:30 Download decision brief → 3:50 ④ Evidence (Data integrity, de-dup 0.90 / 0.83, Modelling assumptions) → 4:30 scale-up close on ①. Move "Move a threshold" into "Questions to expect". 3-minute cut: ① 30 s → ② + Build cell 75 s → ③ 45 s → brief 30 s. Keep every number already in the script; change only order and page names. "Before you start" step 2 lists the pages in the new order.

- [ ] **Step 2: Replace old page names**

Run: `grep -nE "India overview|Pune verdict map|Pune Map page|Screener page|Home page" docs/DEMO_SCRIPT.md docs/SLIDES_OUTLINE.md`
Expected after editing: no matches, except where the Streamlit fallback is named.

- [ ] **Step 3: Commit**

```bash
git add docs/DEMO_SCRIPT.md docs/SLIDES_OUTLINE.md
git commit -m "docs: demo script and slides in the planner-workflow order"
```

### Task 5: Verify on a projector-sized screen

- [ ] **Step 1: Full test suite and evidence check**

Run: `.venv/bin/python -m pytest -q` — Expected: all pass (229 + the new ones).
Run: `.venv/bin/python scripts/check_task25_evidence.py | tail -1` — Expected: `71 of 71 entries OK`.

- [ ] **Step 2: Walk the demo at 1280 × 720**

Start `evidence-web` from `.claude/launch.json`, set the viewport to 1280 × 720, and open in order `/`, `/pune?cell=8860885007fffff`, `/screener`, `/evidence`. Check: nav reads ① to ④ with the active step underlined green; Build cells green, Don't build pale grey, Verify first amber; legend has a dashed swatch for Not enough evidence; Build pill white text, Verify first pill dark text; no console errors. Download the brief and open it: no yellow warning.

- [ ] **Step 3: Streamlit fallback smoke check**

Start `evidence-dashboard`, open the Pune map page: verdict colours match the web map.

- [ ] **Step 4: Screenshots for the team**

Save one screenshot per page to the scratchpad and share them; nothing to commit.
