// Map colours. Verdict, tier and rule colours match app/lib.py so the map, the Streamlit fallback and the brief agree.
export type RGB = [number, number, number];

export const VERDICT_RGB: Record<string, RGB> = {
  build: [215, 48, 39],
  upgrade: [244, 109, 67],
  verify_first: [254, 224, 144],
  relocate: [116, 173, 209],
  dont_build: [69, 117, 180],
  not_enough_evidence: [189, 189, 189],
};
export const TIER_RGB: Record<string, RGB> = { A: [0, 104, 55], B: [102, 189, 99], C: [253, 174, 97] };
export const RULE_RGB: Record<string, RGB> = {
  pass: [26, 152, 80],
  unknown: [254, 224, 139],
  fail_no_listed_station: [215, 48, 39],
};

export const css = (c: RGB) => `rgb(${c[0]} ${c[1]} ${c[2]})`;
export const verdictCss = (v: string | null | undefined) => css(VERDICT_RGB[v ?? ""] ?? [189, 189, 189]);

/** Text colour that stays readable on a verdict fill (WCAG relative luminance). */
export function onColour(c: RGB): string {
  const l = c.map((x) => { const s = x / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2] > 0.35 ? "#15171c" : "#ffffff";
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
