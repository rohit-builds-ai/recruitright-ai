"""Application settings, loaded from environment variables (validated at startup)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        env_ignore_empty=True,  # a blank KEY= (as in .env.example) means "use the default"
        extra="ignore",
    )

    app_env: Literal["demo", "development", "test", "production"] = "demo"
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'recruitright.db').as_posix()}"
    upload_dir: Path = BACKEND_DIR / "data" / "uploads"
    auto_migrate: bool = True

    # Model provider
    llm_provider: Literal["mock", "anthropic"] = "mock"
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-opus-5-5"
    llm_timeout_seconds: float = 90.0

    # Email (sending is always mocked in this MVP)
    email_provider: Literal["mock"] = "mock"

    # Limits
    max_resume_mb: float = 10.0
    max_resume_pages: int = 20
    max_request_mb: float = 60.0
    min_resume_chars: int = 200
    agent_max_steps: int = 12
    tool_timeout_seconds: float = 120.0
    tool_max_retries: int = 2
    run_rate_limit_per_minute: int = 30
    upload_rate_limit_per_minute: int = 60

    # Security
    api_token: SecretStr | None = None
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    retention_days: int = 30

    @model_validator(mode="after")
    def _check(self) -> Settings:
        if self.app_env in ("development", "production") and not self.api_token:
            raise ValueError(f"API_TOKEN is required when APP_ENV={self.app_env}. Set it, or use APP_ENV=demo locally.")
        if self.llm_provider == "anthropic" and self.anthropic_api_key is None:
            # The SDK can also resolve credentials from an `ant auth login` profile,
            # so a missing key is allowed; the provider reports failure at call time.
            pass
        return self

    @property
    def auth_required(self) -> bool:
        return self.app_env not in ("demo", "test") or self.api_token is not None


@lru_cache
def get_settings() -> Settings:
    return Settings()
