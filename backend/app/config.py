"""
Configuration via environment variables.

In production, secrets are injected by AWS Secrets Manager into the ECS task
definition environment. In local dev, .env file. Never commit secrets.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Environment
    env: str = Field(default="development", description="development | staging | production")
    log_level: str = "INFO"

    # Database
    database_url: str = Field(..., description="Postgres connection string")
    database_pool_size: int = 20
    database_max_overflow: int = 10

    # Auth0
    auth0_domain: str = Field(..., description="e.g. celias.auth0.com")
    auth0_audience: str = Field(..., description="API identifier in Auth0")
    auth0_algorithms: list[str] = ["RS256"]

    # Session
    session_secret_key: str = Field(..., description="HMAC key for session signing")
    session_cookie_name: str = "celias_session"
    session_max_age_seconds: int = 8 * 3600

    # Celias product
    cors_allowed_origins: list[str] = ["https://app.celiasai.com"]
    enable_pending_counsel_header: bool = True


def get_settings() -> Settings:
    """Lazy singleton — instantiated on first call so tests can override env."""
    return Settings()  # type: ignore[call-arg]
