import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import Recommendation, Reply
from app.services.anilist import AniListError


class FakePipeline:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    async def handle(self, query, session_id, emit=None):
        self.calls.append((query, session_id))
        if emit:
            await emit("Understanding your request…")
        if self.error:
            raise self.error
        return Reply(mode="recommend", message="Enjoy!", recommendations=[Recommendation(
            anilist_id=1, title="Trigun", score=9, reason="r", cover_image=None, description="d",
            site_url=None, year=1998, episodes=26, format="TV", genres=["Action"])])


def make_client(pipeline):
    app = create_app(Settings(openai_api_key="k", linkup_api_key="k"), use_lifespan=False)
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
