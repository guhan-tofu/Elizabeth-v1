"""Per-request traces: what every pipeline stage saw and decided.

A trace answers "why did it recommend that?" after the fact: the interpreted
intent, every candidate and which source found it, what the filter dropped and
why, the ranker's raw picks, and token use per LLM call. Traces are stored in
the same SQLite file as sessions, keyed by request_id, and the eval runner
reads them directly.
"""
import asyncio
import json
import time
import uuid
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from pathlib import Path

from app.db import Database, as_database

SCHEMA = """
CREATE TABLE IF NOT EXISTS traces (
    request_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    created_at DOUBLE PRECISION NOT NULL,
    query TEXT NOT NULL,
    mode TEXT,
    ok INTEGER NOT NULL,
    error TEXT,
    total_ms INTEGER,
    input_tokens INTEGER,
    output_tokens INTEGER,
    trace TEXT NOT NULL          -- JSON of Trace
);
CREATE INDEX IF NOT EXISTS idx_traces_session ON traces(session_id, created_at);
CREATE INDEX IF NOT EXISTS idx_traces_created ON traces(created_at);
"""


@dataclass
class Trace:
    session_id: str
    query: str
    request_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    started_at: float = field(default_factory=time.time)
    mode: str | None = None
    stages: dict = field(default_factory=dict)
    llm_calls: list[dict] = field(default_factory=list)
    timings_ms: dict = field(default_factory=dict)
    error: str | None = None
    current_stage: str = "start"

    def record(self, stage: str, **data) -> None:
        self.stages.setdefault(stage, {}).update(data)

    def add_llm_call(self, model: str, ms: int, input_tokens: int | None, output_tokens: int | None) -> None:
        self.llm_calls.append({
            "stage": self.current_stage, "model": model, "ms": ms,
            "input_tokens": input_tokens, "output_tokens": output_tokens,
        })

    @property
    def tokens(self) -> tuple[int, int]:
        return (
            sum(c["input_tokens"] or 0 for c in self.llm_calls),
            sum(c["output_tokens"] or 0 for c in self.llm_calls),
        )

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("current_stage")
        return d


# The trace for the request being handled, so low-level code (the LLM wrapper)
# can attach token usage without every function passing it along.
current_trace: ContextVar[Trace | None] = ContextVar("current_trace", default=None)


def compact(c) -> dict:
    """A candidate as it appears in a trace: enough to debug, small enough to store."""
    return {"id": c.id, "title": c.title, "sources": c.sources}


class TraceStore:
    def __init__(self, db: "Database | Path | str"):
        self.db = as_database(db)

    def _init(self) -> None:
        self.db.script(SCHEMA)

    async def init(self) -> None:
        await asyncio.to_thread(self._init)

    def _save(self, t: Trace) -> None:
        total = t.timings_ms.get("total")
        tin, tout = t.tokens
        with self.db.connect() as db:
            db.execute(
                "INSERT INTO traces (request_id, session_id, created_at, query, mode, ok, error, "
                "total_ms, input_tokens, output_tokens, trace) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (request_id) DO UPDATE SET mode = excluded.mode, ok = excluded.ok, "
                "error = excluded.error, total_ms = excluded.total_ms, input_tokens = excluded.input_tokens, "
                "output_tokens = excluded.output_tokens, trace = excluded.trace",
                (t.request_id, t.session_id, t.started_at, t.query, t.mode, int(t.error is None), t.error,
                 total, tin, tout, json.dumps(t.to_dict(), ensure_ascii=False)),
            )

    async def save(self, t: Trace) -> None:
        await asyncio.to_thread(self._save, t)

    def _get(self, request_id: str) -> dict | None:
        with self.db.connect() as db:
            row = db.execute("SELECT trace FROM traces WHERE request_id = ?", (request_id,)).fetchone()
        return json.loads(row[0]) if row else None

    async def get(self, request_id: str) -> dict | None:
        return await asyncio.to_thread(self._get, request_id)

    def _tokens_since(self, since: float) -> int:
        with self.db.connect() as db:
            (total,) = db.execute(
                "SELECT COALESCE(SUM(COALESCE(input_tokens, 0) + COALESCE(output_tokens, 0)), 0) "
                "FROM traces WHERE created_at >= ?", (since,)
            ).fetchone()
        return int(total)

    async def tokens_since(self, since: float) -> int:
        """Tokens used by all requests since a Unix time (for the daily budget)."""
        return await asyncio.to_thread(self._tokens_since, since)

    def _delete_before(self, cutoff: float) -> int:
        with self.db.connect() as db:
            return db.execute("DELETE FROM traces WHERE created_at < ?", (cutoff,)).rowcount

    async def delete_before(self, cutoff: float) -> int:
        return await asyncio.to_thread(self._delete_before, cutoff)
