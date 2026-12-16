"""Thin wrapper over OpenAI structured outputs, so the pipeline (and tests)
depend on one small interface: parse(model, instructions, input, schema)."""
from typing import TypeVar

from openai import AsyncOpenAI
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    pass


class LLM:
    def __init__(self, client: AsyncOpenAI):
        self.client = client

    async def parse(self, *, model: str, instructions: str, input: str, schema: type[T]) -> T:
        resp = await self.client.responses.parse(
            model=model, instructions=instructions, input=input, text_format=schema
        )
        parsed = resp.output_parsed
        if parsed is None:
            raise LLMError("Model returned no structured output (possibly a refusal).")
        return parsed
