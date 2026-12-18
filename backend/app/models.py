"""Data shapes shared across the pipeline and API.

LLM-facing models (Intent, ExtractedTitles, RankResult) avoid default values so
they work with OpenAI strict structured outputs: every field is required, and
"empty" is expressed as [] / "" / null.
"""
from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["recommend", "refine", "question", "chat"]
Format = Literal["TV", "TV_SHORT", "MOVIE", "ONA", "OVA", "SPECIAL"]


# ---------- LLM-facing ----------

class Constraints(BaseModel):
    max_episodes: int | None
    min_episodes: int | None
    year_from: int | None
    year_to: int | None
    formats: list[Format]


class Intent(BaseModel):
    mode: Mode
    reference_titles: list[str]
    genres: list[str]
    excluded_genres: list[str]
    tag_phrases: list[str]
    description: str
    suggested_titles: list[str]
    constraints: Constraints
    reply: str


class ExtractedTitles(BaseModel):
    titles: list[str]


class Pick(BaseModel):
    anilist_id: int
    score: int
    reason: str


class RankResult(BaseModel):
    message: str
    picks: list[Pick]


# ---------- Internal ----------

class Candidate(BaseModel):
    id: int
    title: str
    format: str | None = None
    episodes: int | None = None
    genres: list[str] = []
    tags: list[str] = []
    average_score: int | None = None
    popularity: int | None = None
    year: int | None = None
    description: str = ""
    cover_image: str | None = None
    site_url: str | None = None
    is_adult: bool = False
    is_sequel: bool = False
    sources: list[str] = []


# ---------- API ----------

class RecommendRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    session_id: str | None = Field(default=None, max_length=64)


class FeedbackRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    anilist_id: int = Field(gt=0)
    verdict: Literal["up", "down", "seen", "none"]
    title: str = Field(default="", max_length=300)
    request_id: str | None = Field(default=None, max_length=64)
    query: str | None = Field(default=None, max_length=500)


class Recommendation(BaseModel):
    anilist_id: int
    title: str
    score: int
    reason: str
    cover_image: str | None
    description: str
    site_url: str | None
    year: int | None
    episodes: int | None
    format: str | None
    genres: list[str]


class Reply(BaseModel):
    mode: Mode
    message: str
    recommendations: list[Recommendation] = []
    meta: dict = {}
