"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    """Runtime settings for the RouteMind API server."""

    app_name: str = "RouteMind API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    database_url: str = "sqlite:///./routemind.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"

    # Live data connector settings (all connectors are free & keyless)
    live_cache_ttl_seconds: int = 600
    http_timeout_seconds: float = 12.0
    http_user_agent: str = "RouteMind/0.1 (Zyrelyx Global AI Hackathon; live-hazard-monitor)"

    # Optional LLM configuration (Phase 3 Gemini Interactions API)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Auth token signing secret (set AUTH_SECRET in production for persistence across restarts)
    auth_secret: str = ""

    model_config = SettingsConfigDict(
        env_file=(_BACKEND_ENV, ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
