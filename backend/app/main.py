"""FastAPI app: JSON API under /api. DataForSEO credentials stay on the server and are never sent back."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from . import analysis, excel
from .config import Settings, get_settings
from .dataforseo import DataForSEOClient, DataForSEOError
from .db import Database
from .services import (CredentialsIn, CredentialStore, MarketService, RankingRequest, RankingService, TestIn,
                       test_connection)

logging.basicConfig(level=logging.INFO)


def create_app(settings: Settings | None = None, client: DataForSEOClient | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = Database(settings.database_path)
        creds = CredentialStore(settings, db)
        c = client or DataForSEOClient(settings, db, get_auth=creds.auth)
        c.db = db
        c.get_auth = creds.auth
        app.state.db = db
        app.state.creds = creds
        app.state.client = c
        app.state.markets = MarketService(settings, db, c)
        app.state.rankings = RankingService(settings, db, c, app.state.markets)
        yield
        await c.aclose()

    app = FastAPI(title="Search Lab: Domain Keyword Ranking", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(DataForSEOError)
    async def dfs_error(_: Request, exc: DataForSEOError):
        return JSONResponse(status_code=exc.status, content={"detail": str(exc)})

    @app.get("/api/health")
    async def health(request: Request):
        st = request.app.state.creds.status()
        return {"ok": True, "mock": settings.dataforseo_mock, "credentials_set": st["password_set"],
                "estimate_usd": request.app.state.rankings.estimate_usd(),
                "merge_extra_usd": request.app.state.rankings.merge_extra_usd(),
                "merge_fetch_limit": settings.merge_fetch_limit,
                "keywords_limit": settings.keywords_limit, "cache_ttl_days": settings.cache_ttl_days}

    @app.get("/api/usage")
    async def usage(request: Request):
        db: Database = request.app.state.db
        return {"spent_today_usd": round(db.spend_today(), 4), "spent_total_usd": round(db.spend_total(), 4),
                "cap_usd": settings.daily_spend_cap_usd}

    # ---- settings ----------------------------------------------------------
    @app.get("/api/settings")
    async def get_creds(request: Request):
        return request.app.state.creds.status()

    @app.put("/api/settings")
    async def save_creds(body: CredentialsIn, request: Request):
        creds: CredentialStore = request.app.state.creds
        if not body.password and creds.status()["source"] != "app":
            raise HTTPException(400, "Enter your API password.")
        creds.save(body.login, body.password or None)
        return creds.status()

    @app.delete("/api/settings")
    async def clear_creds(request: Request):
        request.app.state.creds.clear()
        return request.app.state.creds.status()

    @app.post("/api/settings/test")
    async def test_creds(body: TestIn, request: Request):
        return await test_connection(request.app.state.client, request.app.state.creds, body)

    # ---- data --------------------------------------------------------------
    @app.get("/api/markets")
    async def markets(request: Request, refresh: bool = False):
        svc: MarketService = request.app.state.markets
        if refresh:
            await svc.ensure(force=True)
        return await svc.list()

    @app.post("/api/rankings")
    async def rankings(req: RankingRequest, request: Request):
        return await request.app.state.rankings.run(req)

    @app.get("/api/runs")
    async def runs(request: Request):
        return request.app.state.db.list_runs()

    def _run(request: Request, run_id: int) -> dict:
        run = request.app.state.db.get_run(run_id)
        if not run:
            raise HTTPException(404, "That fetch was not found.")
        return run

    @app.get("/api/runs/{run_id}")
    async def get_run(run_id: int, request: Request):
        return {**_run(request, run_id), "cached": True}

    @app.get("/api/runs/{run_id}/workbook")
    async def workbook(run_id: int, request: Request):
        run = _run(request, run_id)
        return {"filename": excel.filename_for(run), "tabs": analysis.workbook_tables(run)}

    @app.get("/api/runs/{run_id}/export.xlsx")
    async def export(run_id: int, request: Request):
        run = _run(request, run_id)
        return Response(
            excel.build_xlsx(run),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{excel.filename_for(run)}"'},
        )

    return app


app = create_app()
