import { useMemo } from "react";
import { GeoJsonLayer, ScatterplotLayer } from "@deck.gl/layers";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { api, useLoad, type FC, type Overview as OV } from "../api";
import { useMeta } from "../App";
import { DataTable, ErrorBox, Loading } from "../components";
import { DeckMap, boundsOf, coordsOf } from "../DeckMap";
import { fmtInt, fmtPct, ramp, verdictCss } from "../theme";

const LOW: [number, number, number] = [255, 247, 188];
const HIGH: [number, number, number] = [204, 76, 2];

function missingLabel(name: string, stations: unknown, what: string) {
  return stations == null || Number(stations) === 0 ? `${name}: no listed stations` : `${name}: ${what} not available`;
}

function Choropleth({ fc, nameKey, stationKey, unit, points }: {
  fc: FC; nameKey: string; stationKey: string; unit: string; points?: [number, number, number][];
}) {
  const fills = useMemo(() => ramp(fc.features.map((f) => f.properties.ev_per_station as number | null), LOW, HIGH), [fc]);
  const anyMissing = fc.features.some((f) => f.properties.ev_per_station == null);
  const bounds = useMemo(() => boundsOf((function* () { for (const f of fc.features) yield* coordsOf(f.geometry); })()), [fc]);
  const layers = [
    new GeoJsonLayer({
      id: `areas-${nameKey}`, data: fc as never, filled: true, stroked: true, pickable: true,
      getFillColor: (_: unknown, { index }: { index: number }) => fills[index],
      getLineColor: [90, 90, 90, 200], lineWidthMinPixels: 0.6,
    }),
    ...(points ? [new ScatterplotLayer({
      id: "points", data: points, getPosition: (d: [number, number, number]) => [d[0], d[1]],
      getFillColor: [49, 54, 149, 190], getRadius: 800, radiusMinPixels: 1.6, pickable: false,
    })] : []),
  ];
  return (
    <div className="mapbox" style={{ height: 520 }}>
      <DeckMap layers={layers} bounds={bounds} padding={20} tooltip={(info) => {
        const p = (info.object as { properties?: Record<string, unknown> } | undefined)?.properties;
        if (!p) return null;
        const name = String(p[nameKey]);
        return p.ev_per_station != null
          ? `${name}: ${fmtInt(p.ev_per_station as number)} EVs per ${unit}`
          : missingLabel(name, p[stationKey], "EV registrations");
      }} />
      <div className="overlay" style={{ right: 12, bottom: 12, padding: "8px 10px", width: 200 }}>
        <div className="eyebrow" style={{ marginBottom: 6 }}>EVs per {unit}</div>
        <div style={{ height: 8, borderRadius: 2, background: `linear-gradient(90deg, rgb(${LOW}), rgb(${HIGH}))` }} />
        <div className="small muted" style={{ display: "flex", justifyContent: "space-between", marginTop: 4 }}>
          <span>fewer</span><span>more</span>
        </div>
        {anyMissing && (
          <div className="small muted" style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 6 }}>
            <span className="swatch" style={{ background: "rgb(200 200 200)" }} />not measured
          </div>
        )}
      </div>
    </div>
  );
}

export default function Overview() {
  const meta = useMeta();
  const { data, error } = useLoad<OV>("overview", api.overview);
  const h = meta.headline;
  const counts = h.verdict_counts;
  const total = Object.values(counts).reduce((a, b) => a + b, 0);

  return (
    <div className="page-pad">
      <div className="page-head">
        <h1>Where is a public charger needed, and where would it sit unused?</h1>
        <p>
          EVidence checks the charger register first, then sizes demand, then gives each area of {meta.pilot_name} a
          verdict with its evidence. The national view below shows why the register comes first.
        </p>
      </div>

      <section className="kpis" aria-label="Headline numbers">
        <div className="kpi">
          <div className="eyebrow">Register completeness</div>
          <div className="value">≤ {fmtPct(h.completeness_upper)}</div>
          <p>{h.register_size ?? "—"} located Pune sites listed in open data; the rest are not listed. Upper bound.</p>
        </div>
        <div className="kpi">
          <div className="eyebrow">De-duplication</div>
          <div className="value">{fmtPct(h.matching?.precision)} <small>/ {fmtPct(h.matching?.recall)}</small></div>
          <p>Precision / recall on {h.matching?.n_scored ?? "—"} pairs labelled by two people.</p>
        </div>
        <div className="kpi">
          <div className="eyebrow">Verdict stability</div>
          <div className="value">{fmtPct(h.stability_mean)}</div>
          <p>Average share of demand draws in which a cell keeps its verdict.</p>
        </div>
        <div className="kpi">
          <div className="eyebrow">Verdicts issued</div>
          <div className="value">{fmtInt(total)}</div>
          <div style={{ display: "flex", height: 8, borderRadius: 2, overflow: "hidden", margin: "6px 0" }} aria-hidden>
            {Object.entries(counts).map(([v, n]) => <div key={v} style={{ width: `${(100 * n) / total}%`, background: verdictCss(v) }} />)}
          </div>
          <p>Cell × charger class × year. <Link to="/pune">Open the Pune map <ArrowRight size={12} style={{ verticalAlign: -1 }} /></Link></p>
        </div>
      </section>

      {error && <ErrorBox error={error} />}
      {!data && !error && <Loading what="the national layers" />}
      {data && (
        <>
          <div className="section-title"><h2>States: registered EVs per public charging station</h2></div>
          <div className="grid-2">
            <div>
              <Choropleth fc={data.states} nameKey="state" stationKey="stations" unit="station" points={data.points} />
              <p className="caption">
                Shading: registered EVs per public charging station, from official station counts (as of {data.stations_as_of})
                and registered EVs (as of {data.ev_as_of}). A screening indicator, not used for sizing. Dots: {data.open_data_label};
                coordinate-checked and de-duplicated, not tiered; {fmtInt(data.points.length)} listings.
              </p>
            </div>
            <div>
              <DataTable maxHeight={520}
                columns={["state", "stations", "open_data_stations", "ratio", "ev_registered", "ev_per_station"]}
                rows={data.state_rows} />
              <p className="caption">
                Official station counts against {data.open_data_label}. The gap between the two is the national version of
                the register problem.{data.state_rows.some((r) => Object.values(r).some((v) => v == null))
                  ? " An empty value is not measured, not zero." : ""}
              </p>
            </div>
          </div>

          <div className="section-title"><h2>Maharashtra districts</h2></div>
          <div className="grid-2">
            <div>
              <Choropleth fc={data.districts} nameKey="district" stationKey="stations" unit="public charging station" />
              <p className="caption">
                Registered EVs (VAHAN, all years to 10 Dec 2026) per public charging station by district. Station counts
                are the official BEE list (26 Oct 2025), placed in districts by coordinates; the open-data column is{" "}
                {data.open_data_label}. Their ratio is the district version of the register problem.
              </p>
            </div>
            <DataTable maxHeight={520} columns={["district", "stations", "open_data_stations", "ratio", "ev_registered", "ev_per_station"]}
              rows={data.district_rows} />
          </div>
        </>
      )}
    </div>
  );
}
