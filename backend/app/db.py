"""SQLite storage: API response cache, spend log, markets, saved credentials and fetch runs."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS api_cache (
    key TEXT PRIMARY KEY,
    endpoint TEXT NOT NULL,
    request_json TEXT NOT NULL,
    response_json TEXT NOT NULL,
    cost REAL NOT NULL DEFAULT 0,
    fetched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS api_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    day TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    cost REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_api_calls_day ON api_calls(day);
CREATE TABLE IF NOT EXISTS markets (
    location_code INTEGER NOT NULL,
    language_code TEXT NOT NULL,
    location_name TEXT NOT NULL,
    language_name TEXT NOT NULL,
    country_iso_code TEXT,
    PRIMARY KEY (location_code, language_code)
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    domain TEXT NOT NULL,
    location_name TEXT NOT NULL,
    language_code TEXT NOT NULL,
    keywords INTEGER NOT NULL DEFAULT 0,
    cost REAL NOT NULL DEFAULT 0,
    params_json TEXT NOT NULL,
    result_json TEXT NOT NULL
);
"""


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def cache_key(endpoint: str, body: Any) -> str:
    raw = endpoint + "|" + json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


class Database:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        if path != ":memory:":
            self._conn.execute("PRAGMA journal_mode = WAL")
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def _exec(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def _all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    # ---- cache -------------------------------------------------------------
    def cache_get(self, key: str, ttl_days: int) -> dict | None:
        rows = self._all("SELECT response_json, fetched_at FROM api_cache WHERE key = ?", (key,))
        if not rows:
            return None
        fetched_at = datetime.fromisoformat(rows[0]["fetched_at"])
        if utcnow() - fetched_at > timedelta(days=ttl_days):
            return None
        return {"response": json.loads(rows[0]["response_json"]), "fetched_at": rows[0]["fetched_at"]}

    def cache_put(self, key: str, endpoint: str, body: Any, response: dict, cost: float) -> str:
        fetched_at = utcnow().isoformat()
        self._exec(
            "INSERT OR REPLACE INTO api_cache(key, endpoint, request_json, response_json, cost, fetched_at)"
            " VALUES (?,?,?,?,?,?)",
            (key, endpoint, json.dumps(body), json.dumps(response), cost, fetched_at),
        )
        return fetched_at

    # ---- spend -------------------------------------------------------------
    def log_call(self, endpoint: str, cost: float) -> None:
        now = utcnow()
        self._exec(
            "INSERT INTO api_calls(ts, day, endpoint, cost) VALUES (?,?,?,?)",
            (now.isoformat(), now.date().isoformat(), endpoint, cost),
        )

    def spend_today(self) -> float:
        rows = self._all(
            "SELECT COALESCE(SUM(cost), 0) AS s FROM api_calls WHERE day = ?", (utcnow().date().isoformat(),)
        )
        return float(rows[0]["s"])

    def spend_total(self) -> float:
        return float(self._all("SELECT COALESCE(SUM(cost), 0) AS s FROM api_calls")[0]["s"])

    # ---- meta (also holds the saved credentials) ----------------------------
    def meta_get(self, key: str) -> str | None:
        rows = self._all("SELECT value FROM meta WHERE key = ?", (key,))
        return rows[0]["value"] if rows else None

    def meta_set(self, key: str, value: str) -> None:
        self._exec("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (key, value))

    def meta_delete(self, key: str) -> None:
        self._exec("DELETE FROM meta WHERE key = ?", (key,))

    # ---- markets -----------------------------------------------------------
    def replace_markets(self, rows: list[dict]) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM markets")
            self._conn.executemany(
                "INSERT OR REPLACE INTO markets VALUES (?,?,?,?,?)",
                [(r["location_code"], r["language_code"], r["location_name"], r["language_name"],
                  r.get("country_iso_code")) for r in rows],
            )
            self._conn.commit()

    def markets(self) -> list[dict]:
        rows = self._all("SELECT * FROM markets ORDER BY location_name, language_name")
        return [dict(r) for r in rows]

    def market(self, location_code: int, language_code: str) -> dict | None:
        rows = self._all("SELECT * FROM markets WHERE location_code = ? AND language_code = ?",
                         (location_code, language_code))
        return dict(rows[0]) if rows else None

    # ---- runs --------------------------------------------------------------
    def save_run(self, params: dict, result: dict) -> int:
        cur = self._exec(
            "INSERT INTO runs(created_at, domain, location_name, language_code, keywords, cost, params_json, result_json)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (utcnow().isoformat(), params["domain"], params["location_name"], params["language_code"],
             len(result.get("rows") or []), float(result.get("cost") or 0), json.dumps(params), json.dumps(result)),
        )
        return int(cur.lastrowid)

    def list_runs(self, limit: int = 50) -> list[dict]:
        rows = self._all("SELECT id, created_at, domain, location_name, language_code, keywords, cost, params_json"
                         " FROM runs ORDER BY id DESC LIMIT ?", (limit,))
        out = []
        for r in rows:
            d = dict(r)
            d["params"] = json.loads(d.pop("params_json"))
            out.append(d)
        return out

    def get_run(self, run_id: int) -> dict | None:
        rows = self._all("SELECT * FROM runs WHERE id = ?", (run_id,))
        if not rows:
            return None
        r = rows[0]
        return {"id": r["id"], "created_at": r["created_at"], "params": json.loads(r["params_json"]),
                **json.loads(r["result_json"])}
