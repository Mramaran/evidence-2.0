import { createContext, useContext } from "react";
import { NavLink, Route, Routes, Link } from "react-router-dom";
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
      <path d="M16 2l12 7v14l-12 7-12-7V9z" fill="#d73027" />
      <path d="M17.5 8l-6 10h4.5l-1.5 6 6-10H16z" fill="#fff" />
    </svg>
  );
}

export default function App() {
  const { data: meta, error } = useLoad("meta", api.meta);
  const nav = [
    { to: "/", label: "India overview", icon: Globe2, end: true },
    { to: "/pune", label: "Pune verdict map", icon: Hexagon },
    { to: "/evidence", label: "Evidence", icon: FileSearch },
    { to: "/screener", label: "Screener", icon: MapPinned },
  ];
  return (
    <div className="shell">
      <header className="topbar">
        <div className="wordmark"><Mark />EVidence <small>2.0</small></div>
        <nav className="nav" aria-label="Pages">
          {nav.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => (isActive ? "active" : undefined)}>
              <Icon size={16} aria-hidden />{label}
            </NavLink>
          ))}
        </nav>
        {meta && <span className="pilot">PILOT · {meta.pilot_name.toUpperCase()}</span>}
      </header>
      <div>
        {meta?.banners.synthetic && (
          <div className="banner" role="note"><TriangleAlert size={16} aria-hidden />{meta.banners.synthetic}</div>
        )}
        {meta?.banners.placeholder && (
          <div className="banner" role="note">
            <TriangleAlert size={16} aria-hidden />
            <span>{meta.banners.placeholder} <Link to="/evidence#flags">See the list</Link></span>
          </div>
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
