"""Business logic: saved credentials, the markets list and the ranked keywords fetch."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from . import analysis, variants
from .config import Settings
from .dataforseo import DataForSEOClient, DataForSEOError
from .db import Database, utcnow

log = logging.getLogger(__name__)

EP_LOCATIONS = "dataforseo_labs/locations_and_languages"
EP_RANKED = "dataforseo_labs/google/ranked_keywords/live"
EP_USER = "appendix/user_data"

CUTOFFS = (3, 10, 20, 50, 100)


# ---------------------------------------------------------------------------
# Credentials (Settings page). Stored only in the local SQLite file under ./data, which git ignores.
# ---------------------------------------------------------------------------
class CredentialStore:
    LOGIN, PASSWORD = "dfs_login", "dfs_password"

    def __init__(self, settings: Settings, db: Database):
        self.s, self.db = settings, db

    def auth(self) -> tuple[str, str]:
        login, pw = self.db.meta_get(self.LOGIN), self.db.meta_get(self.PASSWORD)
        if login and pw:
            return login, pw
        return self.s.dataforseo_login, self.s.dataforseo_password

    def status(self) -> dict:
        saved = bool(self.db.meta_get(self.LOGIN) and self.db.meta_get(self.PASSWORD))
        env = bool(self.s.dataforseo_login and self.s.dataforseo_password)
        login = self.auth()[0]
        return {
            "login": login or "",
            "password_set": saved or env,
            "source": "app" if saved else "env" if env else "none",
            "mock": self.s.dataforseo_mock,
        }

    def save(self, login: str, password: str | None) -> None:
        self.db.meta_set(self.LOGIN, login.strip())
        if password:
            self.db.meta_set(self.PASSWORD, password)

    def clear(self) -> None:
        self.db.meta_delete(self.LOGIN)
        self.db.meta_delete(self.PASSWORD)


class CredentialsIn(BaseModel):
    login: str = Field(min_length=3, max_length=200)
    # Empty = keep the saved password (the page never receives it back).
    password: str = Field(default="", max_length=200)


class TestIn(BaseModel):
    login: str = Field(default="", max_length=200)
    password: str = Field(default="", max_length=200)


async def test_connection(client: DataForSEOClient, creds: CredentialStore, body: TestIn) -> dict:
    saved_login, saved_pw = creds.auth()
    login = body.login.strip() or saved_login
    password = body.password or (saved_pw if login == saved_login else "")
    if not client.mock and not (login and password):
        raise DataForSEOError("Enter your API login and API password first.", 400)
    res = await client.call(EP_USER, None, method="GET", use_cache=False, auth=(login, password))
    info = (res["result"] or [{}])[0] or {}
    money = info.get("money") or {}
    return {"ok": True, "login": info.get("login") or login, "balance_usd": money.get("balance"),
            "mock": client.mock}


# ---------------------------------------------------------------------------
# Markets
# ---------------------------------------------------------------------------
class MarketService:
    def __init__(self, settings: Settings, db: Database, client: DataForSEOClient):
        self.s, self.db, self.client = settings, db, client

    async def ensure(self, force: bool = False) -> None:
        stamp = self.db.meta_get("markets_fetched_at")
        fresh = stamp and utcnow() - datetime.fromisoformat(stamp) < timedelta(days=self.s.locations_ttl_days)
        if fresh and not force and self.db.markets():
            return
        res = await self.client.call(EP_LOCATIONS, None, method="GET", ttl_days=self.s.locations_ttl_days,
                                     refresh=force)
        rows = []
        for loc in res["result"] or []:
            if not loc or not loc.get("location_code"):
                continue
            for lang in loc.get("available_languages") or []:
                code = (lang or {}).get("language_code")
                if not code:
                    continue
                rows.append({
                    "location_code": int(loc["location_code"]), "location_name": loc.get("location_name") or "",
                    "country_iso_code": loc.get("country_iso_code"), "language_code": code,
                    "language_name": lang.get("language_name") or code,
                })
        if rows:
            self.db.replace_markets(rows)
            self.db.meta_set("markets_fetched_at", utcnow().isoformat())

    async def list(self) -> dict:
        await self.ensure()
        markets = self.db.markets()
        default = next((m for m in markets if m["country_iso_code"] == self.s.default_country_iso
                        and m["language_code"] == self.s.default_language_code), None)
        return {"markets": markets, "default": default or (markets[0] if markets else None)}


# ---------------------------------------------------------------------------
# Ranked keywords
# ---------------------------------------------------------------------------
class RankingRequest(BaseModel):
    domain: str = Field(min_length=3, max_length=253)
    location_code: int
    language_code: str = "en"
    max_position: int | None = 100  # None = all positions
    brand_mode: Literal["all", "nonbranded", "branded"] = "all"
    brand_terms: list[str] = Field(default_factory=list, max_length=50)
    refresh: bool = False
    merge_variants: bool = True
    fuzzy_cutoff: int = Field(default=variants.DEFAULT_CUTOFF, ge=80, le=100)

    @field_validator("max_position")
    @classmethod
    def _cutoff(cls, v: int | None) -> int | None:
        if v is not None and v not in CUTOFFS:
            raise ValueError(f"Rank cutoff must be one of {CUTOFFS} or empty for all positions")
        return v

    @field_validator("brand_terms")
    @classmethod
    def _terms(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for t in v:
            for part in (t or "").split(","):
                if part.strip() and part.strip() not in out:
                    out.append(part.strip()[:100])
        return out


class RankingService:
    def __init__(self, settings: Settings, db: Database, client: DataForSEOClient, markets: MarketService):
        self.s, self.db, self.client, self.markets = settings, db, client, markets

    def estimate_usd(self) -> float:
        return round(self.s.price_per_task + self.s.price_per_row * self.s.keywords_limit, 4)

    def extra_rows(self) -> int:
        return max(0, self.s.merge_fetch_limit - self.s.keywords_limit)

    def merge_extra_usd(self) -> float:
        """Most the second request (rows past the first 1000) can cost. Only sent when more rows exist."""
        n = self.extra_rows()
        return round(self.s.price_per_task + self.s.price_per_row * n, 4) if n else 0.0

    async def _market(self, req: RankingRequest) -> dict:
        await self.markets.ensure()
        m = self.db.market(req.location_code, req.language_code)
        if not m:
            raise DataForSEOError("That country and language pair isn't available in DataForSEO Labs.", 400)
        return m

    def task(self, req: RankingRequest, domain: str) -> dict:
        pattern, _, warning = analysis.build_brand_pattern(req.brand_terms)
        if req.brand_mode != "all" and not pattern:
            raise DataForSEOError(
                "The brand filter is on but no brand terms are entered. Add at least one term, or choose All.", 400)
        if req.brand_mode != "all" and warning:
            raise DataForSEOError(warning, 400)
        task: dict = {
            "target": domain,
            "location_code": req.location_code,
            "language_code": req.language_code,
            "limit": self.s.keywords_limit,
            # Without order_by the API returns an arbitrary slice; this keeps the best-ranking keywords.
            "order_by": ["ranked_serp_element.serp_item.rank_group,asc",
                         "keyword_data.keyword_info.search_volume,desc"],
            "item_types": ["organic"],
        }
        clauses: list = []
        if req.max_position:
            clauses.append(["ranked_serp_element.serp_item.rank_group", "<=", req.max_position])
        if req.brand_mode != "all":
            clauses.append(["keyword_data.keyword", "regex" if req.brand_mode == "branded" else "not_regex", pattern])
        if len(clauses) == 1:
            task["filters"] = clauses[0]
        elif clauses:
            task["filters"] = [clauses[0], "and", clauses[1]]
        return task

    async def run(self, req: RankingRequest) -> dict:
        domain = analysis.clean_domain(req.domain)
        if "." not in domain:
            raise DataForSEOError("Enter a domain like example.com.au", 400)
        market = await self._market(req)
        task = self.task(req, domain)
        res = await self.client.call(EP_RANKED, task, estimate=self.estimate_usd(), refresh=req.refresh)
        first = (res["result"] or [None])[0] or {}
        items = list(first.get("items") or [])
        cost, cached, total = float(res["cost"] or 0), res["cached"], first.get("total_count")
        # One request returns at most 1000 rows, so the extra rows for merging come from a second
        # request (offset 1000), sent only when DataForSEO has more matching keywords.
        extra = self.extra_rows() if req.merge_variants else 0
        if extra and total and total > len(items) and len(items) >= self.s.keywords_limit:
            page2 = {**task, "offset": len(items), "limit": extra}
            res2 = await self.client.call(EP_RANKED, page2, estimate=self.merge_extra_usd(), refresh=req.refresh)
            items += ((res2["result"] or [None])[0] or {}).get("items") or []
            cost += float(res2["cost"] or 0)
            cached = cached and res2["cached"]
        rows = analysis.flatten(items, domain, market["location_name"])
        fetched_rows = len(rows)
        merged: list[dict] = []
        if req.merge_variants:
            rows, merged = variants.apply(rows, self.s.keywords_limit, req.fuzzy_cutoff)
        else:
            rows = rows[: self.s.keywords_limit]
        summary = analysis.summarize(rows)
        summary["merged_variants"] = len(merged)
        summary["fetched_rows"] = fetched_rows
        _, terms, _ = analysis.build_brand_pattern(req.brand_terms)
        params = {
            "domain": domain, "location_code": req.location_code, "location_name": market["location_name"],
            "language_code": req.language_code, "language_name": market["language_name"],
            "max_position": req.max_position, "brand_mode": req.brand_mode, "brand_terms": terms,
            "merge_variants": req.merge_variants, "fuzzy_cutoff": req.fuzzy_cutoff,
        }
        result = {
            "rows": rows, "merged": merged, "summary": summary, "cost": round(cost, 5), "cached": cached,
            "fetched_at": res["fetched_at"], "total_count": total,
        }
        run_id = self.db.save_run(params, result)
        return {"id": run_id, "params": params, **result}
