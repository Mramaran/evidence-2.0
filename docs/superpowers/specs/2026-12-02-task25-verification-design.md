# Task 25 verification pass: design (short)

Date: 2 Dec 2026. Size: small change.

## Intent
Check Claude's 26 Nov Task 25 draft (`docs/TASK25_REVIEW.md`) against the saved sources before a teammate
signs it off. Every claim gets a verbatim quote, file and page; wrong values are fixed. The teammate's job
shrinks from a 1–2 h review to a ~20 min spot-check. **Why independent:** Claude wrote the draft, so its own
re-read is anchored; `verified: true` must rest on a person's check.

## Goals
- Every checklist item in sections 1–5 has evidence: quote, file, page, extracted value, status
  (`match`, `corrected`, `not_found`, `assumption`).
- Quotes are proven by a script, not by eye. Derived values (pilot share from the Census XLSX; cab share
  6.44% from the VAHAN MH12/MH14 exports) are recomputed by the same script.
- The 18 demand parameters also get a blind second read that never sees the draft's numbers.
- Mismatches are corrected in config (and spec section 1 if a news claim is wrong); pipeline re-run on CPU.

## Non-goals and anti-goals
- Not setting `verified: true` (the teammate does). Not finding new sources for the 6 team assumptions.
- **Anti-goal:** changing any value except where the source says otherwise. No tuning to move expected use.

## Approaches (picked: 3)
1. Claude re-reads every page: cheapest, most anchored.
2. Proven quotes: evidence file plus a checking script; quotes and arithmetic proven, interpretation still anchored.
3. **Option 2 plus a blind read of the 18 demand parameters** by fresh subagents given only the questions
   (source, vehicle, quantity), never the values. Picked by the user: catches misread tables that 2 cannot.

## Design
- `docs/task25_evidence.yaml`: one entry per item: `id`, `claim`, `file`, `page` (1-based PDF page; none for
  HTML), `quote` (verbatim), `value`, `status`, `note`.
- `scripts/check_task25_evidence.py`: PDF text per page via `pdftotext -layout -f N -l N`; HTML visible text via
  stdlib `html.parser`; whitespace, hyphenation, quote marks and dashes normalised before matching. Prints a
  pass/fail table, exits non-zero on any missing quote. Recomputes pilot share and cab share. Tests with tiny
  fixtures (normalisation, match on the right page only, HTML text).
- Blind read: 3 parallel subagents grouped by source (2W/3W; car and bus; goods, efficiency, scrappage, pilot),
  each returning value + quote + page per question. Claude compares with the draft; any disagreement is settled
  by reading the page image, and both readings are recorded in the `note`.
- Output for the teammate: a "Verification pass, 2 Dec" section at the top of `TASK25_REVIEW.md`: counts by
  status, every correction, and a short spot-check list (the MoP rule wording, every corrected item, three random).
- Everything heavy runs on CPU at low priority (no GPU).

## Left to the builder
Exact normalisation rules; grouping of questions per subagent; wording of the report.
