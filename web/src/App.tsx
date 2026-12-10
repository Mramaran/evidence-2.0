import { createContext, useContext } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { Globe2, Hexagon, FileSearch, MapPinned, TriangleAlert } from "lucide-react";
import { api, useLoad, type Meta } from "./api";
import { ErrorBox, Loading } from "./components";
import Overview from "./pages/Overview";
import PuneMap from "./pages/PuneMap";
import Evidence from "./pages/Evidence";
import Screener from "./pages/Screener";

const MetaContext = createContext<Meta | null>(null);
export const useMeta = () => useContext(MetaContext)!;

function Mark() {
  return (
    <svg width="22" height="22" viewBox="0 0 32 32" aria-hidden>
      <path d="M16 2l12 7v14l-12 7-12-7V9z" fill="#0A6B47" />
      <path d="M17.5 8l-6 10h4.5l-1.5 6 6-10H16z" fill="#fff" />
    </svg>
  );
}

export default function App() {
  const { data: meta, error } = useLoad("meta", api.meta);
  const nav = [
    { to: "/", label: "The gap", step: 1, icon: Globe2, end: true },
    { to: "/pune", label: "Where to build", step: 2, icon: Hexagon },
    { to: "/screener", label: "Check a site", step: 3, icon: MapPinned },
    { to: "/evidence", label: "Evidence", step: 4, icon: FileSearch },
  ];
  return (
    <div className="shell">
      <header className="topbar">
        <div className="wordmark"><Mark />EVidence <small>2.0</small></div>
        <nav className="nav" aria-label="Pages">
          {nav.map(({ to, label, step, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => (isActive ? "active" : undefined)}
              title={label}>
              <span className="step" aria-hidden>{step}</span><Icon size={16} aria-hidden />{label}
            </NavLink>
          ))}
        </nav>
        {meta && <span className="pilot">PILOT · {meta.pilot_name.toUpperCase()}</span>}
      </header>
      <div>
        {meta?.banners.synthetic && (
          <div className="banner" role="note"><TriangleAlert size={16} aria-hidden />{meta.banners.synthetic}</div>
        )}
      </div>
      <main className="page" id="main">
        {error ? <ErrorBox error={error} /> : !meta ? <Loading what="build metadata" /> : (
          <MetaContext.Provider value={meta}>
            <Routes>
              <Route path="/" element={<Overview />} />
              <Route path="/pune" element={<PuneMap />} />
              <Route path="/evidence" element={<Evidence />} />
              <Route path="/screener" element={<Screener />} />
              <Route path="*" element={<Overview />} />
            </Routes>
          </MetaContext.Provider>
        )}
      </main>
    </div>
  );
}
