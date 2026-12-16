"""The recommendation pipeline.

    ① understand (LLM → Intent)
    ② retrieve   (code, parallel: AniList similar / search / LLM suggestions / web)
    ③ filter     (code: constraints, exclusions, sequels, already shown)
    ④ rank       (LLM → picks, may only reference candidate IDs)
    ⑤ validate   (code: IDs must be in the candidate set, else retry once)

Only ① and ④ are LLM calls (plus a small title-extraction call when web search
runs), so cost and latency are predictable, and every stage can be evaluated
on its own.
"""
import asyncio
import datetime as dt
import json
import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from app.agents.qa import QAAgent
from app.config import Settings
from app.models import (
    Candidate, ExtractedTitles, Intent, Recommendation, RankResult, Reply,
)
from app.pipeline.tags import match_names
from app.services.anilist import AniListClient
from app.services.llm import LLM
from app.services.websearch import WebSearch
from app.sessions import SessionStore, Turn

log = logging.getLogger(__name__)

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
Emit = Callable[[str], Awaitable[None]]


async def _noop(_: str) -> None:
    return None


def _prompt(name: str) -> str:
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

def filter_candidates(
    candidates: list[Candidate],
    intent: Intent,
    exclude_ids: set[int],
    excluded_genres: list[str],
    max_candidates: int,
) -> list[Candidate]:
    c = intent.constraints
    merged: dict[int, Candidate] = {}
    for cand in candidates:
        if cand.id in merged:
            merged[cand.id].sources = list(dict.fromkeys(merged[cand.id].sources + cand.sources))
        else:
            merged[cand.id] = cand.model_copy(deep=True)

    kept = []
    for cand in merged.values():
        if cand.id in exclude_ids or cand.is_adult or cand.is_sequel:
            continue
        if cand.format in {"MUSIC", "MANGA", "NOVEL", "ONE_SHOT"}:
            continue
        if c.formats and cand.format not in c.formats:
            continue
        if not c.formats and cand.format == "SPECIAL":
            continue
        # Asking about episode counts means "a series": a 1-episode movie is not a match.
        if not c.formats and (c.max_episodes or c.min_episodes) and cand.format == "MOVIE":
            continue
        if any(g in cand.genres for g in excluded_genres):
            continue
        if c.max_episodes and (cand.episodes is None or cand.episodes > c.max_episodes):
            continue
        if c.min_episodes and cand.episodes is not None and cand.episodes < c.min_episodes:
            continue
        if c.year_from and (cand.year is None or cand.year < c.year_from):
            continue
        if c.year_to and (cand.year is None or cand.year > c.year_to):
            continue
        kept.append(cand)

    # Titles found by several independent sources first, then popularity.
    kept.sort(key=lambda x: (len(set(x.sources)), x.popularity or 0), reverse=True)
    return kept[:max_candidates]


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
    ):
        self.s = settings
        self.anilist = anilist
        self.web = web
        self.llm = llm
        self.sessions = sessions
        self.qa = qa

    # ---------- entry point ----------

    async def handle(self, query: str, session_id: str, emit: Emit = _noop) -> Reply:
        t0 = time.perf_counter()
        timings: dict[str, int] = {}

        def mark(stage: str, since: float) -> float:
            now = time.perf_counter()
            timings[stage] = round((now - since) * 1000)
            return now

        turns = await self.sessions.history(session_id, self.s.history_turns)
        context = history_text(turns)
        prev_intent = next((t.intent for t in reversed(turns) if t.intent), None)

        await emit("Understanding your request…")
        t = time.perf_counter()
        intent = await self.understand(query, context, prev_intent)
        t = mark("understand", t)

        if intent.mode == "chat":
            reply = Reply(mode="chat", message=intent.reply or "Ask me for anime recommendations anytime!")
            await self._save(session_id, query, reply, None)
            reply.meta = {"timings_ms": timings | {"total": round((time.perf_counter() - t0) * 1000)}}
            return reply

        if intent.mode == "question":
            await emit("Looking that up…")
            answer = await self.qa.answer(query, context)
            mark("qa", t)
            reply = Reply(mode="question", message=answer)
            await self._save(session_id, query, reply, None)
            reply.meta = {"timings_ms": timings | {"total": round((time.perf_counter() - t0) * 1000)}}
            return reply

        await emit("Searching AniList and the web…" if intent.description else "Searching AniList…")
        candidates, refs, source_stats = await self.retrieve(intent)
        t = mark("retrieve", t)

        exclude = {r.id for r in refs} | await self.sessions.shown_ids(session_id)
        excluded_genres = match_names(intent.excluded_genres, self.anilist.genres)
        pool = filter_candidates(candidates, intent, exclude, excluded_genres, self.s.max_candidates)
        t = mark("filter", t)

        if not pool:
            reply = Reply(
                mode=intent.mode,
                message="I couldn't find anything that fits all of that. Could you loosen a constraint — "
                        "for example the episode count or the year range?",
            )
        else:
            await emit("Picking the best matches…")
            ranked = await self.rank(query, context, intent, pool)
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
        }
        return reply

    async def _save(self, session_id: str, query: str, reply: Reply, intent: Intent | None) -> None:
        await self.sessions.add_turn(
            session_id, query, reply.message,
            [{"id": r.anilist_id, "title": r.title} for r in reply.recommendations],
            intent.model_dump() if intent else None,
        )

    # ---------- ① understand ----------

    async def understand(self, query: str, context: str, prev_intent: dict | None) -> Intent:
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
        if failures == len(names):
            raise RetrievalFailed("All recommendation sources failed.")
        stats["matched_genres"] = ", ".join(genres)
        stats["matched_tags"] = ", ".join(tags)
        return candidates, refs, stats

    # ---------- ④ rank + ⑤ validate ----------

    async def rank(self, query: str, context: str, intent: Intent, pool: list[Candidate]) -> RankResult:
        ids = {c.id for c in pool}
        base_input = "\n\n".join(filter(None, [
            f"Conversation so far:\n{context}" if context else "",
            f"User request: {query}",
            f"Interpreted intent: {intent.model_dump_json()}",
            "CANDIDATES (one JSON object per line):\n" + "\n".join(candidate_line(c) for c in pool),
        ]))
        result = await self.llm.parse(
            model=self.s.model_rank, instructions=_prompt("rank"), input=base_input, schema=RankResult,
        )
        cleaned, invalid = validate_picks(result, ids)
        if invalid:
            log.warning("ranker returned unknown ids %s; retrying once", invalid)
            retry_input = base_input + (
                f"\n\nYour previous answer used ids that are NOT in the candidate list: {invalid}. "
                "Choose only from the candidate ids above."
            )
            result = await self.llm.parse(
                model=self.s.model_rank, instructions=_prompt("rank"), input=retry_input, schema=RankResult,
            )
            cleaned, _ = validate_picks(result, ids)
        return cleaned
