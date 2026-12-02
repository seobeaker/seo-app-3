import type { KeywordRow } from "../types";

export const nf = (n: number | null | undefined) => (n == null ? "–" : n.toLocaleString("en-AU"));
export const usd = (n: number | null | undefined, digits = 4) => (n == null ? "–" : `$${n.toFixed(digits)}`);

export const BUCKET_SHORT: Record<string, [string, string]> = {
  "Top 3 (Position 1-3)": ["Top 3", "b1"],
  "Page 1 (Position 4-10)": ["4–10", "b2"],
  "Page 2 (Position 11-20)": ["11–20", "b3"],
  "Position 21-50": ["21–50", "b4"],
  "Position 51-100": ["51–100", "b5"],
  "Position 100+": ["100+", "b6"],
};
export const bucketShort = (b: string): [string, string] => BUCKET_SHORT[b] ?? [b, "b6"];

export const BUCKET_COLORS = ["var(--good)", "var(--blue)", "var(--violet)", "var(--warn)", "var(--fg-3)", "var(--line-2)"];
export const INTENT_COLORS: Record<string, string> = {
  informational: "var(--blue)", navigational: "var(--violet)", commercial: "var(--warn)", transactional: "var(--good)",
};

export const cap = (s: string | null | undefined) => (s ? s[0].toUpperCase() + s.slice(1) : "");

export function ageClass(days: number | null): string {
  if (days == null) return "";
  return days <= 30 ? "age-ok" : days <= 90 ? "age-mid" : "age-old";
}

export function posClass(pos: number | null): string {
  if (pos == null) return "";
  return pos <= 10 ? "pos-top" : pos <= 20 ? "pos-p2" : "";
}

/** "ahm, ahm.com.au ,, ahm" -> ["ahm", "ahm.com.au"] */
export function parseTerms(raw: string): string[] {
  const out: string[] = [];
  for (const t of raw.split(",")) {
    const v = t.trim();
    if (v && !out.includes(v)) out.push(v);
  }
  return out;
}

export function cleanDomain(raw: string): string {
  let d = raw.trim().toLowerCase().replace(/^[a-z]+:\/\//, "");
  d = d.split(/[/?#]/)[0];
  return d.startsWith("www.") ? d.slice(4) : d;
}

export type SortKey = keyof KeywordRow;
const ASC_KEYS: SortKey[] = ["Domain", "Country", "Keyword", "URL", "Search Intent", "Position", "Abs Position", "Bucket"];
export const defaultDir = (k: SortKey): 1 | -1 => (ASC_KEYS.includes(k) ? 1 : -1);

export function sortRows(rows: KeywordRow[], key: SortKey, dir: 1 | -1): KeywordRow[] {
  const k = key === "Bucket" ? "Position" : key;
  return [...rows].sort((a, b) => {
    const x = a[k], y = b[k];
    if (x == null && y == null) return 0;
    if (x == null) return 1; // blanks last either way
    if (y == null) return -1;
    if (typeof x === "number" && typeof y === "number") return (x - y) * dir;
    return String(x).localeCompare(String(y)) * dir;
  });
}

export function filterRows(rows: KeywordRow[], q: string): KeywordRow[] {
  const s = q.trim().toLowerCase();
  if (!s) return rows;
  return rows.filter((r) => r.Keyword.toLowerCase().includes(s) || (r.URL ?? "").toLowerCase().includes(s));
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-AU", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
}

export const cutoffLabel = (n: number | null) => (n == null ? "All positions" : `Top ${n}`);
export const brandLabel = (m: string) =>
  ({ all: "All keywords", nonbranded: "Non-branded only", branded: "Branded only" } as Record<string, string>)[m] ?? m;

/** Keep the near-duplicate similarity cutoff a whole number from 80 to 100 (default 90). */
export function clampCutoff(v: number | string): number {
  const n = Math.round(Number(v));
  return Number.isFinite(n) && String(v).trim() !== "" ? Math.min(100, Math.max(80, n)) : 90;
}

export const mergeLabel = (p: { merge_variants?: boolean; fuzzy_cutoff?: number }, merged = 0) =>
  p.merge_variants ? `${merged.toLocaleString("en-AU")} variant${merged === 1 ? "" : "s"} merged` : "Near-duplicates kept";
