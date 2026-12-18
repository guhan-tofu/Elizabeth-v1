"""Per-session conversation memory in SQLite.

Each browser tab sends a session_id; turns are stored so follow-ups ("shorter
ones", "more like the second one") have context, and so already-shown titles
are not recommended again. Uses app.db (SQLite locally, Postgres in production) in a worker thread.
"""
import asyncio
import json
import time
from dataclasses import dataclass
from pathlib import Path

from app.db import Database, as_database

SCHEMA = """
CREATE TABLE IF NOT EXISTS turns (
    id {serial_pk},
    session_id TEXT NOT NULL,
    created_at DOUBLE PRECISION NOT NULL,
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
    def __init__(self, db: "Database | Path | str"):
        self.db = as_database(db)


    def _init(self) -> None:
        self.db.script(SCHEMA.replace("{serial_pk}", self.db.serial_pk))

    async def init(self) -> None:
        await asyncio.to_thread(self._init)

    def _history(self, session_id: str, limit: int) -> list[Turn]:
        with self.db.connect() as db:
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
        with self.db.connect() as db:
            rows = db.execute("SELECT recommended FROM turns WHERE session_id = ?", (session_id,)).fetchall()
        return {item["id"] for (rec,) in rows for item in json.loads(rec)}

    async def shown_ids(self, session_id: str) -> set[int]:
        return await asyncio.to_thread(self._shown_ids, session_id)

    def _add(self, session_id: str, user: str, reply: str, recommended: list[dict], intent: dict | None) -> None:
        with self.db.connect() as db:
            db.execute(
                "INSERT INTO turns (session_id, created_at, user_message, reply_message, recommended, intent) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (session_id, time.time(), user, reply, json.dumps(recommended), json.dumps(intent) if intent else None),
            )

    async def add_turn(self, session_id: str, user: str, reply: str, recommended: list[dict], intent: dict | None) -> None:
        await asyncio.to_thread(self._add, session_id, user, reply, recommended, intent)

    def _delete_before(self, cutoff: float) -> int:
        with self.db.connect() as db:
            return db.execute("DELETE FROM turns WHERE created_at < ?", (cutoff,)).rowcount

    async def delete_before(self, cutoff: float) -> int:
        return await asyncio.to_thread(self._delete_before, cutoff)
