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
