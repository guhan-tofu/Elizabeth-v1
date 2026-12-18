"""Single source of truth for backend configuration.

Values come from environment variables, falling back to backend/.env.
Missing required keys fail fast at startup with a clear error.
"""
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    openai_api_key: SecretStr = Field(min_length=1)
    linkup_api_key: SecretStr = Field(min_length=1)

    # One model per pipeline stage, so evals can compare cost/quality per stage.
    model_understand: str = "gpt-4o-mini"
    model_extract: str = "gpt-4o-mini"
    model_rank: str = "gpt-6.2-sol"  # chosen by evals: Food Wars cases 5/9 -> 9/9 vs gpt-4o-mini
    model_qa: str = "gpt-4o-mini"

    host: str = "127.0.0.1"
    port: int = 8080
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    anilist_url: str = "https://graphql.anilist.co"
    http_timeout_seconds: float = 15.0
    # AniList rate-limits per client (30/min when degraded). Evals raise these to wait it out.
    anilist_retries: int = 2
    anilist_max_wait_seconds: float = 10.0
    llm_timeout_seconds: float = 60.0

    # Q&A agent uses the AniList MCP server; the recommend pipeline does not need it.
    enable_mcp: bool = True
    anilist_mcp_command: str = "npx"
    anilist_mcp_args: str = "-y anilist-mcp"

    web_search_depth: str = "fast"
    sessions_db_path: Path = BASE_DIR / "data" / "sessions.db"
    tags_path: Path = BASE_DIR / "app" / "data" / "tags.json"

    max_candidates: int = 40
    history_turns: int = 3

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


def get_settings() -> Settings:
    return Settings()
