# Demo flow and palette redesign: design

Date: 10 Dec 2026. Status: approved 10 Dec 2026. Input for the UI UX Pro Max restyle of the web dashboard.

## Intent

Win the Round 2 finale at IIT Bombay (16–18 Dec): a 5-minute live demo on a **projector in a lit hall**, judged on
robustness 25%, data quality 20%, practical usability 20%, innovation 15%, scalability 10%, presentation 10%.
The dashboard should read as a finished planning product, and its page order should tell the pitch on its own.

## Goals, non-goals, anti-goals

- **Goals:** the nav follows the planner's workflow; every colour holds up on a washed-out projector and for
  colour-blind viewers; the map draws the eye to Build cells, not the majority; one palette across the web app, the
  Streamlit fallback and the downloaded brief.
- **Non-goals:** no change to the pipeline, verdict logic, numbers or data; no new pages or features.
- **Anti-goals:** a dark "control room" theme (washes out in a lit hall); default AI-template looks (purple/indigo
  gradients, glassmorphism, neon accents, Inter-everywhere); colour as the only carrier of meaning; red for Build.

## Approaches considered

**Page flow.** (A) keep today's tour and close gaps: least change, but the Screener stays a one-line mention.
(B) the planner's workflow, numbered in the nav: matches the usability criterion "area → gap → ranked sites → brief",
gives the Screener its own slot, makes Evidence the Q&A home base. (C) open on the Pune map, India as the scale-up close:
strongest first seconds, but loses the "register lists ≤ 21% of chargers" setup that explains low confidence.
**Chosen: B.**

**Palette.** All candidates were light themes (research: room light raises a projector's black level, so contrast
collapses on dark themes and pale tints vanish). (A) Survey sheet, refined warm paper; (B) EV plate green, anchored on
India's green number plate for electric vehicles; (C) Signal, Paul Tol high-contrast on white. Measured on the
background: B gives Build 6.1:1, Verify first 3.6:1 and the widest separation under simulated deuteranopia and
protanopia (min ΔE 23, Machado 2009; A 17, C 15). **Chosen: B.** The plate green hex is the team's pick, not an
official colour.

## Decided: page order and labels

| # | Nav label | Route (unchanged) | Page today |
|---|---|---|---|
| ① | The gap | `/` | India overview |
| ② | Where to build | `/pune` | Pune verdict map |
| ③ | Check a site | `/screener` | Screener |
| ④ | Evidence | `/evidence` | Evidence |

Routes stay the same so the demo shortcut `/pune?cell=8860885007fffff` and tests keep working; only labels and order change.

## Decided: demo script (5 min)

0:00 ① register gap (open data lists ≤ 21% of Pune's chargers) → 0:30 ② map, 993 cells → 1:00 Build cell card
(range, confidence, ports) → 2:00 conflict cell → 2:40 ③ screen a proposed PM E-DRIVE site → 3:30 download the brief
→ 3:50 ④ Evidence: data integrity, de-dup 0.90 / 0.83, modelling assumptions → 4:30 scale: Pune → Maharashtra →
national (back on ①). The threshold slider moves to Q&A. `docs/DEMO_SCRIPT.md` is rewritten to this order, and the
3-minute cut drops the conflict cell and Evidence.

## Decided: palette B tokens

Contrast is against the page background `#F6F7F4` unless stated.

**Surfaces and text**

| Token | Hex | Note |
|---|---|---|
| paper (page) | `#F6F7F4` | cool off-white |
| surface (cards, panels) | `#FFFFFF` | |
| sunk | `#ECEFEA` | wells, table stripes |
| ink | `#0E1513` | 17.2:1 |
| ink-2 / muted | `#4F5A56` | 6.7:1 |
| rule | `#D6DCD8` | hairlines |
| rule-strong | `#BCC4BF` | borders that must show |
| accent (brand, active nav, focus) | `#0A6B47` | EV plate green |
| warn bg / ink | `#FBEFD9` / `#7A4205` | 7.1:1 |
| conflict bg / ink | `#FBE9E7` / `#8A1C14` | 7.9:1 |

**Verdicts** (map fill, legend, card pill)

| Verdict | Hex | Contrast | Text on fill |
|---|---|---|---|
| Build | `#0A6B47` | 6.1:1 | white, 6.5:1 |
| Upgrade | `#2B4C9B` | 7.5:1 | white, 8.0:1 |
| Verify first | `#C26A00` | 3.6:1 | ink, 4.7:1 |
| Relocate (off in this build) | `#7A5C99` | 5.1:1 | white |
| Don't build | `#D2D8D4` | 1.3:1 | ink; quiet on purpose (644 of 993 cells) |
| Not enough evidence | no fill, dashed outline `#8A8F8C` | | never colour alone |

**Evidence tiers** (one blue hue, dark = strongest evidence, so they never clash with the green Build):
A `#1E3A6E`, B `#5C7FC0`, C `#A9B9DB`. Draw tier points with a 1 px ink outline: C alone is only 1.8:1.

**Rule check:** pass `#0A6B47`, unknown `#C26A00`, fail (no listed station) `#B3261E` (6.1:1; red is right here
because it means a failed check).

**Logo:** the hexagon mark (`#d73027` in `web/src/App.tsx`) becomes `#0A6B47`.

**Type:** keep IBM Plex Sans and Plex Mono. Projector minimums: body 16 px, map legend and card labels 14 px, no
text below 12 px.

## Where the change lands

- `web/src/styles.css` (tokens), `web/src/theme.ts` (verdict, tier and rule RGB), `web/src/App.tsx` (nav labels,
  order, logo); then `npm run build` to update `web/dist`.
- `app/lib.py` (`VERDICT_COLOURS`, `TIER_COLOURS`, `RULE_COLOURS`) so the Streamlit fallback matches.
- `evidence/templates/brief.html.j2` (warn colours) and wherever the brief colours a verdict.
- `docs/DEMO_SCRIPT.md` (new order and step names), `docs/SLIDES_OUTLINE.md` (page names on screenshots).

## Left to the builder (UI UX Pro Max)

Spacing, card layout, icons per nav step, how the numbered nav step marker looks, demand and accessibility ramp
colours (keep single-hue and colour-blind safe; end at ink-green, not at red), and empty and loading states.
Check every changed screen on the projector-sized viewport (1280 × 720) before the 12 Dec freeze.
