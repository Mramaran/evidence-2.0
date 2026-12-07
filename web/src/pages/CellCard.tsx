import { useState } from "react";
import { AlertTriangle, Download, HelpCircle } from "lucide-react";
import { api, type Card, type ClassCard, type Thresholds } from "../api";
import { VerdictPill } from "../components";
import { css, TIER_RGB, verdictCss } from "../theme";

const CRITERIA: Record<string, [string, string]> = {
  unmet_demand: ["Unmet demand", "#b2182b"],
  coverage_gap: ["Coverage gap", "#ef8a62"],
  road_access: ["Road access", "#4d4d4d"],
  policy_priority: ["Policy priority", "#2166ac"],
  readiness: ["Readiness", "#67a9cf"],
  cost_risk: ["Cost risk", "#999999"],
};

function Confidence({ level }: { level: string }) {
  const n = { low: 1, medium: 2, high: 3 }[level] ?? 0;
  return (
    <span className="conf" aria-label={`Confidence ${level}`}>
      <span className="bars" aria-hidden>{[1, 2, 3].map((i) => <i key={i} className={i <= n ? "on" : ""} />)}</span>
      {level} confidence
    </span>
  );
}

function tierRgb(label: string) {
  const m = label.match(/^Tier ([ABC])$/);
  return m ? TIER_RGB[m[1]] : ([190, 190, 190] as [number, number, number]);
}

