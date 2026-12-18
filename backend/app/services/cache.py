"""A small SQLite-backed cache for AniList responses.

AniList allows each client a fixed number of requests a minute (30 when it is
degraded), and every recommendation needs 3-4. Anime data barely changes, so
repeat lookups ("like Food Wars", the genre list, popular titles) are served
from here instead. Lives in the shared database with sessions, so it survives
restarts and every server instance uses it. Keys are hashes: the raw query, which can contain user text, is never
stored.
"""
import asyncio
import hashlib
import json
import time
from pathlib import Path

from app.db import Database, as_database

SCHEMA = """
CREATE TABLE IF NOT EXISTS response_cache (
    key TEXT PRIMARY KEY,
    created_at DOUBLE PRECISION NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cache_created ON response_cache(created_at);
"""


def cache_key(*parts: object) -> str:
    raw = json.dumps(parts, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


class ResponseCache:
    def __init__(self, db: "Database | Path | str", ttl_seconds: float):
        self.db = as_database(db)
        self.ttl = ttl_seconds
        self.hits = 0
        self.misses = 0


    def _init(self) -> None:
        self.db.script(SCHEMA)

    async def init(self) -> None:
        await asyncio.to_thread(self._init)

    def _get(self, key: str) -> dict | None:
        with self.db.connect() as db:
            row = db.execute(
                "SELECT data FROM response_cache WHERE key = ? AND created_at > ?", (key, time.time() - self.ttl)
            ).fetchone()
        return json.loads(row[0]) if row else None

    async def get(self, key: str) -> dict | None:
        value = await asyncio.to_thread(self._get, key)
        if value is None:
            self.misses += 1
        else:
            self.hits += 1
        return value

    def _set(self, key: str, value: dict) -> None:
        with self.db.connect() as db:
            db.execute(
                "INSERT INTO response_cache (key, created_at, data) VALUES (?, ?, ?) "
                "ON CONFLICT (key) DO UPDATE SET created_at = excluded.created_at, data = excluded.data",
                (key, time.time(), json.dumps(value, ensure_ascii=False)),
            )

    async def set(self, key: str, value: dict) -> None:
        await asyncio.to_thread(self._set, key, value)

    def _purge(self) -> int:
        with self.db.connect() as db:
            return db.execute("DELETE FROM response_cache WHERE created_at <= ?", (time.time() - self.ttl,)).rowcount

    async def purge_expired(self) -> int:
        return await asyncio.to_thread(self._purge)
