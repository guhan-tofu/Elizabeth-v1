"""Per-session conversation memory in SQLite.

Each browser tab sends a session_id; turns are stored so follow-ups ("shorter
ones", "more like the second one") have context, and so already-shown titles
are not recommended again. Uses sqlite3 in a worker thread to keep it simple.
"""
import asyncio
import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    created_at REAL NOT NULL,
    user_message TEXT NOT NULL,
    reply_message TEXT NOT NULL,
    recommended TEXT NOT NULL,   -- JSON [{"id":..,"title":..}]
    intent TEXT                  -- JSON Intent or NULL
);
CREATE INDEX IF NOT EXISTS idx_turns_session ON turns(session_id, id);
"""


@dataclass
class Turn:
    user_message: str
    reply_message: str
    recommended: list[dict]
    intent: dict | None


class SessionStore:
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

    def _history(self, session_id: str, limit: int) -> list[Turn]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT user_message, reply_message, recommended, intent FROM turns "
                "WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (session_id, limit),
            ).fetchall()
        return [
            Turn(u, r, json.loads(rec), json.loads(i) if i else None) for u, r, rec, i in reversed(rows)
        ]

    async def history(self, session_id: str, limit: int = 3) -> list[Turn]:
        return await asyncio.to_thread(self._history, session_id, limit)

    def _shown_ids(self, session_id: str) -> set[int]:
        with self._connect() as db:
            rows = db.execute("SELECT recommended FROM turns WHERE session_id = ?", (session_id,)).fetchall()
        return {item["id"] for (rec,) in rows for item in json.loads(rec)}

    async def shown_ids(self, session_id: str) -> set[int]:
        return await asyncio.to_thread(self._shown_ids, session_id)

    def _add(self, session_id: str, user: str, reply: str, recommended: list[dict], intent: dict | None) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO turns (session_id, created_at, user_message, reply_message, recommended, intent) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (session_id, time.time(), user, reply, json.dumps(recommended), json.dumps(intent) if intent else None),
            )

    async def add_turn(self, session_id: str, user: str, reply: str, recommended: list[dict], intent: dict | None) -> None:
        await asyncio.to_thread(self._add, session_id, user, reply, recommended, intent)

    def _delete_before(self, cutoff: float) -> int:
        with self._connect() as db:
            return db.execute("DELETE FROM turns WHERE created_at < ?", (cutoff,)).rowcount

    async def delete_before(self, cutoff: float) -> int:
        return await asyncio.to_thread(self._delete_before, cutoff)
