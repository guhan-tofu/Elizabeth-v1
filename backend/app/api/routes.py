import asyncio
import json
import logging
import uuid

import openai
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.models import RecommendRequest, Reply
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
    state = request.app.state
    return {"status": "ok", "mcp": getattr(state, "mcp_ready", False)}


@router.post("/recommend", response_model=Reply)
async def recommend(body: RecommendRequest, request: Request) -> Reply:
    pipeline = request.app.state.pipeline
    session_id = body.session_id or str(uuid.uuid4())
    try:
        reply = await asyncio.wait_for(
            pipeline.handle(body.query, session_id), timeout=request.app.state.settings.llm_timeout_seconds * 2
        )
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
    """Server-Sent Events: `status` events while working, then one `result` or `error`."""
    pipeline = request.app.state.pipeline
    session_id = body.session_id or str(uuid.uuid4())
    queue: asyncio.Queue[dict] = asyncio.Queue()

    async def emit(message: str) -> None:
        await queue.put({"type": "status", "message": message})

    async def work() -> None:
        try:
            reply = await pipeline.handle(body.query, session_id, emit)
            reply.meta["session_id"] = session_id
            await queue.put({"type": "result", "reply": reply.model_dump()})
        except Exception as e:  # noqa: BLE001
            log.exception("recommend/stream failed")
            _, message = friendly_error(e)
            await queue.put({"type": "error", "message": message})

    async def events():
        task = asyncio.create_task(work())
        timeout = request.app.state.settings.llm_timeout_seconds * 2
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=timeout)
                except asyncio.TimeoutError:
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
