"""Tests for typed settings."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from lottery_intelligence import settings as settings_module
from lottery_intelligence.settings import Settings


def make_settings(**overrides: Any) -> Settings:
    """Build settings isolated from the developer's .env and environment."""
    return Settings(_env_file=None, **overrides)


def test_defaults_are_development_friendly() -> None:
    settings = make_settings()
    assert settings.environment == "development"
    assert settings.log_format == "console"
    assert settings.json_logs is False
    assert settings.http_timeout == pytest.approx(20.0)
    assert settings.http_max_retries == 3


def test_database_url_defaults_to_postgresql() -> None:
    assert make_settings().database_url.startswith("postgresql")


def test_sqlite_is_allowed_for_local_development() -> None:
    settings = make_settings(database_url="sqlite+pysqlite:///./data/lottery.db")
    assert settings.database_url.startswith("sqlite")


def test_invalid_database_scheme_is_rejected() -> None:
    with pytest.raises(ValidationError, match="postgresql"):
        make_settings(database_url="mysql://user:pass@host/db")


def test_log_level_is_normalized() -> None:
    assert make_settings(log_level="debug").log_level == "DEBUG"


def test_invalid_log_level_is_rejected() -> None:
    with pytest.raises(ValidationError, match="unknown log level"):
        make_settings(log_level="LOUD")


def test_json_logs_flag_follows_format() -> None:
    assert make_settings(log_format="json").json_logs is True


def test_paths_are_derived_from_data_dir(tmp_path: Path) -> None:
    settings = make_settings(data_dir=tmp_path)
    assert settings.raw_dir == settings.data_dir / "raw"
    assert settings.processed_dir == settings.data_dir / "processed"


def test_environment_variables_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LI_LOG_FORMAT", "json")
    monkeypatch.setenv("LI_HTTP_TIMEOUT", "7.5")
    monkeypatch.setenv("LI_ENVIRONMENT", "test")
    settings = make_settings()
    assert settings.log_format == "json"
    assert settings.http_timeout == pytest.approx(7.5)
    assert settings.environment == "test"


def test_get_settings_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    settings_module.clear_settings_cache()
    monkeypatch.setenv("LI_LOG_FORMAT", "json")
    first = settings_module.get_settings()
    second = settings_module.get_settings()
    assert first is second
    settings_module.clear_settings_cache()
    assert settings_module.get_settings() is not first


def test_default_config_dir_exists_in_this_checkout() -> None:
    assert make_settings().config_dir.is_dir()
