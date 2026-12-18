"""Feedback on individual picks: up, down, or "seen it".

Two uses:
- Product: titles marked down or seen are never recommended again in that chat
  (or to that AniList user, if signed in); liked ones tell the ranker your taste.
- Evals: every "down" is a real user saying a pick was wrong. `python -m
  evals.feedback` turns them into candidate golden-set labels, so the test set
  grows from real complaints instead of guesses.
"""
import asyncio
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Verdict = Literal["up", "down", "seen", "none"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback (
    session_id TEXT NOT NULL,
    anilist_id INTEGER NOT NULL,
    anilist_user_id INTEGER,
    request_id TEXT,
    title TEXT NOT NULL,
    query TEXT,
    verdict TEXT NOT NULL,
    created_at REAL NOT NULL,
    PRIMARY KEY (session_id, anilist_id)
);
CREATE INDEX IF NOT EXISTS idx_feedback_user ON feedback(anilist_user_id);
CREATE INDEX IF NOT EXISTS idx_feedback_created ON feedback(created_at);
"""


@dataclass
class Signals:
    """Feedback that shapes the next recommendation."""
    hidden_ids: set[int]       # marked down or seen: never pick again
    liked: list[str]           # marked up: taste signal for the ranker
    disliked: list[str]        # marked down: taste signal for the ranker


class FeedbackStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _init(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    async def init(self) -> None:
        await asyncio.to_thread(self._init)

    def _record(self, session_id: str, anilist_id: int, verdict: Verdict, title: str,
                request_id: str | None, query: str | None, user_id: int | None) -> None:
        with self._connect() as db:
            if verdict == "none":  # undo
                db.execute("DELETE FROM feedback WHERE session_id = ? AND anilist_id = ?", (session_id, anilist_id))
                return
            db.execute(
                "INSERT INTO feedback (session_id, anilist_id, anilist_user_id, request_id, title, query, verdict, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(session_id, anilist_id) DO UPDATE SET "
                "verdict=excluded.verdict, created_at=excluded.created_at, "
                "anilist_user_id=COALESCE(excluded.anilist_user_id, feedback.anilist_user_id)",
                (session_id, anilist_id, user_id, request_id, title, query, verdict, time.time()),
            )

    async def record(self, session_id: str, anilist_id: int, verdict: Verdict, title: str,
                     request_id: str | None = None, query: str | None = None, user_id: int | None = None) -> None:
        await asyncio.to_thread(self._record, session_id, anilist_id, verdict, title, request_id, query, user_id)

    def _signals(self, session_id: str, user_id: int | None) -> Signals:
        with self._connect() as db:
            rows = db.execute(
                "SELECT anilist_id, title, verdict FROM feedback WHERE session_id = ? "
                "OR (anilist_user_id IS NOT NULL AND anilist_user_id = ?) ORDER BY created_at DESC",
                (session_id, user_id),
            ).fetchall()
        hidden = {i for i, _, v in rows if v in ("down", "seen")}
        liked = list(dict.fromkeys(t for _, t, v in rows if v == "up"))[:10]
        disliked = list(dict.fromkeys(t for _, t, v in rows if v == "down"))[:10]
        return Signals(hidden, liked, disliked)

    async def signals(self, session_id: str, user_id: int | None = None) -> Signals:
        return await asyncio.to_thread(self._signals, session_id, user_id)

    def _delete_before(self, cutoff: float) -> int:
        with self._connect() as db:
            return db.execute("DELETE FROM feedback WHERE created_at < ?", (cutoff,)).rowcount

    async def delete_before(self, cutoff: float) -> int:
        return await asyncio.to_thread(self._delete_before, cutoff)
