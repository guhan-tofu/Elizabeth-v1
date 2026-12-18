"""FastAPI app. Long-lived resources (HTTP client, MCP server, agents) are
created once at startup in `lifespan`, not per request."""
import asyncio
import logging
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.guards import Guards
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
        cleanup = asyncio.create_task(run_daily(app.state.pipeline, app.state.settings.retention_days))
        log.info("Elizabeth ready")
        try:
            yield
        finally:
            cleanup.cancel()


def create_app(settings: Settings | None = None, use_lifespan: bool = True) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Elizabeth AI", lifespan=lifespan if use_lifespan else None)
    app.state.settings = settings
    app.state.guards = Guards(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.include_router(router)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    s = get_settings()
    uvicorn.run("app.main:app", host=s.host, port=s.port)
