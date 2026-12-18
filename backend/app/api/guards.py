"""Protects the app and its bill before any LLM or AniList call is made.

- Rate limit per client IP: one user or bot cannot spend the OpenAI budget or
  burn through AniList's per-minute allowance.
- A cap on requests running at once: extra requests wait their turn briefly,
  then get a "busy" sign instead of all failing against AniList together.
- A daily token budget: once spent, requests are refused until midnight UTC.

Rate limits start in memory. With a shared database (Postgres on Vercel,
where every function instance has its own memory) `use_database` moves them
there, so all instances count the same hits. The concurrency cap stays per
instance: it protects that instance, not the whole service.
"""
import asyncio
import datetime as dt
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import Request

from app.config import Settings
from app.db import Database
from app.tracing import TraceStore


class Refused(Exception):
    """A request turned away before work started. `message` is shown on the sign."""

    def __init__(self, status: int, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.retry_after = retry_after


class RateLimiter:
    """Sliding-window limits per key, e.g. 8 a minute and 60 an hour."""

    def __init__(self, limits: list[tuple[int, float]], clock: Callable[[], float] = time.monotonic):
        self.limits = [(n, w) for n, w in limits if n > 0]
        self.clock = clock
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> int | None:
        """Records a hit and returns None, or returns seconds to wait if over a limit."""
        if not self.limits:
            return None
        now = self.clock()
        hits = self.hits[key]
        longest = max(w for _, w in self.limits)
        while hits and hits[0] <= now - longest:
            hits.popleft()
        for n, window in self.limits:
            recent = [t for t in hits if t > now - window]
            if len(recent) >= n:
                return max(1, int(recent[0] + window - now) + 1)
        hits.append(now)
        if len(self.hits) > 10_000:  # forget idle clients so memory stays bounded
            for k in [k for k, v in self.hits.items() if not v or v[-1] <= now - longest]:
                del self.hits[k]
        return None


class DbRateLimiter:
    """The same sliding windows, counted in the shared database. A check is a
    read and a write, not atomic: two instances can both let a request through
    at the edge of a limit. Fine for abuse protection; not a billing meter."""

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS rate_hits (
        scope TEXT NOT NULL,
        client TEXT NOT NULL,
        at DOUBLE PRECISION NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_rate_hits ON rate_hits(scope, client, at)
    """

    def __init__(self, db: Database, scope: str, limits: list[tuple[int, float]], clock=time.time):
        self.db = db
        self.scope = scope
        self.limits = [(n, w) for n, w in limits if n > 0]
        self.clock = clock

    def init(self) -> None:
        self.db.script(self.SCHEMA)

    def _check(self, key: str) -> int | None:
        if not self.limits:
            return None
        now = self.clock()
        longest = max(w for _, w in self.limits)
        with self.db.connect() as db:
            times = [t for (t,) in db.execute(
                "SELECT at FROM rate_hits WHERE scope = ? AND client = ? AND at > ? ORDER BY at",
                (self.scope, key, now - longest)).fetchall()]
            for n, window in self.limits:
                recent = [t for t in times if t > now - window]
                if len(recent) >= n:
                    return max(1, int(recent[0] + window - now) + 1)
            db.execute("INSERT INTO rate_hits (scope, client, at) VALUES (?, ?, ?)", (self.scope, key, now))
        return None

    async def check(self, key: str) -> int | None:
        return await asyncio.to_thread(self._check, key)

    def _purge(self, before: float) -> int:
        with self.db.connect() as db:
            return db.execute("DELETE FROM rate_hits WHERE at < ?", (before,)).rowcount


class Guards:
    def __init__(self, s: Settings, traces: TraceStore | None = None):
        self.s = s
        self.traces = traces
        self.limiter = RateLimiter([(s.rate_limit_per_minute, 60), (s.rate_limit_per_hour, 3600)])
        self.feedback_limiter = RateLimiter([(60, 60)])  # clicks are cheap, but not free
        self.slots = asyncio.Semaphore(s.max_concurrent_requests)
        self.active = 0  # requests running or waiting; counted synchronously, unlike the semaphore
        self._budget_checked_at = 0.0
        self.shared: list[DbRateLimiter] = []
        self._budget_used = 0

    async def use_database(self, db: Database) -> None:
        """Count rate limits in the shared database (needed when several instances run)."""
        self.limiter = DbRateLimiter(db, "recommend", self.limiter.limits)
        self.feedback_limiter = DbRateLimiter(db, "feedback", self.feedback_limiter.limits)
        self.shared = [self.limiter, self.feedback_limiter]
        await asyncio.to_thread(self.limiter.init)

    async def purge_rate_hits(self) -> int:
        """Hits older than an hour no longer count towards any limit."""
        if not self.shared:
            return 0
        return await asyncio.to_thread(self.shared[0]._purge, time.time() - 3600)

    async def check_rate(self, limiter, request: Request) -> int | None:
        result = limiter.check(self.client_key(request))
        return await result if asyncio.iscoroutine(result) else result

    def client_key(self, request: Request) -> str:
        if self.s.trust_forwarded_for:
            forwarded = request.headers.get("x-forwarded-for", "")
            if forwarded:
                return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def tokens_used_today(self) -> int:
        """Re-read from the traces at most every 30 s; the budget is a guardrail, not an invoice."""
        if self.traces is None:
            return 0
        now = time.monotonic()
        if now - self._budget_checked_at > 30:
            midnight = dt.datetime.now(dt.UTC).replace(hour=0, minute=0, second=0, microsecond=0)
            self._budget_used = await self.traces.tokens_since(midnight.timestamp())
            self._budget_checked_at = now
        return self._budget_used

    async def admit(self, request: Request) -> None:
        """Raises Refused if this request may not start."""
        wait = await self.check_rate(self.limiter, request)
        if wait is not None:
            raise Refused(429, "Too many messages. Give me a minute.", retry_after=wait)
        budget = self.s.daily_token_budget
        if budget and await self.tokens_used_today() >= budget:
            raise Refused(503, "I've used up today's thinking. Come back tomorrow.")

    @asynccontextmanager
    async def slot(self, emit: Callable[[str], Awaitable[None]] | None = None):
        """Wait for one of the concurrent slots, telling the user if they have to queue."""
        self.active += 1
        try:
            if self.active > self.s.max_concurrent_requests and emit:
                await emit("Lots of people asking. Waiting my turn…")
            try:
                await asyncio.wait_for(self.slots.acquire(), timeout=self.s.queue_wait_seconds)
            except TimeoutError:
                raise Refused(503, "I'm swamped right now. Try again in a minute.") from None
            try:
                yield
            finally:
                self.slots.release()
        finally:
            self.active -= 1
