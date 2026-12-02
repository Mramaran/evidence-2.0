"""Prove the Task 25 evidence file: every quote on its stated page, plus the two derived values.

    python scripts/check_task25_evidence.py [--evidence docs/task25_evidence.yaml]

Each entry: id, claim, file, page (1-based PDF page; null for HTML), quote (verbatim), value, status
(match | corrected | not_found | assumption), note. An `assumption` entry without a file is not quote-checked.
Exit code 1 when any entry fails, so a teammate can re-run it after editing the file.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parent.parent
STATUSES = {"match", "corrected", "not_found", "assumption"}
CAB_CLASSES = {"MOTOR CAR": "motor_car", "MOTOR CAB": "motor_cab", "MAXI CAB": "maxi_cab"}
PMC, PCMC = "802814", "802811"

_CHARS = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-",
                        "‑": "-", "−": "-", "­": None})


def normalise(text: str) -> str:
    """Comparable form: NFKC, straight quotes, plain hyphens, line-break hyphenation joined, one space, casefold."""
    t = unicodedata.normalize("NFKC", text).translate(_CHARS)
    t = re.sub(r"-\s*\n\s*", "", t)
    return re.sub(r"\s+", " ", t).strip().casefold()


def pdf_page_texts(path: Path, page: int) -> list[str]:
    """The page as pdftotext reads it in reading order and in -layout order (tables)."""
    out = []
    for mode in ([], ["-layout"]):
        r = subprocess.run(["pdftotext", *mode, "-f", str(page), "-l", str(page), str(path), "-"],
                           check=True, capture_output=True)
        out.append(r.stdout.decode("utf-8", errors="replace"))
    return out


class _Visible(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_text(path: Path) -> str:
    p = _Visible()
    p.feed(path.read_text(encoding="utf-8", errors="replace"))
    return " ".join(p.parts)


def quote_on_page(path: Path, page: int | None, quote: str) -> bool:
    path = Path(path)
    if path.suffix.lower() in (".html", ".htm"):
        texts = [html_text(path)]
    else:
        if not page:
            raise ValueError(f"{path}: a PDF quote needs a page")
        texts = pdf_page_texts(path, int(page))
    q = normalise(quote)
    for t in map(normalise, texts):
        # A hyphen split across lines is joined by normalise; a genuinely hyphenated word broken there loses its
        # hyphen, so compare once more with hyphens dropped between letters only (never in ranges or signs).
        if q in t or _unhyphen_words(q) in _unhyphen_words(t):
            return True
    return False


def _unhyphen_words(text: str) -> str:
    return re.sub(r"(?<=[^\W\d_])-(?=[^\W\d_])", "", text)


def _int(v) -> int:
    return int(str(v).replace(",", "").strip())


def cab_share(export_dir: Path) -> dict:
    """Cab share of e-car registrations, MH12 + MH14 class exports (last column is the year total)."""
    totals = dict.fromkeys(CAB_CLASSES.values(), 0)
    files = sorted(Path(export_dir).glob("MH12_*.xlsx")) + sorted(Path(export_dir).glob("MH14_*.xlsx"))
    if not files:
        raise ValueError(f"{export_dir}: no MH12_*/MH14_* exports")
    for f in files:
        for row in openpyxl.load_workbook(f, read_only=True).worksheets[0].iter_rows(values_only=True):
            cls = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
            if cls in CAB_CLASSES:
                last = [c for c in row if c not in (None, "")][-1]
                totals[CAB_CLASSES[cls]] += _int(last)
    cars = sum(totals.values())
    return {**totals, "share": (totals["motor_cab"] + totals["maxi_cab"]) / cars}


def pilot_share(census_xlsx: Path) -> dict:
    """(PMC + PCMC town populations) / Pune district total, Census 2011 PCA."""
    rows = openpyxl.load_workbook(census_xlsx, read_only=True).worksheets[0].iter_rows(values_only=True)
    head = list(next(rows))
    town, level, tru, pop = (head.index(c) for c in ("Town/Village", "Level", "TRU", "TOT_P"))
    got = {}
    for r in rows:
        if r[level] == "DISTRICT" and r[tru] == "Total":
            got["district"] = _int(r[pop])
        elif r[level] == "TOWN" and str(r[town]) in (PMC, PCMC):
            got["pmc" if str(r[town]) == PMC else "pcmc"] = _int(r[pop])
    missing = {"pmc", "pcmc", "district"} - set(got)
    if missing:
        raise ValueError(f"{census_xlsx}: rows not found: {sorted(missing)}")
    return {"pmc": got["pmc"], "pcmc": got["pcmc"], "district": got["district"],
            "share": (got["pmc"] + got["pcmc"]) / got["district"]}


VAHAN_EXPORTS = "data/raw/vahan/2026-11-22/exports"
CENSUS_PCA = "data/raw/citations/2026-11-26/Census2011_PCA_District_Pune_DDW_PCA2725_2011_MDDS_with_UI.xlsx"
DERIVED_TOLERANCE = 0.0005


def derived_values(root: Path = ROOT) -> dict:
    return {"cab_share": cab_share(root / VAHAN_EXPORTS)["share"],
            "pilot_share": pilot_share(root / CENSUS_PCA)["share"]}


def check(evidence_path: Path, root: Path = ROOT) -> list[dict]:
    entries = yaml.safe_load(Path(evidence_path).read_text(encoding="utf-8")) or []
    derived = None
    results = []
    for e in entries:
        eid = e.get("id", "?")
        status = e.get("status")
        if status not in STATUSES:
            results.append({"id": eid, "ok": False, "reason": f"status {status!r} not one of {sorted(STATUSES)}"})
            continue
        if e.get("derived"):
            derived = derived if derived is not None else derived_values(root)
            if e["derived"] not in derived:
                results.append({"id": eid, "ok": False, "reason": f"unknown derived value {e['derived']!r}"})
                continue
            got = derived[e["derived"]]
            ok = abs(float(e["value"]) - got) <= DERIVED_TOLERANCE
            results.append({"id": eid, "ok": ok, "reason": f"recomputed {got:.4f}" + ("" if ok else f" != {e['value']}")})
            continue
        if not e.get("file"):
            ok = status == "assumption"
            results.append({"id": eid, "ok": ok, "reason": "team assumption" if ok else "no file given"})
            continue
        path = root / e["file"]
        if not path.exists():
            results.append({"id": eid, "ok": False, "reason": f"file not found: {e['file']}"})
        elif not (e.get("quote") or e.get("quotes")):
            results.append({"id": eid, "ok": False, "reason": "no quote"})
        else:
            quotes = [e["quote"]] if e.get("quote") else list(e["quotes"])
            missing = [q for q in quotes if not quote_on_page(path, e.get("page"), q)]
            where = f"page {e.get('page')}" if e.get("page") else "the page"
            if missing:
                results.append({"id": eid, "ok": False, "reason": f"quote not found on {where}: {missing[0]!r}"})
            else:
                results.append({"id": eid, "ok": True, "reason": f"{len(quotes)} quote(s) found"})
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--evidence", default="docs/task25_evidence.yaml")
    args = ap.parse_args(argv)
    results = check(ROOT / args.evidence)
    for r in results:
        print(f"{'OK  ' if r['ok'] else 'FAIL'}  {r['id']:<28} {r['reason']}")
    cab = cab_share(ROOT / VAHAN_EXPORTS)
    pil = pilot_share(ROOT / CENSUS_PCA)
    print(f"\ncab share: ({cab['motor_cab']:,} + {cab['maxi_cab']:,}) / {sum(cab[k] for k in CAB_CLASSES.values()):,}"
          f" = {cab['share']:.4f}")
    print(f"pilot share: ({pil['pmc']:,} + {pil['pcmc']:,}) / {pil['district']:,} = {pil['share']:.4f}")
    bad = sum(not r["ok"] for r in results)
    print(f"\n{len(results) - bad} of {len(results)} entries OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
