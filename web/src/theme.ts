// Map colours. Verdict, tier and rule colours match app/lib.py so the map, the Streamlit fallback and the brief agree.
export type RGB = [number, number, number];

export const VERDICT_RGB: Record<string, RGB> = {
  build: [10, 107, 71],
  upgrade: [43, 76, 155],
  verify_first: [194, 106, 0],
  relocate: [122, 92, 153],
  dont_build: [210, 216, 212],
  not_enough_evidence: [138, 143, 140],
};
export const TIER_RGB: Record<string, RGB> = { A: [30, 58, 110], B: [92, 127, 192], C: [169, 185, 219] };
export const RULE_RGB: Record<string, RGB> = {
  pass: [10, 107, 71],
  unknown: [194, 106, 0],
  fail_no_listed_station: [179, 38, 30],
};

export const css = (c: RGB) => `rgb(${c[0]} ${c[1]} ${c[2]})`;
export const verdictCss = (v: string | null | undefined) => css(VERDICT_RGB[v ?? ""] ?? [189, 189, 189]);

const INK: RGB = [14, 21, 19]; // #0E1513
const luminance = (c: RGB) => {
  const l = c.map((x) => { const s = x / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2];
};
const contrast = (a: RGB, b: RGB) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

/** Text colour that stays readable on a verdict fill: whichever of ink (#0E1513) and white has the higher WCAG contrast. */
export function onColour(c: RGB): string {
  return contrast(INK, c) >= contrast([255, 255, 255], c) ? "#0E1513" : "#ffffff";
}

/** Linear ramp over 0..max, grey for missing; same as the Streamlit layers. */
export function ramp(values: (number | null)[], low: RGB, high: RGB): [number, number, number, number][] {
  const top = Math.max(0, ...values.filter((v): v is number => v != null && Number.isFinite(v)));
  return values.map((v) => {
    if (v == null || !Number.isFinite(v)) return [200, 200, 200, 120];
    const t = top > 0 ? v / top : 0;
    return [...low.map((a, i) => Math.round(a + (high[i] - a) * t)), 190] as [number, number, number, number];
  });
}

export const fmtPct = (x: number | null | undefined, digits = 0) =>
  x == null ? "—" : `${(x * 100).toFixed(digits)}%`;
export const fmtInt = (x: number | null | undefined) => (x == null ? "—" : Math.round(x).toLocaleString("en-IN"));
