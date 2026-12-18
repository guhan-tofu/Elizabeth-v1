import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import Recommendation, Reply
from app.services.anilist import AniListError


class FakePipeline:
    def __init__(self, error=None, delay=0.0):
        self.error = error
        self.delay = delay
        self.calls = []

    async def handle(self, query, session_id, emit=None):
        self.calls.append((query, session_id))
        if self.delay:
            await asyncio.sleep(self.delay)
        if emit:
            await emit("Understanding your request…")
        if self.error:
            raise self.error
        return Reply(mode="recommend", message="Enjoy!", recommendations=[Recommendation(
            anilist_id=1, title="Trigun", score=9, reason="r", cover_image=None, description="d",
            site_url=None, year=1998, episodes=26, format="TV", genres=["Action"])])


def make_client(pipeline, **settings):
    app = create_app(Settings(openai_api_key="k", linkup_api_key="k", **settings), use_lifespan=False)
    app.state.pipeline = pipeline
    return TestClient(app)


def test_health():
    assert make_client(FakePipeline()).get("/health").json()["status"] == "ok"


def test_recommend_returns_reply_and_session_id():
    p = FakePipeline()
    r = make_client(p).post("/recommend", json={"query": "like Bebop", "session_id": "abc"})
    assert r.status_code == 200
    body = r.json()
    assert body["recommendations"][0]["title"] == "Trigun"
    assert body["meta"]["session_id"] == "abc"
    assert p.calls == [("like Bebop", "abc")]


@pytest.mark.parametrize("payload", [{"query": ""}, {"query": "x" * 501}, {}])
def test_recommend_validates_input(payload):
    assert make_client(FakePipeline()).post("/recommend", json=payload).status_code == 422


def test_recommend_maps_errors_to_friendly_messages():
    r = make_client(FakePipeline(error=AniListError("down"))).post("/recommend", json={"query": "x"})
    assert r.status_code == 502
    assert "AniList" in r.json()["detail"]


def test_stream_emits_status_then_result():
    r = make_client(FakePipeline()).post("/recommend/stream", json={"query": "x"})
    events = [json.loads(l[6:]) for l in r.text.splitlines() if l.startswith("data: ")]
    assert [e["type"] for e in events] == ["status", "result"]
    assert events[1]["reply"]["recommendations"][0]["title"] == "Trigun"


def test_stream_emits_error_event():
    r = make_client(FakePipeline(error=RuntimeError("boom"))).post("/recommend/stream", json={"query": "x"})
    events = [json.loads(l[6:]) for l in r.text.splitlines() if l.startswith("data: ")]
    assert events[-1]["type"] == "error"
    assert "boom" not in events[-1]["message"]  # internals never leak to the user


def sse(r):
    return [json.loads(l[6:]) for l in r.text.splitlines() if l.startswith("data: ")]


def test_rate_limit_per_client_returns_429_with_retry_after():
    p = FakePipeline()
    c = make_client(p, rate_limit_per_minute=2)
    assert [c.post("/recommend", json={"query": "x"}).status_code for _ in range(2)] == [200, 200]
    r = c.post("/recommend/stream", json={"query": "x"})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    assert len(p.calls) == 2  # refused before any work


class FakeTraces:
    def __init__(self, used):
        self.used = used

    async def tokens_since(self, since):
        return self.used


def test_daily_budget_refuses_once_spent():
    p = FakePipeline()
    c = make_client(p, daily_token_budget=1000)
    c.app.state.guards.traces = FakeTraces(1000)
    r = c.post("/recommend", json={"query": "x"})
    assert r.status_code == 503 and "tomorrow" in r.json()["detail"]
    assert p.calls == []


def test_stream_deadline_covers_the_whole_reply():
    # A pipeline that keeps sending status messages must still be cut off.
    class Chatty(FakePipeline):
        async def handle(self, query, session_id, emit=None):
            while True:
                await emit("still working")
                await asyncio.sleep(0.05)

    r = make_client(Chatty(), request_timeout_seconds=0.3).post("/recommend/stream", json={"query": "x"})
    events = sse(r)
    assert events[-1] == {"type": "error", "message": "That took too long. Please try again."}


def test_requests_over_the_concurrency_cap_queue_then_get_a_busy_sign():
    import httpx
    app = make_client(FakePipeline(delay=0.3), max_concurrent_requests=1, queue_wait_seconds=0.1).app

    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as http:
            return await asyncio.gather(
                http.post("/recommend", json={"query": "a"}),
                http.post("/recommend/stream", json={"query": "b"}),
            )
    first, second = asyncio.run(go())
    assert first.status_code == 200
    events = sse(second)
    assert events[0]["message"].startswith("Lots of people asking")
    assert events[-1]["type"] == "error" and "swamped" in events[-1]["message"]


def test_readiness_reports_degraded_when_anilist_is_down():
    from types import SimpleNamespace

    class Sessions:
        async def history(self, session_id, limit):
            return []

    class DownAniList:
        cache = None

        async def query(self, *a, **kw):
            raise AniListError("down")

    p = FakePipeline()
    p.sessions, p.anilist = Sessions(), DownAniList()
    r = make_client(p).get("/health/ready")
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "degraded" and body["checks"]["storage"] == "ok"
    assert body["checks"]["anilist"].startswith("failed")


def test_cron_cleanup_needs_the_secret():
    from types import SimpleNamespace

    class Store:
        async def delete_before(self, cutoff):
            return 0

    p = FakePipeline()
    p.sessions, p.traces, p.feedback = Store(), None, None
    p.anilist = SimpleNamespace(cache=None)
    c = make_client(p, cron_secret="s3cret")
    assert c.get("/cron/retention").status_code == 401
    assert c.get("/cron/retention", headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = c.get("/cron/retention", headers={"Authorization": "Bearer s3cret"})
    assert ok.status_code == 200 and ok.json()["deleted"]["turns"] == 0
    assert make_client(p).get("/cron/retention", headers={"Authorization": "Bearer "}).status_code == 401
