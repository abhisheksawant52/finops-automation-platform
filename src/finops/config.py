"""Application configuration loaded from the environment.

All settings use the ``FINOPS_`` prefix, e.g. ``FINOPS_AWS_REGION=eu-west-1``.
See ``.env.example`` for the full list of supported variables.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the FinOps platform."""

    model_config = SettingsConfigDict(
        env_prefix="FINOPS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Deployment
    env: str = "local"
    log_level: str = "INFO"

    # Cloud provider
    aws_region: str = "us-east-1"

    # Persistence
    cost_db_url: str = "sqlite:///finops.db"

    # FinOps domain settings
    currency: str = "USD"
    budget_alert_threshold_pct: float = 90.0
    rightsizing_cpu_target: float = 40.0


@lru_cache
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance for the process."""
    return Settings()
