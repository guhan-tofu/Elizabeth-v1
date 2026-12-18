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
    # AniList data barely changes; caching it is what keeps us under AniList's rate limit.
    anilist_cache_ttl_hours: float = 24.0
    # Stay under AniList's per-client limit (30/min when degraded, 90 normally) by pacing, not bursting.
    anilist_requests_per_minute: int = 28

    # Q&A agent uses the AniList MCP server; the recommend pipeline does not need it.
    enable_mcp: bool = True
    anilist_mcp_command: str = "npx"
    anilist_mcp_args: str = "-y anilist-mcp"

    web_search_depth: str = "fast"
    sessions_db_path: Path = BASE_DIR / "data" / "sessions.db"
    # Postgres for production (Vercel's Neon integration sets this). Empty: the SQLite file above.
    database_url: SecretStr | None = None
    tags_path: Path = BASE_DIR / "app" / "data" / "tags.json"

    # Phase 3 guardrails. 0 turns a limit off.
    request_timeout_seconds: float = 120.0   # hard cap on one reply, streaming included
    rate_limit_per_minute: int = 8           # per client IP
    rate_limit_per_hour: int = 60
    max_concurrent_requests: int = 6         # more wait in line, up to queue_wait_seconds
    queue_wait_seconds: float = 20.0
    daily_token_budget: int = 3_000_000      # all users together; resets at midnight UTC
    trust_forwarded_for: bool = False        # set True only behind a proxy you control
    retention_days: int = 30                 # chats and traces older than this are deleted
    openai_agents_tracing: bool = False      # the Agents SDK uploads run traces to OpenAI if on
    # Serverless (Vercel sets VERCEL=1): no background loop; a daily cron calls /cron/retention instead.
    serverless: bool = Field(default=False, validation_alias="VERCEL")
    cron_secret: SecretStr | None = None     # Vercel sends it as "Authorization: Bearer <secret>"

    # Phase 4: AniList sign-in. Off until all three secrets are set (see README).
    anilist_client_id: str = ""
    anilist_client_secret: SecretStr | None = None
    token_encryption_key: SecretStr | None = None   # Fernet key; encrypts stored AniList tokens
    anilist_redirect_uri: str = "http://127.0.0.1:8080/auth/anilist/callback"
    frontend_url: str = "http://localhost:5173"     # where to send the browser after sign-in
    login_days: int = 30
    profile_cache_minutes: float = 10.0             # how long a user's AniList list is reused

    max_candidates: int = 40
    history_turns: int = 3

    @property
    def database_target(self) -> str:
        url = self.database_url.get_secret_value() if self.database_url else ""
        return url or str(self.sessions_db_path)

    @property
    def login_enabled(self) -> bool:
        return bool(self.anilist_client_id and self.anilist_client_secret and self.token_encryption_key)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


def get_settings() -> Settings:
    return Settings()
