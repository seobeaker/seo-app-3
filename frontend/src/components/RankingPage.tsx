import { useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "../api";
import {
  BUCKET_COLORS, INTENT_COLORS, brandLabel, cap, clampCutoff, cleanDomain, cutoffLabel, fmtTime, mergeLabel, nf, parseTerms, usd,
} from "../lib/lib";
import type { BrandMode, CredStatus, Health, Market, Run } from "../types";
import { Alert, Arrow, Clock, Dollar, Download, Info, List, Search, Trend } from "./Icons";
import KeywordTable from "./KeywordTable";

const CUTOFFS: { v: string; label: string }[] = [
  { v: "3", label: "Top 3" }, { v: "10", label: "Top 10" }, { v: "20", label: "Top 20" },
  { v: "50", label: "Top 50" }, { v: "100", label: "Top 100" }, { v: "all", label: "All positions" },
];

interface FormState {
  location: number; language: string; domain: string; cutoff: string; brand: BrandMode; terms: string;
  merge: boolean; fuzzy: number;
}
const FORM_KEY = "sl-ranking-form";

function loadForm(): Partial<FormState> {
  try { return JSON.parse(localStorage.getItem(FORM_KEY) || "{}"); } catch { return {}; }
}

export default function RankingPage({ health, creds, run, onRun }: {
  health: Health | null; creds: CredStatus | null; run: Run | null; onRun: (r: Run) => void;
}) {
  const saved = useMemo(loadForm, []);
  const [markets, setMarkets] = useState<Market[]>([]);
  const [marketsError, setMarketsError] = useState("");
  const [location, setLocation] = useState<number>(saved.location ?? 0);
  const [language, setLanguage] = useState(saved.language ?? "en");
  const [domain, setDomain] = useState(saved.domain ?? "");
  const [cutoff, setCutoff] = useState(saved.cutoff ?? "100");
  const [brand, setBrand] = useState<BrandMode>(saved.brand ?? "all");
  const [terms, setTerms] = useState(saved.terms ?? "");
  const [merge, setMerge] = useState(saved.merge ?? true);
  const [fuzzy, setFuzzy] = useState<string>(String(saved.fuzzy ?? 90));
  const [fresh, setFresh] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadMarkets = () => {
    setMarketsError("");
    api.markets().then(({ markets, default: def }) => {
      setMarkets(markets);
      if (!saved.location && def) { setLocation(def.location_code); setLanguage(def.language_code); }
    }).catch((e: Error) => setMarketsError(e.message));
  };
  useEffect(loadMarkets, [creds?.password_set]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    try { localStorage.setItem(FORM_KEY, JSON.stringify({ location, language, domain, cutoff, brand, terms, merge, fuzzy: clampCutoff(fuzzy) })); } catch { /* ignore */ }
  }, [location, language, domain, cutoff, brand, terms, merge, fuzzy]);

  const countries = useMemo(() => {
    const seen = new Map<number, string>();
    markets.forEach((m) => seen.set(m.location_code, m.location_name));
    return [...seen].sort((a, b) => a[1].localeCompare(b[1]));
  }, [markets]);
  const languages = markets.filter((m) => m.location_code === location);
  useEffect(() => {
    if (languages.length && !languages.some((l) => l.language_code === language)) {
      setLanguage(languages.find((l) => l.language_code === "en")?.language_code ?? languages[0].language_code);
    }
  }, [location, markets]); // eslint-disable-line react-hooks/exhaustive-deps

  const ready = !!health?.mock || !!creds?.password_set;

  const fetchKeywords = async () => {
    setError("");
    const d = cleanDomain(domain);
    if (!d.includes(".")) { setError("Enter a domain like example.com.au"); return; }
    if (brand !== "all" && parseTerms(terms).length === 0) {
      setError(`The brand filter is set to ${brandLabel(brand).toLowerCase()}, but no brand terms are entered. Add at least one term, or choose All.`);
      return;
    }
    setBusy(true);
    try {
      const r = await api.rankings({
        domain: d, location_code: location, language_code: language,
        max_position: cutoff === "all" ? null : Number(cutoff), brand_mode: brand, brand_terms: parseTerms(terms), refresh: fresh,
        merge_variants: merge, fuzzy_cutoff: clampCutoff(fuzzy),
      });
      setFuzzy(String(clampCutoff(fuzzy)));
      setDomain(d);
      onRun(r);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="page">
      <section className="card hero">
        <p className="eyebrow">Domain keyword ranking</p>
        <h1>See every keyword a domain ranks for</h1>
        <p className="lede">Pull up to {nf(health?.keywords_limit ?? 1000)} ranked keywords from DataForSEO for one domain and market, filter out brand terms, then export the full workbook.</p>

        <form className="form" onSubmit={(e) => { e.preventDefault(); void fetchKeywords(); }}>
          <div className="f c3"><label htmlFor="country">Country</label>
            <select className="sel" id="country" value={location} onChange={(e) => setLocation(Number(e.target.value))}>
              {!countries.length && <option value={0}>{marketsError ? "Couldn't load countries" : "Loading…"}</option>}
              {countries.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
            </select></div>
          <div className="f c3"><label htmlFor="lang">Language</label>
            <select className="sel" id="lang" value={language} onChange={(e) => setLanguage(e.target.value)}>
              {languages.map((l) => <option key={l.language_code} value={l.language_code}>{l.language_name}</option>)}
            </select></div>
          <div className="f c6"><label htmlFor="domain">Domain</label>
            <input className="in" id="domain" value={domain} onChange={(e) => setDomain(e.target.value)}
              placeholder="yourbusiness.com.au" autoComplete="off" spellCheck={false} /></div>

          <div className="f c3"><label htmlFor="cutoff">Rank cutoff</label>
            <select className="sel" id="cutoff" value={cutoff} onChange={(e) => setCutoff(e.target.value)}>
              {CUTOFFS.map((c) => <option key={c.v} value={c.v}>{c.label}</option>)}
            </select></div>
          <div className="f c4"><span className="lbl">Brand filter</span>
            <div className="seg" role="group" aria-label="Brand filter">
              {(["all", "nonbranded", "branded"] as BrandMode[]).map((m) => (
                <button type="button" key={m} className={brand === m ? "on" : ""} onClick={() => setBrand(m)}>
                  {{ all: "All", nonbranded: "Non-branded", branded: "Branded" }[m]}
                </button>
              ))}
            </div></div>
          <div className="f c5"><label htmlFor="brandTerms">Brand terms <span className="hint">· comma separated, matches anywhere in the keyword</span></label>
            <input className="in" id="brandTerms" value={terms} onChange={(e) => setTerms(e.target.value)}
              placeholder="ahm, ahm.com.au" autoComplete="off" disabled={brand === "all"} /></div>

          <div className="f c3"><span className="lbl">Merge near-duplicates</span>
            <div className="seg" role="group" aria-label="Merge near-duplicates">
              <button type="button" className={merge ? "on" : ""} onClick={() => setMerge(true)}>On</button>
              <button type="button" className={!merge ? "on" : ""} onClick={() => setMerge(false)}>Off</button>
            </div></div>
          <div className="f c3"><label htmlFor="fuzzy">Match cutoff <span className="hint">· 80 to 100</span></label>
            <input className="in" id="fuzzy" type="number" min={80} max={100} step={1} value={fuzzy} disabled={!merge}
              onChange={(e) => setFuzzy(e.target.value)} onBlur={() => setFuzzy(String(clampCutoff(fuzzy)))} /></div>
          <p className="f c6 small merge-note">
            {merge
              ? <>Plurals, word order, filler words (for, the, a, of, to) and close spellings count as one keyword. The one with the highest search volume is kept, and the rest go on the Merged Variants tab. A higher cutoff merges fewer spelling variants.</>
              : <>Every keyword DataForSEO returns is kept, including plural and singular versions of the same search.</>}
          </p>
        </form>

        {marketsError && (
          <div className="alert err" style={{ marginTop: 18 }}><Alert />
            <div>Couldn't load the country list: {marketsError} {!ready && <>Add your login on <a href="#settings">Settings</a>.</>}
              {" "}<button className="link" onClick={loadMarkets}>Try again</button></div></div>
        )}
        {error && <div className="alert err" style={{ marginTop: 18 }}><Alert /><div>{error}</div></div>}

        <div className="formfoot">
          <div className="left">
            <span className="status">
              {health?.mock ? <><span className="dot mock" />Sample data mode, nothing is charged</>
                : creds?.password_set ? <><span className="dot" />DataForSEO login saved</>
                : <><span className="dot off" />No DataForSEO login yet</>}
              {" · "}<a className="link" href="#settings">Settings</a>
            </span>
            <span className="status">
              Costs up to {usd(health?.estimate_usd ?? null, 3)} per fetch
              {merge && health?.merge_extra_usd ? <>, plus up to {usd(health.merge_extra_usd, 3)} for the extra {nf(health.merge_fetch_limit - health.keywords_limit)} rows that merging needs (only when the domain has more than {nf(health.keywords_limit)} keywords)</> : null}.
              {" "}The same fetch within {health?.cache_ttl_days ?? 7} days is free from the cache.
            </span>
            <label className="check"><input type="checkbox" checked={fresh} onChange={(e) => setFresh(e.target.checked)} /> Ignore the cache and fetch fresh data</label>
          </div>
          <button className={`pill${busy ? " busy" : ""}`} onClick={() => void fetchKeywords()} disabled={busy || !ready || !location}>
            {busy ? <><span className="spin" />Fetching…</> : <>Fetch keywords <Arrow /></>}
          </button>
        </div>
      </section>

      {run ? <Results run={run} /> : (
        <section className="card empty-state">
          <div className="ico"><Search /></div>
          <h3>No results yet</h3>
          <p className="small">Choose a country, enter a domain and press Fetch keywords. The results, charts and Excel export appear here.</p>
        </section>
      )}
    </main>
  );
}

function Results({ run }: { run: Run }) {
  const s = run.summary, p = run.params, n = s.total_keywords;
  const ic = (el: ReactNode) => <div className="ico">{el}</div>;
  const f = s.freshness;
  return (
    <>
      <div className="sh">
        <div><p className="eyebrow blue">Results</p><h2>{p.domain} in {p.location_name}</h2></div>
        <div className="row">
          <span className="meta">
            {cutoffLabel(p.max_position)} · {brandLabel(p.brand_mode)} · {mergeLabel(p, s.merged_variants ?? 0)} · fetched {fmtTime(run.fetched_at)} ·{" "}
            {run.cached ? "from cache, $0" : `cost ${usd(run.cost)}`}
          </span>
          <a className="pill sm" href={`/api/runs/${run.id}/export.xlsx`}><Download />Download Excel</a>
        </div>
      </div>

      {!s.intent_available && n > 0 && (
        <div className="alert info"><Info />
          <div><b>Search intent wasn't returned</b> by DataForSEO for this fetch, so that column is blank. No extra paid call was made to fill it.</div></div>
      )}
      {p.merge_variants && !!s.merged_variants && (
        <div className="alert info"><Info />
          <div><b>{nf(s.merged_variants)} near-duplicate{s.merged_variants === 1 ? "" : "s"} merged</b> (plurals, word order, filler words or close spellings, cutoff {p.fuzzy_cutoff ?? 90}).
            {" "}Each group keeps the keyword with the highest search volume. The removed ones are listed on the Merged Variants tab of the <a href="#export">Excel export</a>.</div></div>
      )}
      {n === 0 && (
        <div className="alert info"><Info /><div>No keywords matched. Try a wider rank cutoff, a different brand filter, or check the domain ranks in this country.</div></div>
      )}

      <section className="stats">
        <div className="card stat">{ic(<List />)}<span className="k">Total keywords</span><span className="v">{nf(n)}</span>
          <span className="s">{run.total_count != null && run.total_count > n ? `${nf(run.total_count)} match in DataForSEO` : `Best position ${s.best_position ?? "–"}`}</span></div>
        <div className="card stat">{ic(<Trend />)}<span className="k">Avg position</span><span className="v">{s.avg_position ?? "–"}</span>
          <span className="s">Median {s.median_position ?? "–"} · avg Abs Position {s.avg_abs_position ?? "–"}</span></div>
        <div className="card stat">{ic(<Search />)}<span className="k">Avg search volume</span><span className="v">{nf(s.avg_search_volume)}</span>
          <span className="s">Total {nf(s.total_search_volume)} / month</span></div>
        <div className="card stat">{ic(<Dollar />)}<span className="k">Total ETV (USD)</span><span className="v">{nf(Math.round(s.total_etv))}</span>
          <span className="s">Estimated traffic value</span></div>
        <div className="card stat">{ic(<Clock />)}<span className="k">Data freshness</span>
          <span className="v">{f.median_days != null ? `${f.median_days} days` : "–"}</span>
          <span className="s">{f.median_days != null ? `Median age · oldest ${f.oldest_days} days · ${f.over_90} over 90` : "No timestamps returned"}</span></div>
      </section>

      <section className="grid2">
        <div className="card pad">
          <h3>Position buckets</h3>
          <div className="buckets">
            {s.buckets.map((b, i) => {
              const pct = n ? (b.count / n) * 100 : 0;
              return (
                <div className="brow" key={b.bucket}>
                  <span className="lbl">{b.bucket}</span>
                  <div className="bar"><i style={{ width: `${pct}%`, background: BUCKET_COLORS[i] }} /></div>
                  <span className="n"><b>{b.count}</b> · {Math.round(pct)}%</span>
                </div>
              );
            })}
          </div>
        </div>
        <div className="card pad">
          <h3>Search intent</h3>
          <div className="intents">
            <div className="stack">
              {s.intents.filter((x) => x.count).map((x) => (
                <i key={x.intent} style={{ flex: x.count, background: INTENT_COLORS[x.intent] }} title={cap(x.intent)} />
              ))}
            </div>
            <div className="legend">
              {s.intents.map((x) => (
                <span key={x.intent}><i style={{ background: INTENT_COLORS[x.intent] }} />{cap(x.intent)}<b>{x.count}</b></span>
              ))}
            </div>
            <p className="small">{s.intent_available ? "Main intent DataForSEO gives each keyword." : "Not returned for this fetch."}</p>
          </div>
        </div>
      </section>

      <KeywordTable rows={run.rows} />
    </>
  );
}
