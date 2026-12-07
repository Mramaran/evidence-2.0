// deck.gl map without a basemap: no tiles are fetched, so it works offline. Outlines and roads make it readable.
import { useEffect, useRef, useState, type ReactNode } from "react";
import DeckGL from "@deck.gl/react";
import { WebMercatorViewport, type Layer, type PickingInfo } from "@deck.gl/core";

export type Bounds = [[number, number], [number, number]]; // [[west, south], [east, north]]

export function boundsOf(coords: Iterable<[number, number]>): Bounds | null {
  let w = Infinity, s = Infinity, e = -Infinity, n = -Infinity;
  for (const [x, y] of coords) {
    if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
    w = Math.min(w, x); e = Math.max(e, x); s = Math.min(s, y); n = Math.max(n, y);
  }
  return Number.isFinite(w) ? [[w, s], [e, n]] : null;
}

export function* coordsOf(geom: unknown): Generator<[number, number]> {
  const walk = function* (a: unknown): Generator<[number, number]> {
    if (Array.isArray(a) && typeof a[0] === "number") yield [a[0], a[1] as number];
    else if (Array.isArray(a)) for (const b of a) yield* walk(b);
  };
  const g = geom as { coordinates?: unknown } | null;
  if (g?.coordinates) yield* walk(g.coordinates);
}

export function DeckMap({ layers, bounds, tooltip, onClick, children, padding = 40 }: {
  layers: Layer[];
  bounds: Bounds | null;
  tooltip?: (info: PickingInfo) => string | null;
  onClick?: (info: PickingInfo) => void;
  children?: ReactNode;
  padding?: number;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [view, setView] = useState<Record<string, number> | null>(null);
  const [tip, setTip] = useState<{ x: number; y: number; text: string } | null>(null);
  const key = bounds ? bounds.flat().join(",") : "";

  useEffect(() => {
    const el = box.current;
    if (!el || !bounds) return;
    const fit = () => {
      const { width, height } = el.getBoundingClientRect();
      if (width < 50 || height < 50) return;
      const vp = new WebMercatorViewport({ width, height }).fitBounds(bounds, { padding });
      setView({ longitude: vp.longitude, latitude: vp.latitude, zoom: vp.zoom, pitch: 0, bearing: 0 });
    };
    fit();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  return (
    <div ref={box} style={{ position: "absolute", inset: 0 }}>
      {view && (
        <DeckGL
          initialViewState={view}
          controller={{ dragRotate: false, touchRotate: false }}
          layers={layers}
          getCursor={({ isHovering, isDragging }) => (isDragging ? "grabbing" : isHovering ? "pointer" : "grab")}
          onHover={(info) => {
            const text = tooltip?.(info) ?? null;
            setTip(text && info.x != null ? { x: info.x, y: info.y, text } : null);
          }}
          onClick={(info) => onClick?.(info)}
        />
      )}
      {tip && <div className="maptip" style={{ left: tip.x + 14, top: tip.y + 14 }}>{tip.text}</div>}
      {children}
    </div>
  );
}
