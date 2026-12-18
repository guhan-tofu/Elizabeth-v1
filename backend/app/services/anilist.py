"""Async AniList GraphQL client.

Batches lookups into single requests with GraphQL aliases (AniList rate-limits
per request, ~90/min), retries on 429/5xx, and returns typed Candidates.
"""
import asyncio
import json
import logging
from collections import deque
from pathlib import Path

import httpx

from app.models import Candidate, Constraints
from app.services.cache import ResponseCache, cache_key
from app.text import strip_html

log = logging.getLogger(__name__)

MEDIA_FIELDS = """
  id
  title { english romaji }
  format episodes genres
  tags { name rank isMediaSpoiler }
  averageScore popularity
  description(asHtml: false)
  coverImage { large }
  siteUrl isAdult
  startDate { year month }
  relations { edges { relationType node { type format startDate { year month } } } }
"""

ALLOWED_FORMATS = ["TV", "TV_SHORT", "MOVIE", "ONA", "OVA", "SPECIAL"]
SERIES_FORMATS = {"TV", "TV_SHORT", "ONA"}

FALLBACK_GENRES = [
    "Action", "Adventure", "Comedy", "Drama", "Ecchi", "Fantasy", "Horror",
    "Mahou Shoujo", "Mecha", "Music", "Mystery", "Psychological", "Romance",
    "Sci-Fi", "Slice of Life", "Sports", "Supernatural", "Thriller",
]


class AniListError(Exception):
    pass


class AniListAuthError(AniListError):
    """AniList rejected a user's token (revoked or expired): they need to sign in again."""


class Throttle:
    """Paces requests to AniList instead of bursting into its rate limit.

    At most `per_minute` requests start in any 60 s window; callers beyond that
    wait their turn. A 429 pauses everyone until AniList's Retry-After has
    passed, since the limit is per client (this server), not per user.
    """

    def __init__(self, per_minute: int, clock=None, sleep=None):
        self.per_minute = per_minute
        self.clock = clock or (lambda: asyncio.get_running_loop().time())
        self.sleep = sleep or asyncio.sleep
        self.sent: deque[float] = deque()
        self.blocked_until = 0.0
        self.lock = asyncio.Lock()

    async def wait(self) -> None:
        if self.per_minute <= 0:
            return
        async with self.lock:  # one waiter at a time keeps the order fair
            while True:
                now = self.clock()
                while self.sent and self.sent[0] <= now - 60:
                    self.sent.popleft()
                delay = max(self.blocked_until - now, 0)
                if len(self.sent) >= self.per_minute:
                    delay = max(delay, self.sent[0] + 60 - now)
                if delay <= 0:
                    self.sent.append(now)
                    return
                await self.sleep(delay)

    def pause(self, seconds: float) -> None:
        self.blocked_until = max(self.blocked_until, self.clock() + seconds)


def _date_key(d: dict | None) -> int | None:
    if not d or not d.get("year"):
        return None
    return d["year"] * 100 + (d.get("month") or 0)


def is_sequel(media: dict) -> bool:
    """True if this is a follow-up entry rather than a starting point.

    - PARENT anime: side stories and franchise movies (e.g. K-ON! The Movie).
    - PREQUEL anime that started earlier or the same month (e.g. Gintama:
      THE VERY FINAL). A PREQUEL relation alone is not enough: Jujutsu Kaisen
      lists the later-released JJK 0 movie as its prequel.
    - A series (TV/ONA) only counts as a sequel of another series: Toriko's TV
      run lists a short 3D tie-in movie released a month earlier as its prequel.
    """
    own = _date_key(media.get("startDate"))
    is_series = media.get("format") in SERIES_FORMATS
    for edge in (media.get("relations") or {}).get("edges") or []:
        node = edge.get("node") or {}
        if node.get("type") != "ANIME":
            continue
        if edge.get("relationType") == "PARENT":
            return True
        if edge.get("relationType") != "PREQUEL":
            continue
        if is_series and node.get("format") and node.get("format") not in SERIES_FORMATS:
            continue
        pre = _date_key(node.get("startDate"))
        if own is None or pre is None or pre <= own:
            return True
    return False


def to_candidate(media: dict, source: str) -> Candidate:
    title = media.get("title") or {}
    tags = [
        t["name"]
        for t in sorted(media.get("tags") or [], key=lambda t: -(t.get("rank") or 0))
        if not t.get("isMediaSpoiler")
    ][:8]
    return Candidate(
        id=media["id"],
        title=title.get("english") or title.get("romaji") or "Unknown title",
        format=media.get("format"),
        episodes=media.get("episodes"),
        genres=media.get("genres") or [],
        tags=tags,
        average_score=media.get("averageScore"),
        popularity=media.get("popularity"),
        year=(media.get("startDate") or {}).get("year"),
        description=strip_html(media.get("description"), max_len=600),
        cover_image=(media.get("coverImage") or {}).get("large"),
        site_url=media.get("siteUrl"),
        is_adult=bool(media.get("isAdult")),
        is_sequel=is_sequel(media),
        sources=[source],
    )


