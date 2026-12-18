"""The recommendation pipeline.

    ① understand (LLM → Intent)
    ② retrieve   (code, parallel: AniList similar / search / LLM suggestions / web)
    ③ filter     (code: constraints, exclusions, sequels, already shown)
    ④ rank       (LLM → picks, may only reference candidate IDs)
    ⑤ validate   (code: IDs must be in the candidate set; invented IDs or no picks → retry once)

Only ① and ④ are LLM calls (plus a small title-extraction call when web search
runs), so cost and latency are predictable, and every stage can be evaluated
on its own.
"""
import asyncio
import datetime as dt
import functools
import json
import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from app.accounts import Profile
from app.agents.qa import QAAgent
from app.config import Settings
from app.feedback import FeedbackStore, Signals
from app.models import (
    Candidate, ExtractedTitles, Intent, Recommendation, RankResult, Reply,
)
from app.pipeline.tags import match_names
from app.services.anilist import AniListClient
from app.services.llm import LLM
from app.services.websearch import WebSearch
from app.sessions import SessionStore, Turn
from app.tracing import Trace, TraceStore, compact, current_trace

log = logging.getLogger(__name__)

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
Emit = Callable[[str], Awaitable[None]]


async def _noop(_: str) -> None:
    return None


@functools.cache
def _prompt(name: str) -> str:
    # Read once per process, so editing a prompt can't change a run (or an eval) halfway through.
    return (PROMPTS / f"{name}.md").read_text()


class RetrievalFailed(Exception):
    """Every candidate source failed (e.g. AniList is down)."""


def history_text(turns: list[Turn]) -> str:
    lines = []
    for t in turns:
        lines.append(f"User: {t.user_message}")
        shown = ", ".join(f"{i + 1}. {r['title']}" for i, r in enumerate(t.recommended))
        lines.append(f"Elizabeth: {t.reply_message}" + (f" [recommended: {shown}]" if shown else ""))
    return "\n".join(lines)


# ---------- ③ filter (pure function, unit-tested) ----------

def source_family(source: str) -> str:
    """The independent source a candidate came from. The search retriever runs
    several variants ("search:strict", "search:genres", ...) and "similar" runs
    once per reference title; each still counts as one source."""
    if source.startswith("search:"):
        return "search"
    if source.startswith("similar to"):
        return "similar"
    return source


def filter_candidates(
    candidates: list[Candidate],
    intent: Intent,
    exclude_ids: set[int],
    excluded_genres: list[str],
    max_candidates: int,
    dropped: dict[int, str] | None = None,
    personal_exclude: dict[int, str] | None = None,
) -> list[Candidate]:
    """Keep candidates that satisfy the request. If `dropped` is given, it is
    filled with {id: reason} for every candidate removed (used by traces)."""
    c = intent.constraints
    dropped = {} if dropped is None else dropped
    merged: dict[int, Candidate] = {}
    for cand in candidates:
        if cand.id in merged:
            merged[cand.id].sources = list(dict.fromkeys(merged[cand.id].sources + cand.sources))
        else:
            merged[cand.id] = cand.model_copy(deep=True)

    def reason(cand: Candidate) -> str | None:
        if cand.id in exclude_ids:
            return "already shown or a reference title"
        if personal_exclude and cand.id in personal_exclude:
            return personal_exclude[cand.id]
        if cand.is_adult:
            return "adult"
        if cand.is_sequel:
            return "sequel"
        if cand.format in {"MUSIC", "MANGA", "NOVEL", "ONE_SHOT"}:
            return f"format {cand.format}"
        if c.formats and cand.format not in c.formats:
            return f"format {cand.format} not requested"
        if not c.formats and cand.format == "SPECIAL":
            return "special"
        # Asking about episode counts means "a series": a 1-episode movie is not a match.
        if not c.formats and (c.max_episodes or c.min_episodes) and cand.format == "MOVIE":
            return "movie, but episodes were specified"
        if any(g in cand.genres for g in excluded_genres):
            return "excluded genre"
        if c.max_episodes and (cand.episodes is None or cand.episodes > c.max_episodes):
            return "too many episodes"
        if c.min_episodes and cand.episodes is not None and cand.episodes < c.min_episodes:
            return "too few episodes"
        if c.year_from and (cand.year is None or cand.year < c.year_from):
            return "too old"
        if c.year_to and (cand.year is None or cand.year > c.year_to):
            return "too new"
        return None

    kept = []
    for cand in merged.values():
        why = reason(cand)
        if why:
            dropped[cand.id] = why
        else:
            kept.append(cand)

    # Titles found by several independent sources first, then popularity.
    kept.sort(key=lambda x: (len({source_family(s) for s in x.sources}), x.popularity or 0), reverse=True)
    for cand in kept[max_candidates:]:
        dropped[cand.id] = "cut by pool size"
    return kept[:max_candidates]


