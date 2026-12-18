"""A small SQLite-backed cache for AniList responses.

AniList allows each client a fixed number of requests a minute (30 when it is
degraded), and every recommendation needs 3-4. Anime data barely changes, so
repeat lookups ("like Food Wars", the genre list, popular titles) are served
from here instead. Lives in the same SQLite file as sessions, so it survives
restarts. Keys are hashes: the raw query, which can contain user text, is never
stored.
"""
import asyncio
import hashlib
import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS response_cache (
    key TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cache_created ON response_cache(created_at);
"""


def cache_key(*parts: object) -> str:
    raw = json.dumps(parts, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


class ResponseCache:
    def __init__(self, path: Path, ttl_seconds: float):
        self.path = Path(path)
        self.ttl = ttl_seconds
        self.hits = 0
        self.misses = 0

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _init(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    async def init(self) -> None:
        await asyncio.to_thread(self._init)

    def _get(self, key: str) -> dict | None:
        with self._connect() as db:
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
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO response_cache (key, created_at, data) VALUES (?, ?, ?)",
                (key, time.time(), json.dumps(value, ensure_ascii=False)),
            )

    async def set(self, key: str, value: dict) -> None:
        await asyncio.to_thread(self._set, key, value)

    def _purge(self) -> int:
        with self._connect() as db:
            return db.execute("DELETE FROM response_cache WHERE created_at <= ?", (time.time() - self.ttl,)).rowcount

    async def purge_expired(self) -> int:
        return await asyncio.to_thread(self._purge)
