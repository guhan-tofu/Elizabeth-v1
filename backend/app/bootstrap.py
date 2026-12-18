"""Builds the pipeline and its long-lived resources. Used by the API server at
startup and by the eval runner, so evals exercise exactly what production runs."""
import logging
import shlex
from contextlib import AsyncExitStack

import httpx
from agents import set_default_openai_client, set_tracing_disabled
from openai import AsyncOpenAI

from app.agents.qa import QAAgent, build_mcp_server
from app.config import Settings
from app.feedback import FeedbackStore
from app.pipeline.run import Pipeline
from app.services.anilist import AniListClient
from app.services.cache import ResponseCache
from app.services.llm import LLM
from app.services.websearch import WebSearch
from app.sessions import SessionStore
from app.tracing import TraceStore

log = logging.getLogger("elizabeth")


async def build_pipeline(s: Settings, stack: AsyncExitStack) -> tuple[Pipeline, bool]:
    """Returns (pipeline, mcp_ready). Resources close when `stack` closes."""
    http = await stack.enter_async_context(httpx.AsyncClient(timeout=s.http_timeout_seconds))
    openai_client = AsyncOpenAI(
        api_key=s.openai_api_key.get_secret_value(), timeout=s.llm_timeout_seconds, max_retries=2
    )
    set_default_openai_client(openai_client)
    # The Agents SDK uploads every agent run (user questions included) to OpenAI's
    # trace dashboard unless told not to. Our own traces stay in our database.
    set_tracing_disabled(not s.openai_agents_tracing)

    cache = ResponseCache(s.sessions_db_path, ttl_seconds=s.anilist_cache_ttl_hours * 3600)
    await cache.init()
    anilist = AniListClient(
        http, s.anilist_url, s.tags_path, retries=s.anilist_retries, max_wait_seconds=s.anilist_max_wait_seconds,
        cache=cache, requests_per_minute=s.anilist_requests_per_minute,
    )
    await anilist.load_genres()
    web = WebSearch(s.linkup_api_key.get_secret_value(), depth=s.web_search_depth)
    sessions = SessionStore(s.sessions_db_path)
    await sessions.init()
    traces = TraceStore(s.sessions_db_path)
    await traces.init()
    feedback = FeedbackStore(s.sessions_db_path)
    await feedback.init()

    mcp = None
    if s.enable_mcp:
        try:
            mcp = build_mcp_server(s.anilist_mcp_command, shlex.split(s.anilist_mcp_args))
            await stack.enter_async_context(mcp)
            log.info("AniList MCP server started")
        except Exception as e:  # noqa: BLE001 - degrade: Q&A falls back to web search only
            log.warning("AniList MCP server unavailable, Q&A will use web search only: %s", e)
            mcp = None

    qa = QAAgent(s.model_qa, web, mcp)
    pipeline = Pipeline(s, anilist, web, LLM(openai_client), sessions, qa, traces, feedback)
    return pipeline, mcp is not None
