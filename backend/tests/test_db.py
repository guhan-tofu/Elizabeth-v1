"""Every store against SQLite, and against Postgres too when TEST_DATABASE_URL is
set (CI runs a Postgres service). Each Postgres test gets its own schema."""
import asyncio
import os
import uuid

import pytest
from cryptography.fernet import Fernet

from app.accounts import AccountStore
from app.api.guards import DbRateLimiter
from app.db import Database
from app.feedback import FeedbackStore
from app.services.cache import ResponseCache
from app.sessions import SessionStore
from app.tracing import Trace, TraceStore

PG = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(params=["sqlite"] + (["postgres"] if PG else []))
def db(request, tmp_path):
    if request.param == "sqlite":
        yield Database(tmp_path / "t.db")
        return
    import psycopg
    schema = f"t_{uuid.uuid4().hex[:10]}"
    with psycopg.connect(PG, autocommit=True) as c:
        c.execute(f"CREATE SCHEMA {schema}")
    sep = "&" if "?" in PG else "?"
    database = Database(f"{PG}{sep}options=-csearch_path%3D{schema}")
    yield database
    database.close()
    with psycopg.connect(PG, autocommit=True) as c:
        c.execute(f"DROP SCHEMA {schema} CASCADE")


def run(coro):
    return asyncio.run(coro)


def test_sessions(db):
    s = SessionStore(db)
    run(s.init())
    run(s.add_turn("a", "hi", "hello", [{"id": 1, "title": "X"}], {"mode": "chat"}))
    run(s.add_turn("a", "more", "ok", [{"id": 2, "title": "Y"}], None))
    history = run(s.history("a", 5))
    assert [t.user_message for t in history] == ["hi", "more"] and history[0].intent == {"mode": "chat"}
    assert run(s.shown_ids("a")) == {1, 2}
    assert run(s.delete_before(10**12)) == 2


def test_traces_upsert_tokens_and_cleanup(db):
    t = TraceStore(db)
    run(t.init())
    tr = Trace(session_id="a", query="q")
    tr.add_llm_call("m", 10, 100, 20)
    run(t.save(tr))
    tr.error = "boom"
    run(t.save(tr))                                 # saving again updates, never duplicates
    assert run(t.get(tr.request_id))["error"] == "boom"
    assert run(t.tokens_since(0)) == 120
    assert run(t.delete_before(10**12)) == 1


def test_cache(db):
    c = ResponseCache(db, ttl_seconds=3600)
    run(c.init())
    run(c.set("k", {"x": 1}))
    run(c.set("k", {"x": 2}))
    assert run(c.get("k")) == {"x": 2} and run(c.get("missing")) is None


def test_feedback(db):
    f = FeedbackStore(db)
    run(f.init())
    run(f.record("s", 1, "up", "A"))
    run(f.record("s", 1, "down", "A", user_id=7))
    run(f.record("s", 2, "seen", "B"))
    run(f.record("s", 2, "none", "B"))
    sig = run(f.signals("other-chat", user_id=7))
    assert sig.hidden_ids == {1} and sig.disliked == ["A"]


def test_accounts(db):
    a = AccountStore(db, Fernet.generate_key().decode())
    run(a.init())
    state = run(a.new_state())
    assert run(a.use_state(state)) and not run(a.use_state(state))
    login = run(a.sign_in(5, "Gin", None, "tok"))
    run(a.sign_in(5, "Gintoki", None, "tok2"))       # same user again: updated, not duplicated
    v = run(a.viewer(login))
    assert (v.name, v.anilist_token) == ("Gintoki", "tok2")
    assert run(a.sign_out(login)) and run(a.viewer(login)) is None


def test_shared_rate_limit(db):
    now = [1000.0]
    first = DbRateLimiter(db, "recommend", [(2, 60)], clock=lambda: now[0])
    second = DbRateLimiter(db, "recommend", [(2, 60)], clock=lambda: now[0])   # another instance
    first.init()
    assert run(first.check("ip")) is None and run(second.check("ip")) is None
    assert run(first.check("ip")) >= 1               # both instances' hits counted
    assert run(second.check("other-ip")) is None
    now[0] += 61
    assert run(second.check("ip")) is None
    assert first._purge(now[0] - 30) == 3           # the three hits from the first minute


def test_postgres_tables_get_row_level_security(db):
    if not db.is_postgres:
        pytest.skip("Postgres only")
    SessionStore(db)._init()
    with db.connect() as c:
        enabled = c.execute("SELECT relrowsecurity FROM pg_class WHERE relname = 'turns'").fetchone()[0]
    assert enabled
