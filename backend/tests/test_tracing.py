import asyncio

import pytest

from app.config import Settings
from app.models import Pick, RankResult
from app.pipeline.run import Pipeline
from app.sessions import SessionStore
from app.tracing import Trace, TraceStore
from tests.factories import cand, intent


class FakeAniList:
    genres = ["Action", "Comedy"]
    tags = []

    async def similar_to(self, titles):
        return [], [cand(1, sources=["similar to X"]), cand(2, sources=["similar to X"], is_sequel=True)]

    async def search(self, genres, tags, c):
        return []

    async def resolve_titles(self, titles, source):
        return []


class ScriptedLLM:
    def __init__(self, *results):
        self.results = list(results)

    async def parse(self, *, model, instructions, input, schema):
        r = self.results.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def make(tmp_path, llm):
    s = Settings(openai_api_key="k", linkup_api_key="k")
    db = tmp_path / "t.db"
    sessions, traces = SessionStore(db), TraceStore(db)
    asyncio.run(sessions.init())
    asyncio.run(traces.init())
    return Pipeline(s, FakeAniList(), None, llm, sessions, None, traces), traces


def test_trace_records_every_stage_and_is_saved(tmp_path):
    it = intent(reference_titles=["X"])
    ranked = RankResult(message="Here.", picks=[Pick(anilist_id=1, score=8, reason="fits")])
    pipeline, traces = make(tmp_path, ScriptedLLM(it, ranked))
    trace = Trace(session_id="s", query="like X")
    reply = asyncio.run(pipeline.handle("like X", "s", trace=trace))

    assert reply.meta["request_id"] == trace.request_id
    assert set(trace.stages) >= {"history", "understand", "retrieve", "filter", "rank"}
    assert trace.stages["filter"]["dropped"] == {"2": "sequel"}
    assert trace.stages["rank"]["final_picks"][0]["anilist_id"] == 1
    saved = asyncio.run(traces.get(trace.request_id))
    assert saved["mode"] == "recommend" and saved["error"] is None


def test_trace_is_saved_when_the_request_fails(tmp_path):
    pipeline, traces = make(tmp_path, ScriptedLLM(RuntimeError("model down")))
    trace = Trace(session_id="s", query="hi")
    with pytest.raises(RuntimeError):
        asyncio.run(pipeline.handle("hi", "s", trace=trace))
    saved = asyncio.run(traces.get(trace.request_id))
    assert saved["error"] == "RuntimeError: model down"
    assert "total" in saved["timings_ms"]
