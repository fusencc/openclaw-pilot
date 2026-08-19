from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="INSIGHTPILOT_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite+aiosqlite:///./insightpilot.db"
    redis_url: str = "redis://127.0.0.1:6379/0"
    provider: Literal["mock", "openai", "openclaw"] = "mock"
    chat_base_url: str = "https://api.openai.com/v1"
    chat_api_key: str = ""
    chat_model: str = "gpt-4.1-mini"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = Field(default=1536, ge=8, le=4096)
    openclaw_base_url: str = "http://host.docker.internal:18789"
    openclaw_token: str = ""
    inline_worker: bool = True
    max_pages: int = Field(default=5, ge=1, le=5)
    max_page_chars: int = 100_000
    chunk_tokens: int = 900
    chunk_overlap_tokens: int = 120


@lru_cache
def get_settings() -> Settings:
    return Settings()
