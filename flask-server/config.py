"""Single source of truth for backend configuration.

Values come from environment variables, falling back to flask-server/.env.
Missing required keys fail fast at startup with a clear error.
"""
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    openai_api_key: SecretStr = Field(min_length=1)
    linkup_api_key: SecretStr = Field(min_length=1)

    model: str = "gpt-4o-mini"

    host: str = "127.0.0.1"
    port: int = 8080
    debug: bool = False
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    http_timeout_seconds: float = 15.0
    anilist_url: str = "https://graphql.anilist.co"
    tags_path: Path = BASE_DIR / "tags.json"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
