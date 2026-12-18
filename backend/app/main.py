"""FastAPI app. Long-lived resources (HTTP client, MCP server, agents) are
created once at startup in `lifespan`, not per request."""
import asyncio
import logging
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.guards import Guards
from app.accounts import AccountStore
from app.api.auth import ProfileCache
from app.api.auth import router as auth_router
from app.api.routes import router
from app.bootstrap import build_pipeline
from app.config import Settings, get_settings
from app.retention import run_daily

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("elizabeth")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncExitStack() as stack:
        app.state.pipeline, app.state.mcp_ready = await build_pipeline(app.state.settings, stack)
        app.state.guards.traces = app.state.pipeline.traces
        s = app.state.settings
        db = app.state.pipeline.sessions.db
        if db.is_postgres:  # several instances may run: count rate limits in the database
            await app.state.guards.use_database(db)
        if s.login_enabled:
            app.state.accounts = AccountStore(db, s.token_encryption_key.get_secret_value(),
                                              s.login_days)
            await app.state.accounts.init()
            log.info("AniList sign-in enabled")
        # On a server that stays up, clean up from a background loop. Serverless
        # functions are frozen between requests, so there a daily cron does it.
        cleanup = None if s.serverless else asyncio.create_task(
            run_daily(app.state.pipeline, s.retention_days, app.state.accounts, app.state.guards))
        log.info("Elizabeth ready (%s, %s)", "Postgres" if db.is_postgres else "SQLite",
                 "serverless" if s.serverless else "long-running")
        try:
            yield
        finally:
            if cleanup:
                cleanup.cancel()


def create_app(settings: Settings | None = None, use_lifespan: bool = True) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Elizabeth AI", lifespan=lifespan if use_lifespan else None)
    app.state.settings = settings
    app.state.guards = Guards(settings)
    app.state.accounts = None
    app.state.profiles = ProfileCache(settings.profile_cache_minutes * 60)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.include_router(router)
    app.include_router(auth_router)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    s = get_settings()
    uvicorn.run("app.main:app", host=s.host, port=s.port)
