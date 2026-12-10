import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { GeoJsonLayer, ScatterplotLayer } from "@deck.gl/layers";
import type { Layer, PickingInfo } from "@deck.gl/core";
import { RotateCcw, Search, SlidersHorizontal } from "lucide-react";
import { api, useLoad, type Card, type Range, type Thresholds, type VerdictResult } from "../api";
import { useMeta } from "../App";
import { ErrorBox, Loading, Segmented, Swatch } from "../components";
import { DeckMap, boundsOf, coordsOf } from "../DeckMap";
import { RULE_RGB, TIER_RGB, VERDICT_RGB, ramp } from "../theme";
import { CellCard } from "./CellCard";

type LayerKey = "verdict" | "demand" | "access" | "chargers" | "rule";
const LAYER_LABELS: Record<LayerKey, string> = {
  verdict: "Verdict", demand: "Demand", access: "Accessibility", chargers: "Chargers by tier", rule: "Rule check",
};

function useDebounced<T>(value: T, ms: number): T {
  const [v, set] = useState(value);
  useEffect(() => { const t = setTimeout(() => set(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}

function Slider({ label, r, value, onChange, fmt }: {
  label: string; r: Range; value: number; onChange: (v: number) => void; fmt: (v: number) => string;
}) {
  const moved = Math.abs(value - r.default) > r.step / 2;
  return (
    <label className="slider">
      <span className="top"><span>{label}</span><output className={moved ? "moved" : undefined}>{fmt(value)}</output></span>
      <input type="range" min={r.min} max={r.max} step={r.step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
      <span className="small muted">Pipeline default {fmt(r.default)}</span>
    </label>
  );
}

function CellPicker({ order, labels, onPick, current }: {
  order: { cell: string; verdict: string }[]; labels: Record<string, string>; onPick: (c: string) => void; current: string | null;
}) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const list = useMemo(() => {
    const s = q.trim().toLowerCase();
    return (s ? order.filter((o) => o.cell.includes(s) || labels[o.verdict].toLowerCase().includes(s)) : order).slice(0, 120);
  }, [q, order, labels]);
  const pick = (c: string) => { onPick(c); setOpen(false); setQ(""); };
  return (
    <div className="picker">
      <label className="field">
        <span className="eyebrow">Find a cell</span>
        <span style={{ position: "relative" }}>
          <Search size={16} style={{ position: "absolute", left: 10, top: 11, color: "var(--ink-3)" }} aria-hidden />
          <input className="input" style={{ paddingLeft: 32 }} role="combobox" aria-expanded={open} aria-controls="cell-list"
            placeholder={current ?? "Type a cell ID or a verdict"} value={q}
            onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)}
            onChange={(e) => { setQ(e.target.value); setActive(0); setOpen(true); }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, list.length - 1)); }
              if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
              if (e.key === "Enter" && list[active]) pick(list[active].cell);
              if (e.key === "Escape") setOpen(false);
            }} />
        </span>
      </label>
      {open && list.length > 0 && (
        <ul className="picker-list" id="cell-list" role="listbox">
          {list.map((o, i) => (
            <li key={o.cell} role="option" aria-selected={o.cell === current}>
              <button type="button" data-active={i === active} onMouseDown={(e) => e.preventDefault()} onClick={() => pick(o.cell)}>
                <Swatch verdict={o.verdict} /><span className="mono">{o.cell}</span><span className="lbl">{labels[o.verdict]}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function PuneMap() {
  const meta = useMeta();
  const [params, setParams] = useSearchParams();
  const geo = useLoad("pune", api.pune);
  const r = meta.ranges;

  const cls = params.get("class") ?? (meta.classes.some((c) => c.id === "car") ? "car" : meta.classes[0].id);
  const year = Number(params.get("year") ?? meta.years[0]);
  const cell = params.get("cell");
  const setParam = (k: string, v: string | null) => setParams((p) => { const n = new URLSearchParams(p); if (v == null) n.delete(k); else n.set(k, v); return n; }, { replace: true });

  const [layers, setLayers] = useState<Record<LayerKey, boolean>>({ verdict: true, demand: false, access: false, chargers: false, rule: false });
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [t, setT] = useState<Thresholds>({
    need_high_quantile: r.need_high_quantile.default, access_low: r.access_low.default, very_low: r.very_low.default,
  });
  const thresholds = useDebounced(t, 180);

  const [result, setResult] = useState<VerdictResult | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    api.verdicts({ charger_class: cls, year, ...thresholds }).then((v) => live && setResult(v), (e) => live && setErr(e.message));
    return () => { live = false; };
  }, [cls, year, thresholds]);

  const [card, setCard] = useState<Card | null>(null);
  const [cardErr, setCardErr] = useState<string | null>(null);
  const cardReq = useRef(0);
  useEffect(() => {
    if (!cell) { setCard(null); return; }
    const id = ++cardReq.current;
    setCardErr(null);
    api.card({ cell, year, ...thresholds }).then((c) => id === cardReq.current && setCard(c),
      (e) => id === cardReq.current && setCardErr(e.message));
  }, [cell, year, thresholds]);

  const labels = useMemo(() => Object.fromEntries(meta.verdicts.map((v) => [v.id, v.label])), [meta]);
  const byCell = useMemo(() => new Map(result?.cells.map((c) => [c.cell, c]) ?? []), [result]);
  const centres = useMemo(() => new Map(geo.data?.cells.features.map((f) => [String(f.properties.cell), [Number(f.properties.lon), Number(f.properties.lat)] as [number, number]]) ?? []), [geo.data]);
  const bounds = useMemo(() => geo.data ? boundsOf(coordsOf(geo.data.boundary.features[0]?.geometry) ) ?? boundsOf((function* () { for (const f of geo.data!.cells.features) yield* coordsOf(f.geometry); })()) : null, [geo.data]);

  const deckLayers = useMemo(() => {
    if (!geo.data || !result) return [] as Layer[];
    const g = geo.data;
    const cellsFc = g.cells;
    const ids = cellsFc.features.map((f) => String(f.properties.cell));
    const demand = ramp(ids.map((id) => byCell.get(id)?.kwh_p50 ?? null), [255, 247, 188], [204, 76, 2]);
    const access = ramp(ids.map((id) => byCell.get(id)?.access ?? null), [237, 248, 251], [0, 109, 44]);
    const fill = (id: string, i: number): [number, number, number, number] => {
      const c = byCell.get(id);
      if (layers.verdict && c) {
        if (c.verdict === "not_enough_evidence") return [0, 0, 0, 0]; // drawn as an outline below, never colour alone
        const rgb = VERDICT_RGB[c.verdict] ?? [189, 189, 189];
        return [...rgb, hidden.has(c.verdict) ? 25 : 200] as [number, number, number, number];
      }
      if (layers.demand) return demand[i];
      if (layers.access) return access[i];
      return [0, 0, 0, 0];
    };
    const outlined = (id: string) => layers.verdict && byCell.get(id)?.verdict === "not_enough_evidence"
      && !hidden.has("not_enough_evidence");
    const out: Layer[] = [
      new GeoJsonLayer({ id: "boundary", data: g.boundary as never, filled: true, stroked: true,
        getFillColor: [250, 249, 245, 255], getLineColor: [40, 42, 48, 255], lineWidthMinPixels: 2 }),
    ];
    if (layers.rule) out.push(new GeoJsonLayer({
      id: "rule", data: g.squares as never, filled: true, stroked: true, pickable: true,
      getFillColor: (f: { properties: { result: string } }) => [...(RULE_RGB[f.properties.result] ?? [200, 200, 200]), 110] as [number, number, number, number],
      getLineColor: [120, 120, 120, 160], lineWidthMinPixels: 0.5,
    }));
    if (layers.verdict || layers.demand || layers.access) out.push(new GeoJsonLayer({
      id: "cells", data: cellsFc as never, filled: true, stroked: true, pickable: true,
      getFillColor: (f: { properties: { cell: string } }, { index }: { index: number }) => fill(f.properties.cell, index),
      getLineColor: (f: { properties: { cell: string } }) => (outlined(f.properties.cell)
        ? [...VERDICT_RGB.not_enough_evidence, 255] : [255, 255, 255, 200]) as [number, number, number, number],
      getLineWidth: (f: { properties: { cell: string } }) => (outlined(f.properties.cell) ? 1.5 : 0.6),
      lineWidthUnits: "pixels",
      updateTriggers: { getFillColor: [result, layers, [...hidden].join()], getLineColor: [result, layers, [...hidden].join()], getLineWidth: [result, layers, [...hidden].join()] },
      transitions: { getFillColor: 250 },
    }));
    out.push(new GeoJsonLayer({ id: "roads", data: g.roads as never, stroked: true, filled: false,
      getLineColor: [70, 72, 80, 130], lineWidthMinPixels: 0.8 }));
    if (layers.chargers) out.push(new ScatterplotLayer({
      id: "chargers", data: g.sites, pickable: true, getPosition: (d: { position: [number, number] }) => d.position,
      getFillColor: (d: { tier: string }) => TIER_RGB[d.tier] ?? [150, 150, 150], getLineColor: [14, 21, 19],
      stroked: true, lineWidthMinPixels: 1, getRadius: 60, radiusMinPixels: 5,
    }));
    const sel = cell ? cellsFc.features.filter((f) => f.properties.cell === cell) : [];
    if (sel.length) out.push(new GeoJsonLayer({ id: "selected", data: { type: "FeatureCollection", features: sel } as never,
      filled: false, stroked: true, getLineColor: [14, 21, 19, 255], lineWidthMinPixels: 3.5 }));
    return out;
  }, [geo.data, result, byCell, layers, hidden, cell]);

  const tooltip = (info: PickingInfo): string | null => {
    const o = info.object as { properties?: Record<string, unknown>; tier?: string; name?: string | null } | undefined;
    if (!o) return null;
    if (info.layer?.id === "chargers") return `Tier ${o.tier}${o.name ? ` · ${o.name}` : ""}`;
    if (info.layer?.id === "rule") return `Rule check: ${meta.rule_wording[String(o.properties?.result)] ?? o.properties?.result}`;
    const c = byCell.get(String(o.properties?.cell));
    if (!c) return null;
    const bits = [`${c.cell}`, labels[c.verdict]];
    if (c.kwh_p50 != null) bits.push(`need P50 ${Math.round(c.kwh_p50)} kWh/day`);
    return bits.join(" · ");
  };

  const reset = () => setT({ need_high_quantile: r.need_high_quantile.default, access_low: r.access_low.default, very_low: r.very_low.default });
  const anyMoved = (Object.keys(t) as (keyof Thresholds)[]).some((k) => Math.abs(t[k] - r[k].default) > r[k].step / 2);

  if (geo.error || err) return <ErrorBox error={geo.error ?? err!} />;
  if (!geo.data || !result) return <Loading what="the Pune map" />;

  return (
    <div className="pune">
      <div className="mapbox">
        <DeckMap layers={deckLayers} bounds={bounds} tooltip={tooltip} padding={60}
          onClick={(info) => { const id = (info.object as { properties?: { cell?: string } } | undefined)?.properties?.cell; if (id) setParam("cell", id); }}>
          <div className="overlay controls">
            <div className="row">
              <Segmented label="Charger class" value={cls} options={meta.classes} onChange={(v) => setParam("class", v)} />
            </div>
            <div className="row">
              <Segmented label="Year" value={year} options={meta.years.map((y, i) => ({ id: y, label: i === 0 ? `${y} today` : String(y) }))}
                onChange={(v) => setParam("year", String(v))} />
            </div>
            <div>
              <div className="eyebrow" style={{ marginBottom: 6 }}>Layers</div>
              <div className="layers">
                {(Object.keys(LAYER_LABELS) as LayerKey[]).map((k) => (
                  <button key={k} type="button" className="chip" aria-pressed={layers[k]}
                    onClick={() => setLayers((l) => {
                      const n = { ...l, [k]: !l[k] };
                      // Verdict, demand and accessibility fill the same hexagons: one at a time.
                      if (n[k] && (k === "verdict" || k === "demand" || k === "access"))
                        for (const o of ["verdict", "demand", "access"] as LayerKey[]) if (o !== k) n[o] = false;
                      return n;
                    })}>{LAYER_LABELS[k]}</button>
                ))}
              </div>
            </div>
          </div>

          <details className="overlay thresholds" open={anyMoved || undefined}>
            <summary><SlidersHorizontal size={16} aria-hidden />Thresholds
              <span className="small muted" style={{ marginLeft: "auto", fontWeight: 400 }}>{anyMoved ? "moved" : "pipeline defaults"}</span>
            </summary>
            <div className="body">
              <Slider label="Need: high above this quantile" r={r.need_high_quantile} value={t.need_high_quantile}
                onChange={(v) => setT((s) => ({ ...s, need_high_quantile: v }))} fmt={(v) => v.toFixed(2)} />
              <Slider label="Accessibility: low below" r={r.access_low} value={t.access_low}
                onChange={(v) => setT((s) => ({ ...s, access_low: v }))} fmt={(v) => v.toFixed(2)} />
              {meta.use_on && (
                <Slider label={`Expected use: very low below (${meta.estimate_label})`} r={r.very_low} value={t.very_low}
                  onChange={(v) => setT((s) => ({ ...s, very_low: v }))} fmt={(v) => `${(v * 100).toFixed(1)}%`} />
              )}
              <div className="changed" aria-live="polite">
                <strong>{result.changed}</strong> of {result.total} cells change verdict
              </div>
              <button className="btn ghost sm" type="button" onClick={reset} disabled={!anyMoved}><RotateCcw size={14} aria-hidden />Reset to pipeline defaults</button>
            </div>
          </details>

          <div className="overlay legend legend-pos">
            {layers.verdict ? (
              <>
                <div className="eyebrow" style={{ padding: "2px 6px 4px" }}>Verdict · click to filter</div>
                {meta.verdicts.map((v) => (
                  <button key={v.id} type="button" aria-pressed={!hidden.has(v.id)}
                    onClick={() => setHidden((h) => { const n = new Set(h); if (n.has(v.id)) n.delete(v.id); else n.add(v.id); return n; })}>
                    <Swatch verdict={v.id} />{v.label}<span className="count">{result.counts[v.id] ?? 0}</span>
                  </button>
                ))}
              </>
            ) : (
              <div className="small muted" style={{ padding: 6, maxWidth: 220 }}>
                {layers.demand && <>Demand P50, kWh/day: light is low, dark is high. {meta.demand_label}.</>}
                {layers.access && <>Accessibility: light is low, dark green is high.</>}
                {!layers.demand && !layers.access && <>Turn on a hexagon layer to colour the cells.</>}
              </div>
            )}
            {layers.chargers && <div className="small muted" style={{ padding: "6px 6px 2px", display: "flex", gap: 10 }}>
              {Object.entries(TIER_RGB).map(([k, c]) => <span key={k} style={{ display: "inline-flex", gap: 4, alignItems: "center" }}><span className="swatch" style={{ background: `rgb(${c})`, borderRadius: 99 }} />Tier {k}</span>)}
            </div>}
            {layers.rule && <div className="small muted" style={{ padding: "6px 6px 2px" }}>
              1 km squares: {Object.entries(RULE_RGB).map(([k, c]) => <span key={k} style={{ display: "inline-flex", gap: 4, alignItems: "center", marginRight: 8 }}><span className="swatch" style={{ background: `rgb(${c})` }} />{meta.rule_wording[k]}</span>)}
            </div>}
          </div>
        </DeckMap>
      </div>

      <aside className="dossier" aria-label="Cell details">
        <CellPicker order={result.headline} labels={labels} current={cell} onPick={(c) => setParam("cell", c)} />
        {cardErr ? <ErrorBox error={cardErr} /> : !cell ? (
          <div className="empty">
            <p style={{ fontSize: 17, color: "var(--ink)", fontWeight: 600, margin: "0 0 6px" }}>Pick a cell</p>
            <p style={{ margin: 0 }}>Click a hexagon on the map, or search by cell ID or verdict. The card shows the verdict for every
              charger class, the numbers behind it, what is unknown and the next action.</p>
          </div>
        ) : !card || card.cell !== cell ? <Loading what="the cell card" /> : (
          <CellCard card={card} thresholds={thresholds} centre={centres.get(cell)} />
        )}
      </aside>
    </div>
  );
}
