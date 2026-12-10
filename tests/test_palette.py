"""One palette across the web app (web/src/theme.ts), the Streamlit fallback (app/lib.py) and the spec
(docs/superpowers/specs/2026-12-10-demo-flow-and-palette-design.md). The web front end has no JS test runner,
so the TypeScript source is read as text."""
import re
from pathlib import Path

from app.lib import RULE_COLOURS, TIER_COLOURS, VERDICT_COLOURS
from evidence.verdict.engine import VERDICT_LABELS

ROOT = Path(__file__).resolve().parent.parent
THEME_TS = (ROOT / "web/src/theme.ts").read_text()

SPEC = {
    "verdict": {"build": "#0A6B47", "upgrade": "#2B4C9B", "verify_first": "#C26A00", "relocate": "#7A5C99",
                "dont_build": "#D2D8D4", "not_enough_evidence": "#8A8F8C"},
    "tier": {"A": "#1E3A6E", "B": "#5C7FC0", "C": "#A9B9DB"},
    "rule": {"pass": "#0A6B47", "unknown": "#C26A00", "fail_no_listed_station": "#B3261E"},
}
INK = "#0E1513"


def rgb(hex_: str) -> list[int]:
    return [int(hex_[i:i + 2], 16) for i in (1, 3, 5)]


def ts_block(name: str) -> dict[str, list[int]]:
    """The `export const <name> ... = { key: [r, g, b], ... }` block of theme.ts as a dict."""
    body = re.search(rf"export const {name}\b[^=]*=\s*{{(.*?)}};", THEME_TS, re.S)
    assert body, f"{name} not found in theme.ts"
    return {k: [int(r), int(g), int(b)]
            for k, r, g, b in re.findall(r"(\w+):\s*\[(\d+),\s*(\d+),\s*(\d+)\]", body.group(1))}


def luminance(c: list[int]) -> float:
    s = [x / 255 for x in c]
    lin = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in s]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: list[int], b: list[int]) -> float:
    hi, lo = sorted([luminance(a), luminance(b)], reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def text_on(verdict: str) -> str:
    """Port of theme.ts onColour: the higher-contrast of ink and white against the fill."""
    fill = VERDICT_COLOURS[verdict]
    return "ink" if contrast(rgb(INK), fill) >= contrast([255, 255, 255], fill) else "white"


def test_streamlit_palette_matches_spec():
    assert VERDICT_COLOURS == {k: rgb(v) for k, v in SPEC["verdict"].items()}
    assert TIER_COLOURS == {k: rgb(v) for k, v in SPEC["tier"].items()}
    assert RULE_COLOURS == {k: rgb(v) for k, v in SPEC["rule"].items()}


def test_web_and_streamlit_palettes_match():
    assert ts_block("VERDICT_RGB") == VERDICT_COLOURS
    assert ts_block("TIER_RGB") == TIER_COLOURS
    assert ts_block("RULE_RGB") == RULE_COLOURS


def test_palettes_cover_every_verdict():
    assert set(VERDICT_COLOURS) == set(VERDICT_LABELS) == set(ts_block("VERDICT_RGB"))


def test_pill_text_colour_per_verdict():
    assert text_on("build") == "white" and text_on("upgrade") == "white"
    assert text_on("verify_first") == "ink" and text_on("dont_build") == "ink"
    on_colour = re.search(r"export function onColour.*?\n}", THEME_TS, re.S).group(0)
    assert INK.lower() in on_colour.lower() and "0.35" not in on_colour   # picks by contrast, not a fixed cut
