import type { CredStatus, Health, Market, RankingInput, Run, RunListItem, Usage, WorkbookTab } from "./types";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try {
      const body = await r.json();
      if (body?.detail) {
        msg = typeof body.detail === "string"
          ? body.detail
          : (body.detail as { msg?: string }[]).map((d) => d.msg ?? JSON.stringify(d)).join("; ");
      }
    } catch { /* not json */ }
    throw new Error(msg);
  }
  return r.json() as Promise<T>;
}

const send = (method: string, body: unknown) => ({ method, body: JSON.stringify(body) });

export const api = {
  health: () => req<Health>("/api/health"),
  usage: () => req<Usage>("/api/usage"),
  markets: () => req<{ markets: Market[]; default: Market | null }>("/api/markets"),
  settings: () => req<CredStatus>("/api/settings"),
  saveSettings: (login: string, password: string) => req<CredStatus>("/api/settings", send("PUT", { login, password })),
  clearSettings: () => req<CredStatus>("/api/settings", { method: "DELETE" }),
  testSettings: (login: string, password: string) =>
    req<{ ok: boolean; login: string; balance_usd: number | null; mock: boolean }>("/api/settings/test", send("POST", { login, password })),
  rankings: (p: RankingInput) => req<Run>("/api/rankings", send("POST", p)),
  runs: () => req<RunListItem[]>("/api/runs"),
  run: (id: number) => req<Run>(`/api/runs/${id}`),
  workbook: (id: number) => req<{ filename: string; tabs: WorkbookTab[] }>(`/api/runs/${id}/workbook`),
  exportUrl: (id: number) => `/api/runs/${id}/export.xlsx`,
};
