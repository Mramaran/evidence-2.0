import type { ReactNode } from "react";
import { verdictCss, VERDICT_RGB, onColour } from "./theme";

export function Segmented<T extends string | number>({ value, options, onChange, label }: {
  value: T; options: { id: T; label: string }[]; onChange: (v: T) => void; label: string;
}) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={String(o.id)} type="button" aria-pressed={o.id === value} onClick={() => onChange(o.id)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function VerdictPill({ verdict, label }: { verdict: string; label: string }) {
  const rgb = VERDICT_RGB[verdict] ?? [189, 189, 189];
  return (
    <span className={verdict === "not_enough_evidence" ? "pill outline" : "pill"}
      style={{ background: verdictCss(verdict), color: verdict === "not_enough_evidence" ? "var(--ink)" : onColour(rgb) }}>{label}</span>
  );
}

export function Swatch({ verdict }: { verdict: string }) {
  return <span className={verdict === "not_enough_evidence" ? "swatch outline" : "swatch"}
    style={{ background: verdictCss(verdict) }} aria-hidden />;
}

export function Loading({ what }: { what: string }) {
  return <div className="loading" role="status"><span className="spin" aria-hidden />Loading {what}…</div>;
}

export function ErrorBox({ error }: { error: string }) {
  return (
    <div className="error" role="alert">
      <strong>Could not load data.</strong> {error}
      <div className="small" style={{ marginTop: 6 }}>Is the server running? <span className="mono">python -m webapp</span></div>
    </div>
  );
}

const isNum = (v: unknown) => typeof v === "number" && Number.isFinite(v);
function show(v: unknown): ReactNode {
  if (v == null || v === "") return "not measured";
  if (isNum(v)) {
    const n = v as number;
    return Number.isInteger(n) ? n.toLocaleString("en-IN") : n.toLocaleString("en-IN", { maximumSignificantDigits: 4 });
  }
  return String(v);
}

export function DataTable({ columns, rows, maxHeight }: { columns: string[]; rows: Record<string, unknown>[]; maxHeight?: number }) {
  return (
    <div className="tablewrap" style={maxHeight ? { maxHeight } : undefined}>
      <table className="data">
        <thead><tr>{columns.map((c) => <th key={c} scope="col">{c.replace(/_/g, " ")}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {columns.map((c) => {
                const v = r[c];
                const cls = v == null || v === "" ? "null" : isNum(v) ? "num" : undefined;
                return <td key={c} className={cls}>{show(v)}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
