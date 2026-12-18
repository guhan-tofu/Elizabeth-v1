"""Protects the app and its bill before any LLM or AniList call is made.

- Rate limit per client IP: one user or bot cannot spend the OpenAI budget or
  burn through AniList's per-minute allowance.
- A cap on requests running at once: extra requests wait their turn briefly,
  then get a "busy" sign instead of all failing against AniList together.
- A daily token budget: once spent, requests are refused until midnight UTC.

All in memory, for a single server process. Several processes or servers
would need a shared store such as Redis.
"""
import asyncio
import datetime as dt
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import Request

from app.config import Settings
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


class Guards:
    def __init__(self, s: Settings, traces: TraceStore | None = None):
        self.s = s
        self.traces = traces
        self.limiter = RateLimiter([(s.rate_limit_per_minute, 60), (s.rate_limit_per_hour, 3600)])
        self.feedback_limiter = RateLimiter([(60, 60)])  # clicks are cheap, but not free
        self.slots = asyncio.Semaphore(s.max_concurrent_requests)
        self.active = 0  # requests running or waiting; counted synchronously, unlike the semaphore
        self._budget_checked_at = 0.0
        self._budget_used = 0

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
        wait = self.limiter.check(self.client_key(request))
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
