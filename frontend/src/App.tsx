import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import ExportPage from "./components/ExportPage";
import { FileIcon, Flask, Gear, Grid, Sun } from "./components/Icons";
import RankingPage from "./components/RankingPage";
import SettingsPage from "./components/SettingsPage";
import { usd } from "./lib/lib";
import type { CredStatus, Health, Run, Usage } from "./types";

type View = "ranking" | "export" | "settings";
const VIEWS: View[] = ["ranking", "export", "settings"];
const viewFromHash = (): View => {
  const h = window.location.hash.slice(1) as View;
  return VIEWS.includes(h) ? h : "ranking";
};

function initialTheme(): "light" | "dark" {
  try {
    const t = localStorage.getItem("sl-theme");
    if (t === "light" || t === "dark") return t;
  } catch { /* storage blocked */ }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export default function App() {
  const [view, setView] = useState<View>(viewFromHash);
  const [theme, setTheme] = useState(initialTheme);
  const [health, setHealth] = useState<Health | null>(null);
  const [creds, setCreds] = useState<CredStatus | null>(null);
  const [usage, setUsage] = useState<Usage | null>(null);
  const [run, setRun] = useState<Run | null>(null);

  useEffect(() => {
    const on = () => { setView(viewFromHash()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("sl-theme", theme); } catch { /* ignore */ }
  }, [theme]);

  const refreshStatus = useCallback(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
    api.settings().then(setCreds).catch(() => setCreds(null));
    api.usage().then(setUsage).catch(() => setUsage(null));
  }, []);

  useEffect(() => {
    refreshStatus();
    // Reopen the last fetch so the results and export survive a page reload.
    api.runs().then((runs) => (runs[0] ? api.run(runs[0].id).then(setRun) : null)).catch(() => undefined);
  }, [refreshStatus]);

  const onRun = (r: Run) => { setRun(r); refreshStatus(); };

  return (
    <div className="app">
      <nav className="rail" aria-label="Main">
        <div className="logo" title="Search Lab"><Flask /></div>
        <a href="#ranking" className={view === "ranking" ? "on" : ""} data-tip="Domain keyword ranking" aria-label="Domain keyword ranking"><Grid /></a>
        <a href="#export" className={view === "export" ? "on" : ""} data-tip="Excel export" aria-label="Excel export"><FileIcon /></a>
        <a href="#settings" className={view === "settings" ? "on" : ""} data-tip="DataForSEO settings" aria-label="DataForSEO settings"><Gear /></a>
        <div className="spacer" />
        <button onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label="Switch light or dark theme" title="Light / dark"><Sun /></button>
        <div className="avatar">D</div>
      </nav>
      <div className="main">
        <header className="top">
          <div className="brand">SEARCH LAB</div>
          <div className="top-r">
            {health?.mock && <span className="chip mock" title="DATAFORSEO_MOCK=true in .env">Sample data mode</span>}
            {usage && (
              <span className="chip hide-sm" title="DataForSEO spend today (UTC) and the daily cap from .env">
                Spent today {usd(usage.spent_today_usd, 3)}{usage.cap_usd > 0 ? ` of $${usage.cap_usd.toFixed(2)}` : ""}
              </span>
            )}
          </div>
        </header>
        {view === "ranking" && <RankingPage health={health} creds={creds} run={run} onRun={onRun} />}
        {view === "export" && <ExportPage run={run} onPick={setRun} />}
        {view === "settings" && <SettingsPage creds={creds} onChange={(c) => { setCreds(c); refreshStatus(); }} />}
      </div>
    </div>
  );
}
