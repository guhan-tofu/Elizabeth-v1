"""FastAPI app. Long-lived resources (HTTP client, MCP server, agents) are
created once at startup in `lifespan`, not per request."""
import logging
import shlex
from contextlib import AsyncExitStack, asynccontextmanager

import httpx
from agents import set_default_openai_client
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from openai import AsyncOpenAI

from app.agents.qa import QAAgent, build_mcp_server
from app.api.routes import router
from app.config import Settings, get_settings
from app.pipeline.run import Pipeline
from app.services.anilist import AniListClient
from app.services.llm import LLM
from app.services.websearch import WebSearch
from app.sessions import SessionStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("elizabeth")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s: Settings = app.state.settings
    async with AsyncExitStack() as stack:
        http = await stack.enter_async_context(httpx.AsyncClient(timeout=s.http_timeout_seconds))
        openai_client = AsyncOpenAI(
            api_key=s.openai_api_key.get_secret_value(), timeout=s.llm_timeout_seconds, max_retries=2
        )
        set_default_openai_client(openai_client)

        anilist = AniListClient(http, s.anilist_url, s.tags_path)
        await anilist.load_genres()
        web = WebSearch(s.linkup_api_key.get_secret_value(), depth=s.web_search_depth)
        sessions = SessionStore(s.sessions_db_path)
        await sessions.init()

        mcp = None
        app.state.mcp_ready = False
        if s.enable_mcp:
            try:
                mcp = build_mcp_server(s.anilist_mcp_command, shlex.split(s.anilist_mcp_args))
                await stack.enter_async_context(mcp)
                app.state.mcp_ready = True
                log.info("AniList MCP server started")
            except Exception as e:  # noqa: BLE001 - degrade: Q&A falls back to web search only
                log.warning("AniList MCP server unavailable, Q&A will use web search only: %s", e)
                mcp = None

        qa = QAAgent(s.model_qa, web, mcp)
        app.state.pipeline = Pipeline(s, anilist, web, LLM(openai_client), sessions, qa)
        log.info("Elizabeth ready")
        yield


def create_app(settings: Settings | None = None, use_lifespan: bool = True) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Elizabeth AI", lifespan=lifespan if use_lifespan else None)
    app.state.settings = settings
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
