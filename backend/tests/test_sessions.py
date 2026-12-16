import asyncio

from app.sessions import SessionStore


def test_history_and_shown_ids(tmp_path):
    async def go():
        s = SessionStore(tmp_path / "s.db")
        await s.init()
        await s.add_turn("a", "q1", "r1", [{"id": 1, "title": "One"}], {"mode": "recommend"})
        await s.add_turn("a", "q2", "r2", [{"id": 2, "title": "Two"}], None)
        await s.add_turn("b", "other", "x", [{"id": 9, "title": "Nine"}], None)
        hist = await s.history("a", limit=5)
        assert [t.user_message for t in hist] == ["q1", "q2"]
        assert hist[0].intent == {"mode": "recommend"}
        assert await s.shown_ids("a") == {1, 2}
        assert [t.user_message for t in await s.history("a", limit=1)] == ["q2"]

    asyncio.run(go())
