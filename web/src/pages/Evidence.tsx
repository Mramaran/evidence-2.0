import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { TriangleAlert } from "lucide-react";
import { api, useLoad, type Block, type EvidenceReport } from "../api";
import { DataTable, ErrorBox, Loading } from "../components";
import { css, TIER_RGB, verdictCss } from "../theme";

function Render({ b }: { b: Block }) {
  switch (b.type) {
    case "flags":
      return (
        <ul className="flaglist">
          {b.items.map((f) => <li key={f}><TriangleAlert size={15} aria-hidden /><span>{f}</span></li>)}
        </ul>
      );
    case "fact":
      return b.value ? (
        <div className="factrow">
          <div className="label">{b.label}</div>
          <div className="value">{b.value}</div>
          <div className="detail">{b.detail}</div>
        </div>
      ) : (
        <div className="factrow nolabel"><div className="label">{b.label}</div><div className="detail">{b.detail}</div></div>
      );
    case "missing":
      return <div className="missingrow"><b>{b.label}:</b> not measured. <span className="muted">Reason: {b.reason}</span></div>;
    case "text":
      return <p className="muted" style={{ margin: "6px 0 0" }}>{b.text}</p>;
    case "table":
      return <DataTable columns={b.columns} rows={b.rows} />;
    case "tiers": {
      const entries = Object.entries(b.shares);
      return (
        <div className="factrow nolabel">
          <div className="label">{b.label}</div>
          <div>
            <div className="stack" role="img" aria-label={entries.map(([k, v]) => `Tier ${k} ${Math.round(v * 100)}%`).join(", ")}>
              {entries.filter(([, v]) => v > 0).map(([k, v]) => (
                <div key={k} style={{ width: `${v * 100}%`, background: css(TIER_RGB[k] ?? [200, 200, 200]), color: k === "A" ? "#fff" : "#15171c" }}>
                  {k} {Math.round(v * 100)}%
                </div>
              ))}
            </div>
            <div className="small muted" style={{ marginTop: 4 }}>
              {entries.map(([k, v]) => `Tier ${k}: ${(v * 100).toFixed(1)}%`).join(" · ")}
            </div>
          </div>
        </div>
      );
    }
    case "counts": {
      const max = Math.max(...b.counts.map((c) => c.n), 1);
      return (
        <div className="factrow nolabel">
          <div className="label">{b.label}</div>
          <div className="hbars">
            {b.counts.map((c) => (
              <div className="hbar" key={c.verdict}>
                <span>{c.label}</span>
                <span className="track"><div style={{ width: `${(100 * c.n) / max}%`, background: verdictCss(c.verdict) }} /></span>
                <span className="n">{c.n.toLocaleString("en-IN")}</span>
              </div>
            ))}
          </div>
        </div>
      );
    }
  }
}

export default function Evidence() {
  const { data, error } = useLoad<EvidenceReport>("evidence", api.evidence);
  const { hash } = useLocation();
  useEffect(() => {
    if (data && hash) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [data, hash]);

  return (
    <div className="page-pad">
      <div className="page-head">
        <h1>Evidence and quality</h1>
        <p>Everything behind the map: what was measured, how well, what is still a placeholder, and every default this build ran with.</p>
      </div>
      {error && <ErrorBox error={error} />}
      {!data && !error && <Loading what="the evidence report" />}
      {data && (
        <div className="evidence">
          <nav className="toc" aria-label="Sections">
            {data.sections.map((s) => <a key={s.id} href={`#${s.id}`}>{s.title}</a>)}
          </nav>
          <div>
            {data.sections.map((s) => (
              <section key={s.id} id={s.id} className="ev-section">
                <h2>{s.title}</h2>
                <div className="blocks">{s.blocks.map((b, i) => <Render key={i} b={b} />)}</div>
              </section>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
