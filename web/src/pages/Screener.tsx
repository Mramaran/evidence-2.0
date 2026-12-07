import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { GeoJsonLayer, ScatterplotLayer } from "@deck.gl/layers";
import type { Layer } from "@deck.gl/core";
import { AlertTriangle, Info, MapPin } from "lucide-react";
import { api, useLoad, type ScreenResult, type VerdictResult } from "../api";
import { useMeta } from "../App";
import { ErrorBox, Loading, Segmented, VerdictPill } from "../components";
import { DeckMap, boundsOf, coordsOf } from "../DeckMap";
import { VERDICT_RGB } from "../theme";

export default function Screener() {
  const meta = useMeta();
  const geo = useLoad("pune", api.pune);
  const [lat, setLat] = useState(Number(meta.centre[1].toFixed(5)));
  const [lon, setLon] = useState(Number(meta.centre[0].toFixed(5)));
  const [category, setCategory] = useState(meta.categories[0] ?? "");
  const [cls, setCls] = useState(meta.classes.some((c) => c.id === "car") ? "car" : meta.classes[0].id);
  const [year, setYear] = useState(meta.years[0]);
  const [res, setRes] = useState<ScreenResult | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [verdicts, setVerdicts] = useState<VerdictResult | null>(null);

  const valid = Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180;
  useEffect(() => {
    if (!valid || !category) return;
    let live = true;
    const t = setTimeout(() => api.screen({ lat, lon, category, charger_class: cls, year })
      .then((r) => live && (setRes(r), setErr(null)), (e) => live && setErr(e.message)), 150);
    return () => { live = false; clearTimeout(t); };
  }, [lat, lon, category, cls, year, valid]);
  useEffect(() => { api.verdicts({ charger_class: cls, year }).then(setVerdicts, (e) => setErr(e.message)); }, [cls, year]);

  const bounds = useMemo(() => geo.data ? boundsOf(coordsOf(geo.data.boundary.features[0]?.geometry)) : null, [geo.data]);
  const layers = useMemo(() => {
    if (!geo.data || !verdicts) return [] as Layer[];
    const by = new Map(verdicts.cells.map((c) => [c.cell, c.verdict]));
    return [
      new GeoJsonLayer({ id: "boundary", data: geo.data.boundary as never, filled: true, stroked: true,
        getFillColor: [250, 249, 245, 255], getLineColor: [40, 42, 48, 255], lineWidthMinPixels: 2 }),
      new GeoJsonLayer({ id: "cells", data: geo.data.cells as never, filled: true, stroked: true, pickable: true,
        getFillColor: (f: { properties: { cell: string } }) => [...(VERDICT_RGB[by.get(f.properties.cell) ?? ""] ?? [189, 189, 189]), 150] as [number, number, number, number],
        getLineColor: [255, 255, 255, 180], lineWidthMinPixels: 0.5, updateTriggers: { getFillColor: verdicts } }),
      ...(res?.cell ? [new GeoJsonLayer({ id: "sel", data: { type: "FeatureCollection", features: geo.data.cells.features.filter((f) => f.properties.cell === res.cell) } as never,
        filled: false, stroked: true, getLineColor: [21, 23, 28, 255], lineWidthMinPixels: 3 })] : []),
      new ScatterplotLayer({ id: "pin", data: valid ? [[lon, lat]] : [], getPosition: (d: [number, number]) => d,
        getFillColor: [21, 23, 28], getLineColor: [255, 255, 255], stroked: true, lineWidthMinPixels: 2, radiusMinPixels: 7, getRadius: 40 }),
    ];
  }, [geo.data, verdicts, res, lat, lon, valid]);

  return (
    <div className="page-pad">
      <div className="page-head">
        <h1>Proposal screener</h1>
        <p>Check a proposed site, such as a PM E-DRIVE proposal, before money is committed. Click the map or enter coordinates;
          the screener reports the verdict for the H3 cell the site falls in.</p>
      </div>
      <div className="screener">
        <div className="panel panel-pad form">
          <div className="pair">
            <div className="field"><label htmlFor="lat">Latitude</label>
              <input id="lat" className="input mono" type="number" step={0.0001} min={-90} max={90} value={lat}
                onChange={(e) => setLat(e.target.valueAsNumber)} /></div>
            <div className="field"><label htmlFor="lon">Longitude</label>
              <input id="lon" className="input mono" type="number" step={0.0001} min={-180} max={180} value={lon}
                onChange={(e) => setLon(e.target.valueAsNumber)} /></div>
          </div>
          {!valid && <span className="small" style={{ color: "var(--conflict-ink)" }}>Enter a latitude between −90 and 90 and a longitude between −180 and 180.</span>}
          <div className="field"><label htmlFor="cat">Site category</label>
            <select id="cat" className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
              {meta.categories.map((c) => <option key={c}>{c}</option>)}
            </select></div>
          <div className="field"><span className="eyebrow">Charger class</span>
            <Segmented label="Charger class" value={cls} options={meta.classes} onChange={setCls} /></div>
          <div className="field"><span className="eyebrow">Year</span>
            <Segmented label="Year" value={year} options={meta.years.map((y, i) => ({ id: y, label: i === 0 ? `${y} today` : String(y) }))} onChange={setYear} /></div>

          <hr style={{ border: 0, borderTop: "1px solid var(--rule)", margin: "4px 0" }} />
          {err && <ErrorBox error={err} />}
          {res && (
            <div className="result" aria-live="polite">
              {!res.in_pilot ? (
                <div className="callout conflict"><AlertTriangle size={16} aria-hidden />Outside pilot coverage: this point is not in a cell of the pilot area, so no verdict is given.</div>
              ) : res.verdict == null ? (
                <p>Cell <span className="mono">{res.cell}</span>: no verdict for this class and year.</p>
              ) : (
                <>
                  <div>
                    <div className="eyebrow">Verdict for the cell</div>
                    <div style={{ display: "flex", gap: 10, alignItems: "center", marginTop: 4 }}>
                      <VerdictPill verdict={res.verdict} label={res.verdict_label!} />
                      <Link className="mono small" to={`/pune?cell=${res.cell}&class=${cls}&year=${year}`}>{res.cell}</Link>
                    </div>
                  </div>
                  <dl className="kv">
                    {res.use_text && (<><dt>One new charger</dt><dd>{res.use_text}</dd></>)}
                    <dt>Rule check</dt><dd>{res.rule_text}</dd>
                    <dt>Conflict</dt><dd>{res.conflict ?? "None"}</dd>
                  </dl>
                </>
              )}
              {res.in_pilot && (
                <div className="callout" style={{ background: "var(--sunk)" }}>
                  <Info size={16} aria-hidden />
                  <div className="small"><strong>PM E-DRIVE note for {category}</strong> (information only, not an eligibility decision): {res.category_note ?? "no note recorded for this category."}</div>
                </div>
              )}
            </div>
          )}
        </div>
        <div className="mapbox" style={{ height: 620 }}>
          {geo.error ? <ErrorBox error={geo.error} /> : !geo.data ? <Loading what="the map" /> : (
            <DeckMap layers={layers} bounds={bounds} padding={30}
              tooltip={(info) => info.layer?.id === "cells" ? "Click to screen this point" : null}
              onClick={(info) => { if (info.coordinate) { setLon(Number(info.coordinate[0].toFixed(5))); setLat(Number(info.coordinate[1].toFixed(5))); } }}>
              <div className="overlay small" style={{ left: 12, top: 12, padding: "6px 10px", display: "flex", gap: 6, alignItems: "center" }}>
                <MapPin size={14} aria-hidden />Click anywhere to place the proposed site
              </div>
            </DeckMap>
          )}
        </div>
      </div>
    </div>
  );
}
