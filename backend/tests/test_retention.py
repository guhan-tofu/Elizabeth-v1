import asyncio
import sqlite3
import time
from types import SimpleNamespace

from app.retention import purge_once
from app.services.cache import ResponseCache
from app.sessions import SessionStore
from app.tracing import Trace, TraceStore


def test_purge_deletes_only_old_chats_and_traces(tmp_path):
    db = tmp_path / "s.db"
    sessions, traces, cache = SessionStore(db), TraceStore(db), ResponseCache(db, ttl_seconds=3600)

    async def go():
        for store in (sessions, traces, cache):
            await store.init()
        await sessions.add_turn("s", "old", "r", [], None)
        await sessions.add_turn("s", "new", "r", [], None)
        old, new = Trace(session_id="s", query="old"), Trace(session_id="s", query="new")
        await traces.save(old)
        await traces.save(new)
        with sqlite3.connect(db) as c:
            ancient = time.time() - 40 * 86400
            c.execute("UPDATE turns SET created_at = ? WHERE user_message = 'old'", (ancient,))
            c.execute("UPDATE traces SET created_at = ? WHERE query = 'old'", (ancient,))
        pipeline = SimpleNamespace(sessions=sessions, traces=traces, anilist=SimpleNamespace(cache=cache))
        counts = await purge_once(pipeline, retention_days=30)
        return counts, [t.user_message for t in await sessions.history("s", 10)]

    counts, left = asyncio.run(go())
    assert counts == {"turns": 1, "traces": 1, "cache": 0}
    assert left == ["new"]
