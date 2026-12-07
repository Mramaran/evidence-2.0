// Typed client for the local FastAPI server (webapp/server.py). Every number shown comes from these calls.
import { useEffect, useState } from "react";

export type FC = { type: "FeatureCollection"; features: { type: "Feature"; properties: Record<string, unknown>; geometry: unknown }[] };

export interface Range { min: number; max: number; step: number; default: number }
export interface Meta {
  pilot_name: string;
  classes: { id: string; label: string }[];
  years: number[];
  verdicts: { id: string; label: string }[];
  rule_wording: Record<string, string>;
  use_on: boolean;
  ranges: { need_high_quantile: Range; access_low: Range; very_low: Range };
  estimate_label: string;
  demand_label: string;
  centre: [number, number];
  categories: string[];
  banners: { synthetic: string | null; placeholder: string | null };
  headline: {
    verdict_counts: Record<string, number>;
    completeness_upper: number | null;
    register_size: number | null;
    stability_mean: number | null;
    matching: { precision: number | null; recall: number | null; n_scored: number } | null;
  };
}

export interface Thresholds { need_high_quantile: number; access_low: number; very_low: number }
export interface VerdictCell { cell: string; verdict: string; kwh_p50: number | null; access: number | null }
export interface VerdictResult {
  cells: VerdictCell[];
  changed: number;
  total: number;
  counts: Record<string, number>;
  headline: { cell: string; verdict: string }[];
  applied: Thresholds;
}

export interface Candidate {
  kind: string; name: string; score: number;
  contributions: { criterion: string; value: number | null; missing: boolean }[];
}
export interface ClassCard {
  charger_class: string; class_label: string; verdict: string; verdict_label: string;
  reasons: string[]; confidence: string; stability_text: string;
  need: string; need_label: string; numbers: string[]; supply: Record<string, number>;
  rule: string; conflict: string; unknowns: string[]; next_action: string;
  use_on: boolean; use_text: string | null; use_rank: string | null; new_use: string | null;
  candidates: Candidate[];
  config: { ports_min: number; ports_max: number; kw_per_port: number } | null;
}
export interface Card {
  cell: string; year: number; year_label: string; headline: string | null; headline_label: string;
  classes: ClassCard[]; estimate_label: string;
  thresholds_moved: { name: string; pipeline: number; now: number }[];
}

export interface ScreenResult {
  in_pilot: boolean; cell: string | null; verdict: string | null; verdict_label: string | null;
  use_text: string | null; rule_text?: string; conflict: string | null; category_note: string | null;
}

export type Block =
  | { type: "flags"; items: string[] }
  | { type: "fact"; label: string; value: string; detail: string }
  | { type: "text"; text: string }
  | { type: "table"; columns: string[]; rows: Record<string, unknown>[] }
  | { type: "missing"; label: string; reason: string }
  | { type: "tiers"; label: string; shares: Record<string, number> }
  | { type: "counts"; label: string; counts: { verdict: string; label: string; n: number }[] };
export interface EvidenceReport { sections: { id: string; title: string; blocks: Block[] }[] }

export interface Overview {
  states: FC; state_rows: Record<string, unknown>[]; stations_as_of: string; ev_as_of: string;
  points: [number, number, number][]; districts: FC; district_rows: Record<string, unknown>[];
  open_data_label: string;
}
export interface PuneGeo {
  boundary: FC; roads: FC; squares: FC; cells: FC;
  sites: { position: [number, number]; tier: string; name: string | null }[];
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`);
  return r.json() as Promise<T>;
}

export const api = {
  meta: () => call<Meta>("/api/meta"),
  overview: () => call<Overview>("/api/overview"),
  evidence: () => call<EvidenceReport>("/api/evidence"),
  pune: () => call<PuneGeo>("/api/geo/pune"),
  verdicts: (q: { charger_class: string; year: number } & Partial<Thresholds>) => call<VerdictResult>("/api/verdicts", q),
  card: (q: { cell: string; year: number } & Partial<Thresholds>) => call<Card>("/api/card", q),
  screen: (q: { lat: number; lon: number; category: string; charger_class: string; year: number }) =>
    call<ScreenResult>("/api/screen", q),
  async brief(q: { cell: string; year: number } & Partial<Thresholds>) {
    const r = await fetch("/api/brief", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(q) });
    if (!r.ok) throw new Error(`brief: ${r.status}`);
    const url = URL.createObjectURL(await r.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: `brief_${q.cell}_${q.year}.html` });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};

// Static resources are fetched once per session.
const cache = new Map<string, Promise<unknown>>();
export function once<T>(key: string, f: () => Promise<T>): Promise<T> {
  if (!cache.has(key)) cache.set(key, f().catch((e) => { cache.delete(key); throw e; }));
  return cache.get(key) as Promise<T>;
}

export function useLoad<T>(key: string, f: () => Promise<T>): { data?: T; error?: string } {
  const [state, set] = useState<{ data?: T; error?: string }>({});
  useEffect(() => {
    let live = true;
    once(key, f).then((data) => live && set({ data }), (e: Error) => live && set({ error: e.message }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return state;
}
