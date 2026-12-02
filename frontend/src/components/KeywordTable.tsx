import { useEffect, useMemo, useState } from "react";
import { ageClass, bucketShort, cap, defaultDir, filterRows, nf, posClass, sortRows, type SortKey } from "../lib/lib";
import type { KeywordRow } from "../types";

const COLS: { k: SortKey; label: string; num?: boolean }[] = [
  { k: "Domain", label: "Domain" }, { k: "Country", label: "Country" }, { k: "Keyword", label: "Keyword" },
  { k: "Position", label: "Position", num: true }, { k: "Abs Position", label: "Abs Position", num: true },
  { k: "Bucket", label: "Bucket" }, { k: "Search Volume", label: "Search Volume", num: true },
  { k: "CPC (USD)", label: "CPC (USD)", num: true }, { k: "URL", label: "URL" }, { k: "ETV (USD)", label: "ETV (USD)", num: true },
  { k: "Rank Checked (UTC)", label: "Rank Checked (UTC)" }, { k: "Days Old", label: "Days Old", num: true },
  { k: "Rank Checked Before", label: "Rank Checked Before" }, { k: "Volume Data Updated", label: "Volume Data Updated" },
  { k: "Search Intent", label: "Search Intent" },
];
const PAGE = 100;

export default function KeywordTable({ rows }: { rows: KeywordRow[] }) {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<SortKey>("Position");
  const [dir, setDir] = useState<1 | -1>(1);
  const [page, setPage] = useState(0);

  const shown = useMemo(() => sortRows(filterRows(rows, q), sort, dir), [rows, q, sort, dir]);
  useEffect(() => setPage(0), [rows, q, sort, dir]);
  const pages = Math.max(1, Math.ceil(shown.length / PAGE));
  const slice = shown.slice(page * PAGE, page * PAGE + PAGE);

  const onSort = (k: SortKey) => {
    if (k === sort) setDir((d) => (d === 1 ? -1 : 1));
    else { setSort(k); setDir(defaultDir(k)); }
  };

  return (
    <section className="card" style={{ overflow: "hidden" }}>
      <div className="tbar">
        <h3>Ranked keywords</h3>
        <input className="in" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter keywords or URLs…" aria-label="Filter keywords" />
      </div>
      <div className="tw tall">
        <table>
          <thead><tr>
            {COLS.map((c) => (
              <th key={c.k} className={`sortable${c.num ? " num" : ""}`} onClick={() => onSort(c.k)}>
                {c.label}{sort === c.k && <span className="arr">{dir === 1 ? "↑" : "↓"}</span>}
              </th>
            ))}
          </tr></thead>
          <tbody>
            {slice.map((r, i) => {
              const [bl, bc] = bucketShort(r.Bucket);
              return (
                <tr key={`${r.Keyword}-${i}`}>
                  <td>{r.Domain}</td><td>{r.Country}</td><td className="kw">{r.Keyword}</td>
                  <td className={`num ${posClass(r.Position)}`}>{r.Position ?? ""}</td>
                  <td className="num">{r["Abs Position"] ?? ""}</td>
                  <td><span className={`tag ${bc}`} title={r.Bucket}>{bl}</span></td>
                  <td className="num">{nf(r["Search Volume"])}</td>
                  <td className="num">{r["CPC (USD)"].toFixed(2)}</td>
                  <td className="url">{r.URL ? <a href={r.URL} target="_blank" rel="noopener noreferrer">{r.URL.replace(/^https?:\/\//, "")}</a> : ""}</td>
                  <td className="num">{r["ETV (USD)"].toFixed(2)}</td>
                  <td className="mono">{r["Rank Checked (UTC)"] ?? ""}</td>
                  <td className={`num ${ageClass(r["Days Old"])}`}>{r["Days Old"] ?? ""}</td>
                  <td className="mono">{r["Rank Checked Before"] ?? ""}</td>
                  <td className="mono">{r["Volume Data Updated"] ?? ""}</td>
                  <td>{r["Search Intent"] ? <span className={`tag it-${r["Search Intent"]}`}>{cap(r["Search Intent"])}</span> : ""}</td>
                </tr>
              );
            })}
            {!slice.length && <tr><td className="empty" colSpan={COLS.length}>No keywords match this filter.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="tfoot">
        <span>Showing {shown.length ? page * PAGE + 1 : 0}–{Math.min(shown.length, (page + 1) * PAGE)} of {nf(shown.length)}{shown.length !== rows.length ? ` (filtered from ${nf(rows.length)})` : ""}. Click a column header to sort.</span>
        {pages > 1 && (
          <span className="pager">
            <button onClick={() => setPage((p) => p - 1)} disabled={page === 0}>Previous</button>
            <span>Page {page + 1} of {pages}</span>
            <button onClick={() => setPage((p) => p + 1)} disabled={page >= pages - 1}>Next</button>
          </span>
        )}
      </div>
    </section>
  );
}