def resolve_exclusions(wanted: list[str], excluded: list[str]) -> list[str]:
    """A genre the user asked for is never also excluded. For "sports but not
    volleyball" the model sometimes excludes Sports itself (volleyball is not a
    genre), which used to filter out every candidate."""
    return [g for g in excluded if g not in wanted]


def rank_retry_reason(cleaned: RankResult, invalid: list[int], pool: list[Candidate]) -> str | None:
    """Why the ranker gets one more try, or None. An empty sign is the worst
    outcome: if the pool has candidates (all already filtered for the user's
    hard constraints), an answer with no picks is retried like invented IDs."""
    if invalid:
        return "invalid ids"
    if not cleaned.picks and pool:
        return "no picks"
    return None


# ---------- ⑤ validate (pure function, unit-tested) ----------

def validate_picks(result: RankResult, candidate_ids: set[int], limit: int = 3) -> tuple[RankResult, list[int]]:
    """Drop picks that reference unknown IDs or repeat; clamp scores.

    Returns the cleaned result and the list of invalid IDs (for a retry)."""
    seen, picks, invalid = set(), [], []
    for p in result.picks:
        if p.anilist_id not in candidate_ids:
            invalid.append(p.anilist_id)
            continue
        if p.anilist_id in seen:
            continue
        seen.add(p.anilist_id)
        picks.append(p.model_copy(update={"score": max(1, min(10, p.score))}))
    return RankResult(message=result.message, picks=picks[:limit]), invalid


def taste_text(profile: Profile | None, signals: Signals) -> str:
    """What the LLM steps are told about this user, from their AniList list and
    their thumbs up/down. Titles only: no names, no account details."""
    lines = []
    if profile and profile.favourites:
        lines.append("Favourites on their AniList (scored highly): " + "; ".join(profile.favourites))
    if signals.liked:
        lines.append("Liked earlier picks: " + "; ".join(signals.liked))
    dislikes = list(dict.fromkeys((profile.disliked if profile else []) + signals.disliked))[:10]
    if dislikes:
        lines.append("Dropped, scored low or disliked: " + "; ".join(dislikes))
    return "\n".join(lines)


def candidate_line(c: Candidate) -> str:
    return json.dumps({
        "id": c.id, "title": c.title, "year": c.year, "format": c.format, "episodes": c.episodes,
        "genres": c.genres, "tags": c.tags[:6], "avg_score": c.average_score,
        "popularity": c.popularity, "found_via": c.sources, "synopsis": c.description[:280],
    }, ensure_ascii=False)


