import asyncio
import json
import secrets
import logging
import uuid

import openai
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.api.auth import current_viewer
from app.api.guards import Guards, Refused
from app.retention import purge_once
from app.models import FeedbackRequest, RecommendRequest, Reply
from app.pipeline.run import RetrievalFailed
from app.services.anilist import AniListError

log = logging.getLogger(__name__)
router = APIRouter()


def friendly_error(e: Exception) -> tuple[int, str]:
    """Map internal failures to an HTTP status and a message the user can act on."""
    if isinstance(e, openai.RateLimitError):
        return 429, "I'm getting too many requests right now. Please try again in a minute."
    if isinstance(e, (openai.APITimeoutError, asyncio.TimeoutError, TimeoutError)):
        return 504, "That took too long. Please try again."
    if isinstance(e, (AniListError, RetrievalFailed)):
        return 502, "I can't reach AniList right now. Please try again shortly."
    if isinstance(e, openai.APIError):
        return 502, "My language model is having trouble right now. Please try again."
    return 500, "Something went wrong on my side. Please try again."


@router.get("/health")
async def health(request: Request) -> dict:
    """Liveness: the process is up. Cheap enough for a load balancer to poll."""
    state = request.app.state
    return {"status": "ok", "mcp": getattr(state, "mcp_ready", False)}


@router.get("/health/ready")
async def ready(request: Request) -> JSONResponse:
    """Readiness: can Elizabeth actually answer? Checks storage, AniList, the MCP
    server and the daily budget. 503 if something she needs is down."""
    state = request.app.state
    pipeline = getattr(state, "pipeline", None)
    checks: dict[str, object] = {}
    try:
        await pipeline.sessions.history("health-check", 1)
        checks["storage"] = "ok"
    except Exception as e:  # noqa: BLE001
        checks["storage"] = f"failed: {type(e).__name__}"
    throttle = getattr(pipeline.anilist, "throttle", None)
    if throttle is not None and throttle.lock.locked():
        # Requests are already queued for AniList: it is reachable, just at its
        # rate limit. A probe would wait in that queue, so report instead.
        checks["anilist"] = "ok (at rate limit, requests queued)"
    else:
        try:
            await asyncio.wait_for(pipeline.anilist.query(
                "query { SiteStatistics { anime(perPage: 1) { nodes { count } } } }", retries=0, use_cache=False,
            ), timeout=5)
            checks["anilist"] = "ok"
        except Exception as e:  # noqa: BLE001
            checks["anilist"] = f"failed: {type(e).__name__}"
    checks["mcp"] = "ok" if getattr(state, "mcp_ready", False) else "off (Q&A uses web search only)"
    guards: Guards = state.guards
    used = await guards.tokens_used_today()
    budget = state.settings.daily_token_budget
    checks["budget"] = {"tokens_used_today": used, "daily_budget": budget or None}
    cache = getattr(pipeline.anilist, "cache", None)
    if cache is not None:
        checks["anilist_cache"] = {"hits": cache.hits, "misses": cache.misses}
    ok = checks["storage"] == "ok" and str(checks["anilist"]).startswith("ok") and not (budget and used >= budget)
    return JSONResponse({"status": "ok" if ok else "degraded", "checks": checks}, status_code=200 if ok else 503)


async def _personal(request: Request) -> dict:
    """The signed-in user's id and AniList profile, or nothing for guests."""
    viewer = await current_viewer(request)
    if viewer is None:
        return {}
    profile = await request.app.state.profiles.get(request.app.state.pipeline.anilist, viewer)
    return {"profile": profile, "user_id": viewer.anilist_id}


def _refused(e: Refused) -> HTTPException:
    headers = {"Retry-After": str(e.retry_after)} if e.retry_after else None
    return HTTPException(status_code=e.status, detail=e.message, headers=headers)