function Candidates({ list }: { list: ClassCard["candidates"] }) {
  if (!list.length) return <p className="small muted">No candidate sites listed in or next to this cell.</p>;
  const max = Math.max(...list.map((c) => c.contributions.reduce((a, x) => a + Math.max(0, x.value ?? 0), 0)), 0.0001);
  return (
    <div className="cands">
      <h4>Ranked candidate sites</h4>
      <table className="data">
        <thead><tr><th>#</th><th>Site</th><th>Score and what drives it</th></tr></thead>
        <tbody>
          {list.map((c, i) => (
            <tr key={i}>
              <td className="num">{i + 1}</td>
              <td>{c.name}<div className="small muted">{c.kind}</div></td>
              <td>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span className="mono small">{c.score.toFixed(2)}</span>
                  <div className="scorebar" style={{ flex: 1 }}>
                    {c.contributions.filter((x) => !x.missing && (x.value ?? 0) > 0).map((x) => (
                      <div key={x.criterion} title={`${CRITERIA[x.criterion]?.[0] ?? x.criterion}: ${x.value!.toFixed(2)}`}
                        style={{ width: `${(100 * x.value!) / max}%`, background: CRITERIA[x.criterion]?.[1] ?? "#888" }} />
                    ))}
                  </div>
                </div>
                {c.contributions.some((x) => x.missing) && (
                  <div className="small muted">Missing: {c.contributions.filter((x) => x.missing).map((x) => CRITERIA[x.criterion]?.[0] ?? x.criterion).join(", ")} (a missing factor, not a zero)</div>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="small muted" style={{ display: "flex", flexWrap: "wrap", gap: "4px 12px", marginTop: 6 }}>
        {Object.entries(CRITERIA).map(([k, [label, col]]) => (
          <span key={k} style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
            <span className="swatch" style={{ background: col, width: 10, height: 10 }} />{label}
          </span>
        ))}
      </div>
    </div>
  );
}

function ClassSection({ c, estimate }: { c: ClassCard; estimate: string }) {
  const hasConflict = c.conflict && c.conflict !== "None";
  return (
    <section className="klass" aria-label={`${c.class_label}: ${c.verdict_label}`}>
      <div className="klass-head">
        <h3>{c.class_label}</h3>
        <VerdictPill verdict={c.verdict} label={c.verdict_label} />
        <span style={{ marginLeft: "auto" }}><Confidence level={c.confidence} /></span>
      </div>
      <p className="why">{c.reasons.join("; ")}.</p>

      <div className="need">
        <span className="eyebrow">Need · P10 – P50 – P90</span>
        <span className="range">{c.need}</span>
        <span className="small muted">{c.need_label}</span>
      </div>

      <dl className="kv">
        <dt>Stability</dt><dd>{c.stability_text}</dd>
        <dt>Supply in reach</dt>
        <dd className="tiers">
          {Object.entries(c.supply).map(([k, n]) => (
            <span key={k} className="tier"><span className="swatch" style={{ background: css(tierRgb(k)) }} />{k} <b>{n}</b></span>
          ))}
        </dd>
        {c.use_on && (
          <>
            <dt>Expected use</dt>
            <dd>{c.use_text ?? "not available"}, {estimate}{c.use_rank ? `; ${c.use_rank} within the city` : ""}</dd>
            {c.new_use && (<><dt>One new charger</dt><dd>{c.new_use}, {estimate}</dd></>)}
          </>
        )}
        <dt>Rule check</dt><dd>{c.rule}</dd>
        {c.config && (
          <>
            <dt>Configuration</dt>
            <dd><span className="mono">{c.config.ports_min} – {c.config.ports_max}</span> ports at <span className="mono">{c.config.kw_per_port} kW</span> (indicative)</dd>
          </>
        )}
        {c.unknowns.length > 0 && (<><dt>Unknowns</dt><dd>{c.unknowns.join(" ")}</dd></>)}
      </dl>

      {hasConflict && (
        <div className="callout conflict" style={{ marginTop: 12 }}>
          <AlertTriangle size={16} aria-hidden /><div><strong>Conflict:</strong> {c.conflict}</div>
        </div>
      )}
      <div className="next"><span className="eyebrow">Next action</span><div>{c.next_action}</div></div>

      <details className="numbers">
        <summary><HelpCircle size={14} style={{ marginRight: 6 }} aria-hidden />Numbers behind this verdict</summary>
        <ul>{c.numbers.map((n) => <li key={n}>{n}</li>)}</ul>
      </details>

      {(c.verdict === "build" || c.verdict === "upgrade") && <Candidates list={c.candidates} />}
    </section>
  );
}

export function CellCard({ card, thresholds, centre }: { card: Card; thresholds: Thresholds; centre?: [number, number] }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <div className="card">
      <div className="card-head">
        <span className="eyebrow">H3 cell · {card.year_label}{centre ? ` · ${centre[1].toFixed(4)}, ${centre[0].toFixed(4)}` : ""}</span>
        <span className="cellid">{card.cell}</span>
        <div className="headline">
          <span className="big-swatch" style={{ background: verdictCss(card.headline) }} aria-hidden />
          <div>
            <div className="eyebrow">Headline verdict</div>
            <div className="verdict">{card.headline_label}</div>
          </div>
        </div>
        {card.thresholds_moved.length > 0 && (
          <div className="moved-note">
            Thresholds moved: verdicts re-run at {card.thresholds_moved.map((t) => `${t.name} ${t.pipeline} → ${t.now}`).join("; ")}.
            Stability was measured only at the pipeline's cut-offs, so it is not shown.
          </div>
        )}
      </div>
      {card.classes.map((c) => <ClassSection key={c.charger_class} c={c} estimate={card.estimate_label} />)}
      <div className="card-foot">
        <button className="btn" disabled={busy} onClick={async () => {
          setBusy(true); setErr(null);
          try { await api.brief({ cell: card.cell, year: card.year, ...thresholds }); }
          catch (e) { setErr((e as Error).message); }
          finally { setBusy(false); }
        }}>
          <Download size={16} aria-hidden />{busy ? "Preparing…" : "Download decision brief"}
        </button>
        <span className="small muted">HTML, opens offline</span>
        {err && <span className="small" style={{ color: "var(--conflict-ink)" }}>{err}</span>}
      </div>
    </div>
  );
}