class Pipeline:
    def __init__(
        self,
        settings: Settings,
        anilist: AniListClient,
        web: WebSearch,
        llm: LLM,
        sessions: SessionStore,
        qa: QAAgent,
        traces: TraceStore | None = None,
        feedback: FeedbackStore | None = None,
    ):
        self.s = settings
        self.anilist = anilist
        self.web = web
        self.llm = llm
        self.sessions = sessions
        self.qa = qa
        self.traces = traces
        self.feedback = feedback

    # ---------- entry point ----------

    async def handle(
        self, query: str, session_id: str, emit: Emit = _noop, trace: Trace | None = None,
        profile: Profile | None = None, user_id: int | None = None,
    ) -> Reply:
        """Answer one message. Every call produces a trace, saved even on failure."""
        trace = trace or Trace(session_id=session_id, query=query)
        token = current_trace.set(trace)
        t0 = time.perf_counter()
        try:
            reply = await self._handle(query, session_id, emit, trace, profile, user_id)
            trace.mode = reply.mode
            reply.meta["request_id"] = trace.request_id
            return reply
        except Exception as e:
            trace.error = f"{type(e).__name__}: {e}"
            raise
        finally:
            trace.timings_ms["total"] = round((time.perf_counter() - t0) * 1000)
            current_trace.reset(token)
            tin, tout = trace.tokens
            log.info("request %s mode=%s total=%sms tokens=%s/%s error=%s", trace.request_id, trace.mode,
                     trace.timings_ms["total"], tin, tout, trace.error)
            if self.traces is not None:
                try:
                    await self.traces.save(trace)
                except Exception:  # noqa: BLE001 - never fail a reply because a trace could not be saved
                    log.exception("could not save trace %s", trace.request_id)

    async def _handle(
        self, query: str, session_id: str, emit: Emit, trace: Trace, profile: Profile | None, user_id: int | None,
    ) -> Reply:
        t0 = time.perf_counter()
        timings = trace.timings_ms

        def mark(stage: str, since: float) -> float:
            now = time.perf_counter()
            timings[stage] = round((now - since) * 1000)
            return now

        turns = await self.sessions.history(session_id, self.s.history_turns)
        context = history_text(turns)
        prev_intent = next((t.intent for t in reversed(turns) if t.intent), None)
        trace.record("history", turns_used=len(turns), had_previous_intent=prev_intent is not None)
        signals = (await self.feedback.signals(session_id, user_id) if self.feedback is not None
                   else Signals(set(), [], []))
        taste = taste_text(profile, signals)
        trace.record("personal", signed_in=profile is not None, profile=profile.summary() if profile else None,
                     feedback={"hidden": sorted(signals.hidden_ids), "liked": signals.liked,
                               "disliked": signals.disliked})

        await emit("Understanding your request…")
        t = time.perf_counter()
        trace.current_stage = "understand"
        intent = await self.understand(query, context, prev_intent, taste)
        trace.record("understand", intent=intent.model_dump())
        t = mark("understand", t)

        if intent.mode == "chat":
            reply = Reply(mode="chat", message=intent.reply or "Ask me for anime recommendations anytime!")
            await self._save(session_id, query, reply, None)
            reply.meta = {"timings_ms": timings | {"total": round((time.perf_counter() - t0) * 1000)}}
            return reply

        if intent.mode == "question":
            await emit("Looking that up…")
            trace.current_stage = "qa"
            answer = await self.qa.answer(query, context)
            mark("qa", t)
            reply = Reply(mode="question", message=answer)
            await self._save(session_id, query, reply, None)
            reply.meta = {"timings_ms": timings | {"total": round((time.perf_counter() - t0) * 1000)}}
            return reply

        await emit("Searching AniList and the web…" if intent.description else "Searching AniList…")
        trace.current_stage = "retrieve"
        candidates, refs, source_stats = await self.retrieve(intent)
        trace.record(
            "retrieve", sources=source_stats, references=[compact(r) for r in refs],
            candidates=[compact(c) for c in candidates],
        )
        t = mark("retrieve", t)

        shown = await self.sessions.shown_ids(session_id)
        exclude = {r.id for r in refs} | shown
        personal_exclude = {i: "you marked it down or seen" for i in signals.hidden_ids}
        if profile is not None:
            personal_exclude |= {i: "already on your AniList list" for i in profile.seen_ids}
        personal_exclude = {i: r for i, r in personal_exclude.items() if i not in exclude}
        excluded_genres = resolve_exclusions(
            match_names(intent.genres, self.anilist.genres),
            match_names(intent.excluded_genres, self.anilist.genres),
        )
        dropped: dict[int, str] = {}
        pool = filter_candidates(candidates, intent, exclude, excluded_genres, self.s.max_candidates, dropped,
                                 personal_exclude)
        trace.record(
            "filter", pool=[compact(c) for c in pool], dropped={str(k): v for k, v in dropped.items()},
            excluded_genres=excluded_genres, already_shown=sorted(shown),
        )
        t = mark("filter", t)

        if not pool:
            reply = Reply(
                mode=intent.mode,
                message="I couldn't find anything that fits all of that. Could you loosen a constraint — "
                        "for example the episode count or the year range?",
            )
        else:
            await emit("Picking the best matches…")
            trace.current_stage = "rank"
            ranked = await self.rank(query, context, intent, pool, taste)
            mark("rank", t)
            by_id = {c.id: c for c in pool}
            reply = Reply(
                mode=intent.mode,
                message=ranked.message,
                recommendations=[
                    Recommendation(
                        anilist_id=p.anilist_id, title=by_id[p.anilist_id].title, score=p.score,
                        reason=p.reason, cover_image=by_id[p.anilist_id].cover_image,
                        description=by_id[p.anilist_id].description, site_url=by_id[p.anilist_id].site_url,
                        year=by_id[p.anilist_id].year, episodes=by_id[p.anilist_id].episodes,
                        format=by_id[p.anilist_id].format, genres=by_id[p.anilist_id].genres,
                    )
                    for p in ranked.picks
                ],
            )

        await self._save(session_id, query, reply, intent)
        reply.meta = {
            "timings_ms": timings | {"total": round((time.perf_counter() - t0) * 1000)},
            "sources": source_stats,
            "candidates_retrieved": len(candidates),
            "candidates_after_filter": len(pool),
            "personalised": bool(taste) or bool(personal_exclude),
        }
        return reply

    async def _save(self, session_id: str, query: str, reply: Reply, intent: Intent | None) -> None:
        await self.sessions.add_turn(
            session_id, query, reply.message,
            [{"id": r.anilist_id, "title": r.title} for r in reply.recommendations],
            intent.model_dump() if intent else None,
        )

    # ---------- ① understand ----------

    async def understand(self, query: str, context: str, prev_intent: dict | None, taste: str = "") -> Intent:
        instructions = (
            _prompt("understand")
            .replace("{genres}", ", ".join(self.anilist.genres))
            .replace("{recent_year}", str(dt.date.today().year - 3))
        )
        parts = []
        if context:
            parts.append(f"Conversation so far:\n{context}")
        if prev_intent:
            parts.append(f"Previous intent:\n{json.dumps(prev_intent)}")
        if taste:
            parts.append(f"About this user:\n{taste}")
        parts.append(f"Latest user message:\n{query}")
        return await self.llm.parse(
            model=self.s.model_understand, instructions=instructions,
            input="\n\n".join(parts), schema=Intent,
        )

    # ---------- ② retrieve ----------

    async def retrieve(self, intent: Intent) -> tuple[list[Candidate], list[Candidate], dict]:
        genres = match_names(intent.genres, self.anilist.genres)
        tags = match_names(intent.tag_phrases, self.anilist.tags)

        async def similar():
            return await self.anilist.similar_to(intent.reference_titles)

        async def search():
            return [], await self.anilist.search(genres, tags, intent.constraints)

        async def suggested():
            return [], await self.anilist.resolve_titles(intent.suggested_titles, "suggested")

        async def web():
            if not intent.description:
                return [], []
            results = await self.web.search(f"anime {intent.description}")
            extracted = await self.llm.parse(
                model=self.s.model_extract, instructions=_prompt("extract"),
                input=f"User request: {intent.description}\n\nSearch results:\n{results}",
                schema=ExtractedTitles,
            )
            return [], await self.anilist.resolve_titles(extracted.titles, "web")

        names = ["similar", "search", "suggested", "web"]
        results = await asyncio.gather(similar(), search(), suggested(), web(), return_exceptions=True)

        candidates: list[Candidate] = []
        refs: list[Candidate] = []
        stats: dict[str, int | str] = {}
        failures = 0
        for name, res in zip(names, results):
            if isinstance(res, BaseException):
                failures += 1
                log.warning("retriever %s failed: %r", name, res)
                stats[name] = f"error: {type(res).__name__}"
                continue
            r, c = res
            refs += r
            candidates += c
            stats[name] = len(c)
        # Nothing found AND a source failed: that is an outage, not "no matches".
        # Say so on the sign instead of showing an empty one as if nothing fit.
        if failures == len(names) or (failures and not candidates):
            raise RetrievalFailed("Recommendation sources failed and nothing else was found.")
        stats["matched_genres"] = ", ".join(genres)
        stats["matched_tags"] = ", ".join(tags)
        return candidates, refs, stats

    # ---------- ④ rank + ⑤ validate ----------

    async def rank(
        self, query: str, context: str, intent: Intent, pool: list[Candidate], taste: str = "",
    ) -> RankResult:
        ids = {c.id for c in pool}
        base_input = "\n\n".join(filter(None, [
            f"Conversation so far:\n{context}" if context else "",
            f"User request: {query}",
            f"About this user:\n{taste}" if taste else "",
            f"Interpreted intent: {intent.model_dump_json()}",
            "CANDIDATES (one JSON object per line):\n" + "\n".join(candidate_line(c) for c in pool),
        ]))
        result = await self.llm.parse(
            model=self.s.model_rank, instructions=_prompt("rank"), input=base_input, schema=RankResult,
        )
        cleaned, invalid = validate_picks(result, ids)
        retry_reason = rank_retry_reason(cleaned, invalid, pool)
        trace = current_trace.get()
        if trace is not None:
            trace.record("rank", pool_size=len(pool), raw_picks=[p.model_dump() for p in result.picks],
                         invalid_ids=invalid, retried=retry_reason is not None, retry_reason=retry_reason)
        if retry_reason is not None:
            log.warning("ranker retry (%s); invalid ids %s", retry_reason, invalid)
            if retry_reason == "invalid ids":
                nudge = (f"Your previous answer used ids that are NOT in the candidate list: {invalid}. "
                         "Choose only from the candidate ids above.")
            else:
                nudge = ("Your previous answer had no picks, but every candidate above already passed the "
                         "user's hard filters. Pick the 1-3 closest candidates anyway; use `message` to say "
                         "they are the nearest matches.")
            result = await self.llm.parse(
                model=self.s.model_rank, instructions=_prompt("rank"),
                input=f"{base_input}\n\n{nudge}", schema=RankResult,
            )
            retried, _ = validate_picks(result, ids)
            # Never trade a partly valid answer for an empty one.
            if retried.picks or not cleaned.picks:
                cleaned = retried
            if trace is not None:
                trace.record("rank", retry_picks=[p.model_dump() for p in result.picks])
        if trace is not None:
            trace.record("rank", final_picks=[p.model_dump() for p in cleaned.picks], message=cleaned.message)
        return cleaned