@router.post("/recommend", response_model=Reply)
async def recommend(body: RecommendRequest, request: Request) -> Reply:
    state = request.app.state
    guards: Guards = state.guards
    session_id = body.session_id or str(uuid.uuid4())
    try:
        await guards.admit(request)
        async with asyncio.timeout(state.settings.request_timeout_seconds):
            async with guards.slot():
                reply = await state.pipeline.handle(body.query, session_id, **await _personal(request))
    except Refused as e:
        raise _refused(e) from e
    except Exception as e:  # noqa: BLE001
        log.exception("recommend failed")
        status, message = friendly_error(e)
        raise HTTPException(status_code=status, detail=message) from e
    reply.meta["session_id"] = session_id
    return reply


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post("/recommend/stream")
async def recommend_stream(body: RecommendRequest, request: Request) -> StreamingResponse:
    """Server-Sent Events: `status` events while working, then one `result` or `error`.
    Rate-limit and budget refusals are plain HTTP errors, before the stream opens."""
    state = request.app.state
    guards: Guards = state.guards
    try:
        await guards.admit(request)
    except Refused as e:
        raise _refused(e) from e
    session_id = body.session_id or str(uuid.uuid4())
    personal = await _personal(request)
    queue: asyncio.Queue[dict] = asyncio.Queue()

    async def emit(message: str) -> None:
        await queue.put({"type": "status", "message": message})

    async def work() -> None:
        try:
            async with guards.slot(emit):
                reply = await state.pipeline.handle(body.query, session_id, emit, **personal)
            reply.meta["session_id"] = session_id
            await queue.put({"type": "result", "reply": reply.model_dump()})
        except Refused as e:
            await queue.put({"type": "error", "message": e.message})
        except Exception as e:  # noqa: BLE001
            log.exception("recommend/stream failed")
            _, message = friendly_error(e)
            await queue.put({"type": "error", "message": message})

    async def events():
        task = asyncio.create_task(work())
        # One deadline for the whole reply. (Before, the wait restarted after
        # every status message, so a slow request could run far past it.)
        deadline = asyncio.get_running_loop().time() + state.settings.request_timeout_seconds
        try:
            while True:
                remaining = deadline - asyncio.get_running_loop().time()
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=max(remaining, 0))
                except TimeoutError:
                    yield _sse({"type": "error", "message": "That took too long. Please try again."})
                    return
                yield _sse(event)
                if event["type"] in ("result", "error"):
                    return
        finally:
            task.cancel()  # client went away or we finished: stop any leftover work

    return StreamingResponse(
        events(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/feedback")
async def feedback(body: FeedbackRequest, request: Request) -> dict:
    """Up, down or "seen it" on one pick. Down and seen hide that title from
    future picks; every vote is kept for the evals (see evals/feedback.py)."""
    state = request.app.state
    wait = await state.guards.check_rate(state.guards.feedback_limiter, request)
    if wait is not None:
        raise HTTPException(429, "Too many clicks. Slow down a little.", headers={"Retry-After": str(wait)})
    store = state.pipeline.feedback
    if store is None:
        raise HTTPException(503, "Feedback is not available right now.")
    viewer = await current_viewer(request)
    await store.record(body.session_id, body.anilist_id, body.verdict, body.title, body.request_id,
                       body.query, viewer.anilist_id if viewer else None)
    return {"ok": True}


@router.get("/cron/retention")
async def cron_retention(request: Request) -> dict:
    """Daily cleanup for serverless hosting, called by Vercel Cron (see vercel.json).
    Only Vercel knows CRON_SECRET, so nobody else can trigger it."""
    s = request.app.state.settings
    expected = s.cron_secret.get_secret_value() if s.cron_secret else ""
    given = request.headers.get("authorization", "")
    if not expected or not secrets.compare_digest(given, f"Bearer {expected}"):
        raise HTTPException(401, "Not allowed.")
    state = request.app.state
    counts = await purge_once(state.pipeline, s.retention_days, state.accounts, state.guards)
    log.info("retention: deleted %s", counts)
    return {"deleted": counts}
