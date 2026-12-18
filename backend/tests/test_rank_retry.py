import asyncio

from app.config import Settings
from app.models import Pick, RankResult
from app.pipeline.run import Pipeline
from tests.factories import cand, intent


class ScriptedLLM:
    def __init__(self, results):
        self.results = list(results)
        self.inputs = []

    async def parse(self, *, model, instructions, input, schema):
        self.inputs.append(input)
        return self.results.pop(0)


def test_rank_retries_once_when_model_invents_an_id():
    bad = RankResult(message="m", picks=[Pick(anilist_id=999, score=9, reason="x")])
    good = RankResult(message="m", picks=[Pick(anilist_id=2, score=8, reason="y")])
    llm = ScriptedLLM([bad, good])
    p = Pipeline(Settings(openai_api_key="k", linkup_api_key="k"), None, None, llm, None, None)
    out = asyncio.run(p.rank("q", "", intent(), [cand(1), cand(2)]))
    assert [x.anilist_id for x in out.picks] == [2]
    assert len(llm.inputs) == 2 and "999" in llm.inputs[1]


def _pipeline(llm):
    return Pipeline(Settings(openai_api_key="k", linkup_api_key="k"), None, None, llm, None, None)


def test_rank_retries_once_when_model_returns_no_picks_from_a_full_pool():
    empty = RankResult(message="No strict matches here.", picks=[])
    good = RankResult(message="Closest ones.", picks=[Pick(anilist_id=1, score=6, reason="y")])
    llm = ScriptedLLM([empty, good])
    out = asyncio.run(_pipeline(llm).rank("q", "", intent(), [cand(1), cand(2)]))
    assert [x.anilist_id for x in out.picks] == [1]
    assert len(llm.inputs) == 2 and "no picks" in llm.inputs[1]


def test_no_retry_when_the_pool_is_empty():
    llm = ScriptedLLM([RankResult(message="Nothing found.", picks=[])])
    out = asyncio.run(_pipeline(llm).rank("q", "", intent(), []))
    assert out.picks == [] and len(llm.inputs) == 1


def test_retry_never_replaces_valid_picks_with_none():
    partly = RankResult(message="m", picks=[Pick(anilist_id=1, score=8, reason="x"),
                                            Pick(anilist_id=999, score=7, reason="x")])
    llm = ScriptedLLM([partly, RankResult(message="m", picks=[])])
    out = asyncio.run(_pipeline(llm).rank("q", "", intent(), [cand(1), cand(2)]))
    assert [x.anilist_id for x in out.picks] == [1]


class FlakyAniList:
    """Search fails (rate limited); the other sources find nothing."""
    genres, tags = ["Comedy"], []

    def __init__(self, search_finds=()):
        self.search_finds = list(search_finds)

    async def similar_to(self, titles):
        return [], []

    async def search(self, genres, tags, c):
        if not self.search_finds:
            from app.services.anilist import AniListError
            raise AniListError("AniList returned 429")
        return self.search_finds

    async def resolve_titles(self, titles, source):
        return []


def test_an_outage_with_no_candidates_is_an_error_not_an_empty_sign():
    import pytest
    from app.pipeline.run import RetrievalFailed
    p = Pipeline(Settings(openai_api_key="k", linkup_api_key="k"), FlakyAniList(), None, None, None, None)
    with pytest.raises(RetrievalFailed):
        asyncio.run(p.retrieve(intent(genres=["Comedy"])))


def test_a_failed_source_is_fine_when_others_found_something():
    class PartlyDown(FlakyAniList):
        async def resolve_titles(self, titles, source):
            return [cand(7)]
    p = Pipeline(Settings(openai_api_key="k", linkup_api_key="k"), PartlyDown(), None, None, None, None)
    candidates, _, stats = asyncio.run(p.retrieve(intent(genres=["Comedy"], suggested_titles=["X"])))
    assert [c.id for c in candidates] == [7] and stats["search"].startswith("error")
