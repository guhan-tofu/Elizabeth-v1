import asyncio

from fastapi.testclient import TestClient

from app.accounts import Profile
from app.config import Settings
from app.feedback import FeedbackStore, Signals
from app.main import create_app
from app.pipeline.run import filter_candidates, taste_text
from tests.factories import cand, intent


def test_feedback_signals_per_chat_and_per_user(tmp_path):
    f = FeedbackStore(tmp_path / "f.db")

    async def go():
        await f.init()
        await f.record("s1", 1, "up", "Trigun")
        await f.record("s1", 2, "down", "Haikyu")
        await f.record("s1", 3, "seen", "Bebop")
        await f.record("s1", 3, "none", "Bebop")          # undo
        await f.record("s2", 4, "down", "Other", user_id=9)
        return await f.signals("s1"), await f.signals("s3", user_id=9)
    mine, signed_in_elsewhere = asyncio.run(go())
    assert mine == Signals({2}, ["Trigun"], ["Haikyu"])
    assert signed_in_elsewhere.hidden_ids == {4}           # follows the AniList user to a new chat


def test_filter_gives_personal_reasons():
    dropped = {}
    pool = filter_candidates([cand(1), cand(2), cand(3)], intent(), set(), [], 10, dropped,
                             {1: "already on your AniList list", 2: "you marked it down or seen"})
    assert [c.id for c in pool] == [3]
    assert dropped == {1: "already on your AniList list", 2: "you marked it down or seen"}


def test_taste_text():
    assert taste_text(None, Signals(set(), [], [])) == ""
    text = taste_text(Profile(favourites=["Gintama"], disliked=["Meh"]), Signals(set(), ["Trigun"], ["Meh", "X"]))
    assert "Gintama" in text and "Trigun" in text and text.count("Meh") == 1


def test_feedback_endpoint_records_and_validates(tmp_path):
    store = FeedbackStore(tmp_path / "f.db")
    asyncio.run(store.init())
    app = create_app(Settings(openai_api_key="k", linkup_api_key="k"), use_lifespan=False)

    class P:
        feedback = store
    app.state.pipeline = P()
    c = TestClient(app)
    ok = c.post("/feedback", json={"session_id": "s", "anilist_id": 5, "verdict": "down", "title": "Haikyu",
                                   "request_id": "r1", "query": "like food wars"})
    assert ok.status_code == 200
    assert asyncio.run(store.signals("s")).hidden_ids == {5}
    assert c.post("/feedback", json={"session_id": "s", "anilist_id": 5, "verdict": "meh"}).status_code == 422


def test_feedback_report_groups_downvotes_by_request():
    from evals.feedback import report
    day = 1_766_000_000
    md = report([(day, "like food wars", "HAIKYU!!", 20464, "down", "r1"),
                 (day, "like food wars", "Dr. STONE", 105333, "down", "r2"),
                 (day, "like food wars", "Yakitate!! Japan", 1, "up", "r1")], 30)
    assert "| 1 | 2 | 0 | 33% |" in md
    assert "- **like food wars**" in md and "HAIKYU!! (AniList 20464, request `r1`)" in md
    assert "Yakitate!! Japan" in md
