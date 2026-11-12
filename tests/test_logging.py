"""Tests for structured logging."""

from __future__ import annotations

import json
import logging

import pytest

from lottery_intelligence.logging import (
    ConsoleFormatter,
    JsonFormatter,
    configure_logging,
    get_logger,
    with_context,
)


def make_record(
    *, level: int = logging.INFO, message: str = "hello", **kwargs: object
) -> logging.LogRecord:
    record = logging.LogRecord(
        name="lottery_intelligence.test",
        level=level,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=(),
        exc_info=None,
    )
    for key, value in kwargs.items():
        setattr(record, key, value)
    return record


def test_json_formatter_emits_one_line_per_record() -> None:
    payload = json.loads(JsonFormatter().format(make_record()))
    assert payload["level"] == "INFO"
    assert payload["logger"] == "lottery_intelligence.test"
    assert payload["message"] == "hello"
    assert payload["service"] == "lottery-intelligence"
    assert payload["timestamp"].endswith("Z")


def test_json_formatter_includes_context() -> None:
    record = make_record(context={"lottery": "mega-sena", "contest": 3084})
    payload = json.loads(JsonFormatter().format(record))
    assert payload["context"] == {"lottery": "mega-sena", "contest": 3084}


def test_json_formatter_includes_extra_fields() -> None:
    payload = json.loads(JsonFormatter().format(make_record(duration_ms=12.5)))
    assert payload["duration_ms"] == 12.5


def test_json_formatter_serializes_exceptions() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        record = make_record(message="failed")
        record.exc_info = __import__("sys").exc_info()
    payload = json.loads(JsonFormatter().format(record))
    assert "ValueError: boom" in payload["exception"]


def test_json_formatter_handles_non_serializable_values() -> None:
    payload = json.loads(JsonFormatter().format(make_record(payload_object=object())))
    assert isinstance(payload["payload_object"], str)


def test_console_formatter_is_human_readable() -> None:
    rendered = ConsoleFormatter().format(make_record(context={"lottery": "quina"}))
    assert "INFO" in rendered
    assert "hello" in rendered
    assert "lottery='quina'" in rendered


def test_console_formatter_without_context() -> None:
    rendered = ConsoleFormatter().format(make_record())
    assert rendered.endswith("hello")


@pytest.fixture()
def restore_root_logger() -> object:
    root = logging.getLogger()
    handlers = list(root.handlers)
    level = root.level
    yield None
    root.handlers = handlers
    root.setLevel(level)


def test_configure_logging_installs_a_single_managed_handler(restore_root_logger: object) -> None:
    root = logging.getLogger()
    root.handlers = []
    configure_logging(level="DEBUG", json_output=True)
    assert len(root.handlers) == 1
    assert root.level == logging.DEBUG
    configure_logging(level="INFO")
    assert len(root.handlers) == 1, "a second call must not duplicate handlers"


def test_configure_logging_force_replaces_formatter(restore_root_logger: object) -> None:
    logging.getLogger().handlers = []
    configure_logging(level="INFO", json_output=False)
    configure_logging(level="INFO", json_output=True, force=True)
    handler = logging.getLogger().handlers[0]
    assert isinstance(handler.formatter, JsonFormatter)


def test_with_context_merges_user_context(
    restore_root_logger: object, capsys: pytest.CaptureFixture[str]
) -> None:
    logging.getLogger().handlers = []
    configure_logging(level="INFO", json_output=True, force=True)
    logger = with_context(get_logger("lottery_intelligence.test"), lottery="mega-sena")
    logger.info("starting", extra={"context": {"contest": 1}})
    payload = json.loads(capsys.readouterr().err.strip())
    assert payload["context"] == {"lottery": "mega-sena", "contest": 1}
