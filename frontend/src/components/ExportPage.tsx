import { useEffect, useState } from "react";
import { api } from "../api";
import { brandLabel, cutoffLabel, fmtTime, nf } from "../lib/lib";
import type { Run, RunListItem, WorkbookTab } from "../types";
import { Alert, Download, FileIcon } from "./Icons";

const NOTES: Record<string, string> = {
  "Summary": "Run settings, headline numbers (including average Abs Position), data freshness, Position and Abs Position breakdowns, and search intent.",
  "Keywords": "Every ranked keyword, the same columns as the Domain Keyword Ranking notebook plus Search Intent.",
  "Split Keywords": "One keyword per row, each word in its own column. Kept separate from the Keywords tab.",
  "Unique Words": "Every single word across the keywords, with how often it appears, most frequent first.",
  "Bigram": "Every two-word phrase across the keywords, with how often it appears.",
  "Trigram": "Every three-word phrase across the keywords, with how often it appears.",
  "FAQ Keywords": "All keywords. Is FAQ is TRUE when the first word is how, what, is, do, where, can, who, when, why, does or are. A repeat of an earlier keyword is marked Duplicate.",
  "Clusters": "Keywords grouped by shared words (no extra API call), with total volume and the best-ranking URL in each group.",
  "Merged Variants": "Near-duplicates removed before the other tabs were built (plurals, word order, filler words, close spellings), each with the keyword it was merged into. Empty when merging was off.",
};
const PREVIEW_ROWS = 300;

function Cell({ v, header }: { v: string | number | boolean | null; header: string }) {
  if (v === null || v === "") return <td />;
  if (typeof v === "boolean") return <td className={v ? "yes" : "no"}>{v ? "TRUE" : "FALSE"}</td>;
  if (header === "Original/Duplicate") return <td><span className={`tag ${v === "Duplicate" ? "dup" : "orig"}`}>{v}</span></td>;
  if (header === "URL" || header === "Best-ranking URL") {
    return <td className="url"><a href={String(v)} target="_blank" rel="noopener noreferrer">{String(v).replace(/^https?:\/\//, "")}</a></td>;
  }
  if (typeof v === "number") return <td className="num">{Number.isInteger(v) ? nf(v) : v}</td>;
  if (header === "Cluster Keywords") return <td className="wrap">{v}</td>;
  return <td>{v}</td>;
}

export default function ExportPage({ run, onPick }: { run: Run | null; onPick: (r: Run) => void }) {
  const [tabs, setTabs] = useState<WorkbookTab[] | null>(null);
  const [filename, setFilename] = useState("");
  const [active, setActive] = useState("Summary");
  const [runs, setRuns] = useState<RunListItem[]>([]);
  const [error, setError] = useState("");

  useEffect(() => { api.runs().then(setRuns).catch(() => setRuns([])); }, [run?.id]);
  useEffect(() => {
    if (!run) return;
    setTabs(null); setError("");
    api.workbook(run.id).then((w) => { setTabs(w.tabs); setFilename(w.filename); }).catch((e: Error) => setError(e.message));
  }, [run?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!run) {
    return (
      <main className="page">
        <section className="card empty-state">
          <div className="ico"><FileIcon /></div>
          <h3>Nothing to export yet</h3>
          <p className="small">Fetch keywords first, then the nine-tab workbook appears here.</p>
          <a className="pill sm" href="#ranking">Go to keyword ranking</a>
        </section>
      </main>
    );
  }

  const tab = tabs?.find((t) => t.name === active) ?? tabs?.[0];
  const p = run.params;

  return (
    <main className="page">
      <section className="card hero">
        <p className="eyebrow">Export</p>
        <h1>Excel workbook</h1>
        <p className="lede">One file with nine tabs. Preview each tab below, then download it.</p>
        <div className="form" style={{ marginTop: 22 }}>
          <div className="f c6"><label htmlFor="runPick">Fetch</label>
            <select className="sel" id="runPick" value={run.id} onChange={(e) => api.run(Number(e.target.value)).then(onPick)}>
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.domain} · {r.location_name} · {cutoffLabel(r.params.max_position)} · {brandLabel(r.params.brand_mode)} · {nf(r.keywords)} keywords · {fmtTime(r.created_at)}
                </option>
              ))}
              {!runs.some((r) => r.id === run.id) && <option value={run.id}>{p.domain} · {p.location_name}</option>}
            </select></div>
        </div>
        <div className="formfoot">
          <div className="file"><div className="xl">XLSX</div>
            <div><div className="nm">{filename || "…"}</div>
              <div className="sz">9 tabs · {nf(run.rows.length)} keywords · {p.domain} · {p.location_name}</div></div></div>
          <a className="pill" href={api.exportUrl(run.id)}><Download />Download Excel</a>
        </div>
      </section>

      {error && <div className="alert err"><Alert /><div>{error}</div></div>}

      <section className="card" style={{ overflow: "hidden" }}>
        <div className="sheets" role="tablist">
          {(tabs ?? []).map((t) => (
            <button key={t.name} role="tab" aria-selected={t.name === tab?.name} className={t.name === tab?.name ? "on" : ""} onClick={() => setActive(t.name)}>
              {t.name}{t.name !== "Summary" && <span className="ct">{nf(t.rows.length)}</span>}
            </button>
          ))}
        </div>
        {!tabs && !error && <div className="empty-state"><span className="spin dark" />Building the workbook preview…</div>}
        {tab && (
          <>
            <div className="sheetnote">{NOTES[tab.name]}</div>
            <div className="tw tall">
              <table className={tab.name === "Summary" ? "summ" : ""}>
                {tab.name !== "Summary" && (
                  <thead><tr>{tab.headers.map((h, i) => <th key={h} className={tab.numeric.includes(i) ? "num" : ""}>{h}</th>)}</tr></thead>
                )}
                <tbody>
                  {tab.rows.slice(0, PREVIEW_ROWS).map((r, i) => (
                    tab.name === "Summary"
                      ? (r[0] ? <tr key={i} className={r[1] === "" ? "sec" : ""}><td>{r[0]}</td><td>{r[1] === "" ? "" : String(r[1])}</td></tr> : null)
                      : <tr key={i}>{r.map((v, j) => <Cell key={j} v={v} header={tab.headers[j]} />)}</tr>
                  ))}
                  {!tab.rows.length && <tr><td className="empty" colSpan={tab.headers.length}>This tab is empty for this fetch.</td></tr>}
                </tbody>
              </table>
            </div>
            <div className="tfoot">
              <span>{tab.rows.length > PREVIEW_ROWS ? `Showing the first ${PREVIEW_ROWS} of ${nf(tab.rows.length)} rows. The Excel file has them all.` : `${nf(tab.rows.length)} rows`}</span>
              <span>Preview of the {tab.name} tab</span>
            </div>
          </>
        )}
      </section>
    </main>
  );
}
