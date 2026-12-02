export interface Market {
  location_code: number;
  location_name: string;
  language_code: string;
  language_name: string;
  country_iso_code: string | null;
}

export type BrandMode = "all" | "nonbranded" | "branded";

export interface RankingInput {
  domain: string;
  location_code: number;
  language_code: string;
  max_position: number | null;
  brand_mode: BrandMode;
  brand_terms: string[];
  refresh?: boolean;
  merge_variants?: boolean;
  fuzzy_cutoff?: number;
}

export interface KeywordRow {
  Domain: string;
  Country: string;
  Keyword: string;
  Position: number | null;
  "Abs Position": number | null;
  Bucket: string;
  "Search Volume": number;
  "CPC (USD)": number;
  URL: string | null;
  "ETV (USD)": number;
  "Rank Checked (UTC)": string | null;
  "Days Old": number | null;
  "Rank Checked Before": string | null;
  "Volume Data Updated": string | null;
  "Search Intent": string | null;
}

export interface Summary {
  total_keywords: number;
  best_position: number | null;
  worst_position: number | null;
  avg_position: number | null;
  avg_abs_position: number | null;
  median_position: number | null;
  avg_search_volume: number;
  total_search_volume: number;
  total_etv: number;
  freshness: {
    newest_days: number | null; oldest_days: number | null; median_days: number | null;
    within_30: number; days_31_90: number; over_90: number;
  };
  buckets: { bucket: string; count: number }[];
  abs_buckets: { bucket: string; count: number }[];
  intents: { intent: string; count: number }[];
  intent_available: boolean;
  merged_variants?: number;
  fetched_rows?: number;
}

export interface RunParams {
  domain: string;
  location_code: number;
  location_name: string;
  language_code: string;
  language_name: string;
  max_position: number | null;
  brand_mode: BrandMode;
  brand_terms: string[];
  merge_variants?: boolean;
  fuzzy_cutoff?: number;
}

export interface MergedRow {
  "Merged Keyword": string;
  "Kept Keyword": string;
  Reason: string;
  Similarity: number;
  "Search Volume": number | null;
  Position: number | null;
  URL: string | null;
  "Kept Search Volume": number | null;
  "Kept Position": number | null;
}

export interface Run {
  id: number;
  params: RunParams;
  rows: KeywordRow[];
  merged?: MergedRow[];
  summary: Summary;
  cost: number;
  cached: boolean;
  fetched_at: string;
  total_count?: number | null;
}

export interface RunListItem {
  id: number;
  created_at: string;
  domain: string;
  location_name: string;
  language_code: string;
  keywords: number;
  cost: number;
  params: RunParams;
}

export interface WorkbookTab {
  name: string;
  headers: string[];
  rows: (string | number | boolean | null)[][];
  numeric: number[];
}

export interface Health {
  ok: boolean;
  mock: boolean;
  credentials_set: boolean;
  estimate_usd: number;
  merge_extra_usd: number;
  merge_fetch_limit: number;
  keywords_limit: number;
  cache_ttl_days: number;
}

export interface CredStatus {
  login: string;
  password_set: boolean;
  source: "app" | "env" | "none";
  mock: boolean;
}

export interface Usage {
  spent_today_usd: number;
  spent_total_usd: number;
  cap_usd: number;
}
