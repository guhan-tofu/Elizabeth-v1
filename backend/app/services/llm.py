"""Thin wrapper over OpenAI structured outputs, so the pipeline (and tests)
depend on one small interface: parse(model, instructions, input, schema).
Each call's latency and token use is attached to the current request's trace."""
import time
from typing import TypeVar

from openai import AsyncOpenAI
from pydantic import BaseModel

from app.tracing import current_trace

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    pass


class LLM:
    def __init__(self, client: AsyncOpenAI):
        self.client = client

    async def parse(self, *, model: str, instructions: str, input: str, schema: type[T]) -> T:
        start = time.perf_counter()
        resp = await self.client.responses.parse(
            model=model, instructions=instructions, input=input, text_format=schema
        )
        trace = current_trace.get()
        if trace is not None:
            usage = getattr(resp, "usage", None)
            trace.add_llm_call(
                model=model,
                ms=round((time.perf_counter() - start) * 1000),
                input_tokens=getattr(usage, "input_tokens", None),
                output_tokens=getattr(usage, "output_tokens", None),
            )
        parsed = resp.output_parsed
        if parsed is None:
            raise LLMError("Model returned no structured output (possibly a refusal).")
        return parsed