def _gql_str(value: str) -> str:
    """Safely embed a user/LLM string as a GraphQL string literal."""
    return json.dumps(value)


class AniListClient:
    def __init__(
        self, http: httpx.AsyncClient, url: str, tags_path: Path | None = None,
        retries: int = 2, max_wait_seconds: float = 10.0, cache: ResponseCache | None = None,
        requests_per_minute: int = 0,
    ):
        self.http = http
        self.throttle = Throttle(requests_per_minute)
        self.cache = cache
        self._inflight: dict[str, asyncio.Future] = {}
        self.url = url
        self.retries = retries
        self.max_wait_seconds = max_wait_seconds
        self.tags: list[str] = []
        self.genres: list[str] = list(FALLBACK_GENRES)
        if tags_path:
            data = json.loads(Path(tags_path).read_text())
            self.tags = [
                t["name"] for t in data["data"]["MediaTagCollection"] if not t.get("isAdult", False)
            ]

    async def load_genres(self) -> None:
        try:
            data = await self.query("query { GenreCollection }")
            self.genres = [g for g in data["GenreCollection"] if g != "Hentai"]
        except Exception as e:  # noqa: BLE001 - fallback list is fine
            log.warning("Could not load AniList genres, using fallback list: %s", e)

    async def query(
        self, query: str, variables: dict | None = None, retries: int | None = None, use_cache: bool = True,
    ) -> dict:
        """Cached, de-duplicated AniList query. Identical queries already in flight
        share one HTTP request, so a burst of users asking the same thing costs
        AniList one request, not one each."""
        if not use_cache or self.cache is None:
            data, _ = await self._fetch(query, variables, retries)
            return data
        key = cache_key(self.url, query, variables or {})
        cached = await self.cache.get(key)
        if cached is not None:
            return cached
        if key in self._inflight:
            return await asyncio.shield(self._inflight[key])
        future = asyncio.get_running_loop().create_future()
        self._inflight[key] = future
        try:
            data, complete = await self._fetch(query, variables, retries)
            if complete:  # never cache a partial answer
                await self.cache.set(key, data)
            future.set_result(data)
            return data
        except BaseException as e:
            future.set_exception(e)
            future.exception()  # mark retrieved, so a failure with no waiters is not logged as unhandled
            raise
        finally:
            del self._inflight[key]

    async def _fetch(
        self, query: str, variables: dict | None, retries: int | None, token: str | None = None,
    ) -> tuple[dict, bool]:
        """One AniList request with retries. Returns (data, complete). With a
        user's `token`, the request is made as that user (never cached)."""
        headers = {"Authorization": f"Bearer {token}"} if token else None
        retries = self.retries if retries is None else retries
        for attempt in range(retries + 1):
            await self.throttle.wait()
            try:
                resp = await self.http.post(
                    self.url, json={"query": query, "variables": variables or {}}, headers=headers,
                )
            except httpx.TransportError as e:
                if attempt == retries:
                    raise AniListError(f"AniList unreachable: {e}") from e
                await asyncio.sleep(1 + attempt)
                continue
            if token and resp.status_code in (400, 401):
                raise AniListAuthError(f"AniList rejected the user's token ({resp.status_code})")
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt == retries:
                    raise AniListError(f"AniList returned {resp.status_code}")
                wait = float(resp.headers.get("Retry-After", 1 + attempt))
                if resp.status_code == 429:
                    self.throttle.pause(wait)  # everyone waits, not just this request
                    if wait > self.max_wait_seconds:
                        raise AniListError(f"AniList rate limit: retry after {wait:.0f}s")
                else:
                    await asyncio.sleep(min(wait, self.max_wait_seconds))
                continue
            body = resp.json()
            if body.get("data") is None:
                raise AniListError(f"AniList error: {body.get('errors')}")
            if body.get("errors"):
                log.warning("AniList partial errors: %s", body["errors"])
            return body["data"], not body.get("errors")
        raise AniListError("unreachable")

    async def _per_title(self, kind: str, titles: list[str], fields: str) -> list[dict | None]:
        """Look up each title's AniList entry, caching per title rather than per
        batch: the LLM suggests a different mix of titles every time, so a batch
        rarely repeats, but popular titles ("Cowboy Bebop") repeat constantly.
        Uncached titles still go to AniList together in one aliased request."""
        keys = [cache_key(self.url, kind, t.casefold()) for t in titles]
        found: list[dict | None] = [None] * len(titles)
        missing = list(range(len(titles)))
        if self.cache is not None:
            cached = await asyncio.gather(*(self.cache.get(k) for k in keys))
            missing = [i for i, c in enumerate(cached) if c is None]
            for i, c in enumerate(cached):
                if c is not None:
                    found[i] = c.get("media")
        if missing:
            parts = [
                f"t{i}: Page(perPage: 1) {{ media(search: {_gql_str(titles[i])}, type: ANIME, "
                f"sort: SEARCH_MATCH) {{ {fields} }} }}"
                for i in missing
            ]
            data = await self.query("query {" + "\n".join(parts) + "}", use_cache=False)
            for i in missing:
                media = ((data.get(f"t{i}") or {}).get("media") or [None])[0]
                found[i] = media
                if self.cache is not None and f"t{i}" in data:  # cache "not found" too, but not a failed alias
                    await self.cache.set(keys[i], {"media": media})
        return found

    async def resolve_titles(self, titles: list[str], source: str) -> list[Candidate]:
        """Map free-text titles to real AniList entries (one request for all uncached)."""
        titles = [t for t in dict.fromkeys(t.strip() for t in titles) if t][:12]
        if not titles:
            return []
        return [to_candidate(m, source) for m in await self._per_title("title", titles, MEDIA_FIELDS) if m]

    async def similar_to(self, titles: list[str]) -> tuple[list[Candidate], list[Candidate]]:
        """Resolve reference titles and fetch AniList's community recommendations for each.

        Returns (reference_entries, recommended_candidates).
        """
        titles = [t for t in dict.fromkeys(t.strip() for t in titles) if t][:5]
        if not titles:
            return [], []
        fields = f"""{MEDIA_FIELDS}
                recommendations(perPage: 15, sort: [RATING_DESC]) {{
                  nodes {{ rating mediaRecommendation {{ {MEDIA_FIELDS} }} }}
                }}"""
        refs, recs = [], []
        for ref in await self._per_title("similar", titles, fields):
            if not ref:
                continue
            refs.append(to_candidate(ref, "reference"))
            ref_title = refs[-1].title
            for node in (ref.get("recommendations") or {}).get("nodes") or []:
                rec = node.get("mediaRecommendation")
                if rec and (node.get("rating") or 0) > 0:
                    recs.append(to_candidate(rec, f"similar to {ref_title}"))
        return refs, recs

    async def search(self, genres: list[str], tags: list[str], c: Constraints) -> list[Candidate]:
        """Filtered discovery search. AniList's genre_in/tag_in require ALL values,
        so we run a strict and a relaxed variant in one aliased request. With no
        genres or tags but real constraints ("a movie", "100+ episodes"), it
        searches on the constraints alone so broad requests still get candidates."""
        has_constraints = bool(c.formats or c.max_episodes or c.min_episodes or c.year_from or c.year_to)
        if not genres and not tags and not has_constraints:
            return []
        filters = ["type: ANIME", "isAdult: false"]
        if c.max_episodes:
            filters.append(f"episodes_lesser: {c.max_episodes + 1}")
        if c.min_episodes:
            filters.append(f"episodes_greater: {c.min_episodes - 1}")
        if c.year_from:
            filters.append(f"startDate_greater: {c.year_from * 10000}")
        if c.year_to:
            filters.append(f"startDate_lesser: {(c.year_to + 1) * 10000}")
        formats = [f for f in c.formats if f in ALLOWED_FORMATS] or ["TV", "MOVIE", "ONA", "OVA"]
        filters.append(f"format_in: [{', '.join(formats)}]")
        base = ", ".join(filters)

        variants: dict[str, str] = {}
        g = f"genre_in: {json.dumps(genres)}" if genres else ""
        if genres and tags:
            variants["strict"] = f"{g}, tag_in: {json.dumps(tags[:2])}"
            variants["genres"] = g
            variants["tags"] = f"tag_in: {json.dumps(tags[:1])}"
        elif genres:
            variants["genres"] = g
        elif not tags:
            variants["constraints"] = ""
        else:
            variants["strict"] = f"tag_in: {json.dumps(tags[:2])}"
            variants["tags"] = f"tag_in: {json.dumps(tags[:1])}"

        parts = [
            f"{name}: Page(perPage: 15) {{ media({', '.join(x for x in (base, extra) if x)}, "
            f"sort: [SCORE_DESC, POPULARITY_DESC], popularity_greater: 5000) {{ {MEDIA_FIELDS} }} }}"
            for name, extra in variants.items()
        ]
        data = await self.query("query {" + "\n".join(parts) + "}")
        out = []
        for name in variants:
            for media in (data.get(name) or {}).get("media") or []:
                out.append(to_candidate(media, f"search:{name}"))
        return out

    # ---------- signed-in user (private data: never goes through the shared cache) ----------

    async def viewer(self, token: str) -> dict:
        """The AniList account a token belongs to: {id, name, avatar}."""
        data, _ = await self._fetch("query { Viewer { id name avatar { medium } } }", None, None, token=token)
        v = data.get("Viewer") or {}
        if not v.get("id"):
            raise AniListAuthError("AniList returned no Viewer for this token")
        return {"id": v["id"], "name": v.get("name") or "you", "avatar": (v.get("avatar") or {}).get("medium")}

    async def user_list(self, token: str, user_id: int) -> dict:
        """The user's whole anime list, with scores out of 100."""
        query = """query ($id: Int) { MediaListCollection(userId: $id, type: ANIME) { lists { entries {
            mediaId status score(format: POINT_100) media { title { english romaji } } } } } }"""
        data, _ = await self._fetch(query, {"id": user_id}, None, token=token)
        return data.get("MediaListCollection") or {}
