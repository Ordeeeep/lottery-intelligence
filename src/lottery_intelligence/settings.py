"""Typed application settings, loaded from the environment (12-factor style).

All variables are prefixed with ``LI_`` so they never collide with other tools.
See ``.env.example`` for a documented template.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from . import __version__
from .domain.registry import project_root

LogFormat = Literal["console", "json"]
Environment = Literal["development", "test", "production"]

_DATABASE_SCHEMES = ("postgresql", "sqlite")


class Settings(BaseSettings):
    """Runtime configuration of Lottery Intelligence."""

    model_config = SettingsConfigDict(
        env_prefix="LI_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        validate_default=True,
    )

    environment: Environment = "development"

    # --- persistence -----------------------------------------------------
    database_url: str = "postgresql+psycopg://lottery:lottery@localhost:5432/lottery"
    database_echo: bool = False
    database_pool_size: int = Field(default=5, ge=1, le=50)

    # --- filesystem ------------------------------------------------------
    data_dir: Path = Field(default_factory=lambda: project_root() / "data")
    config_dir: Path = Field(default_factory=lambda: project_root() / "config" / "lotteries")

    # --- observability ---------------------------------------------------
    log_level: str = "INFO"
    log_format: LogFormat = "console"
    timezone: str = "America/Sao_Paulo"

    # --- http client -----------------------------------------------------
    http_timeout: float = Field(default=20.0, gt=0)
    http_max_retries: int = Field(default=3, ge=0, le=10)
    http_backoff: float = Field(default=1.5, gt=0)
    http_min_interval: float = Field(default=1.0, ge=0)
    http_user_agent: str = (
        f"lottery-intelligence/{__version__} "
        "(+https://github.com/lottery-intelligence/lottery-intelligence)"
    )

    @field_validator("log_level")
    @classmethod
    def _normalize_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in logging.getLevelNamesMapping():
            raise ValueError(f"unknown log level: {value!r}")
        return normalized

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: str) -> str:
        scheme = value.split(":", 1)[0].split("+", 1)[0].lower()
        if scheme not in _DATABASE_SCHEMES:
            raise ValueError(
                "database_url must use a postgresql:// or sqlite:// scheme "
                "(for example postgresql+psycopg://user:pass@host:5432/db)"
            )
        return value

    @property
    def raw_dir(self) -> Path:
        """Where raw source payloads are archived."""
        return self.data_dir / "raw"

    @property
    def processed_dir(self) -> Path:
        """Where derived datasets (parquet/csv exports) are written."""
        return self.data_dir / "processed"

    @property
    def json_logs(self) -> bool:
        """Whether logs should be emitted as JSON lines."""
        return self.log_format == "json"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton."""
    return Settings()


def clear_settings_cache() -> None:
    """Drop the settings cache (used by tests)."""
    get_settings.cache_clear()


__all__ = ["Environment", "LogFormat", "Settings", "clear_settings_cache", "get_settings"]
