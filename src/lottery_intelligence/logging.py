"""Structured logging with JSON and console renderers.

Both CLI runs and GitHub Actions rely on the JSON renderer: one JSON object per
line is easy to grep, ship and index. The console renderer stays readable for
local development.
"""

from __future__ import annotations

import json
import logging
import sys
from collections.abc import Mapping, MutableMapping
from datetime import UTC, datetime
from typing import IO, Any

SERVICE_NAME = "lottery-intelligence"
_HANDLER_MARKER = "_lottery_intelligence_handler"

_STANDARD_ATTRS = frozenset(
    logging.LogRecord(
        name="", level=0, pathname="", lineno=0, msg="", args=(), exc_info=None
    ).__dict__
) | {"message", "asctime", "context"}


def _json_default(value: object) -> str:
    return str(value)


class JsonFormatter(logging.Formatter):
    """Render each log record as a single-line JSON object."""

    def __init__(self, *, service: str = SERVICE_NAME) -> None:
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.fromtimestamp(record.created, tz=UTC)
        payload: dict[str, Any] = {
            "timestamp": timestamp.isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "service": self.service,
            "message": record.getMessage(),
        }
        context = getattr(record, "context", None)
        if isinstance(context, Mapping) and context:
            payload["context"] = dict(context)
        payload.update(
            {
                key: value
                for key, value in record.__dict__.items()
                if key not in _STANDARD_ATTRS and not key.startswith("_")
            }
        )
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=_json_default)


class ConsoleFormatter(logging.Formatter):
    """Human-readable single-line format, with context appended when present."""

    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    def format(self, record: logging.LogRecord) -> str:
        rendered = super().format(record)
        context = getattr(record, "context", None)
        if isinstance(context, Mapping) and context:
            details = " ".join(f"{key}={value!r}" for key, value in sorted(context.items()))
            rendered = f"{rendered} [{details}]"
        return rendered


def configure_logging(
    *,
    level: str | int = "INFO",
    json_output: bool = False,
    stream: IO[str] | None = None,
    force: bool = False,
) -> None:
    """Configure the root logger.

    Args:
        level: Logging level name or numeric level.
        json_output: Emit JSON lines when true, human-readable lines otherwise.
        stream: Destination stream; defaults to ``sys.stderr``.
        force: Replace handlers installed by a previous call.
    """
    root = logging.getLogger()
    root.setLevel(level)
    managed = [handler for handler in root.handlers if getattr(handler, _HANDLER_MARKER, False)]
    if managed and not force:
        return
    for handler in managed:
        root.removeHandler(handler)
    handler = logging.StreamHandler(stream or sys.stderr)
    setattr(handler, _HANDLER_MARKER, True)
    handler.setFormatter(JsonFormatter() if json_output else ConsoleFormatter())
    root.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    """Return a module-level logger."""
    return logging.getLogger(name)


class _ContextAdapter(logging.LoggerAdapter[logging.Logger]):
    """Attach a ``context`` mapping to every record of a logger."""

    def __init__(self, logger: logging.Logger, context: Mapping[str, Any]) -> None:
        super().__init__(logger, dict(context))
        self._context: dict[str, Any] = dict(context)

    def process(
        self, msg: object, kwargs: MutableMapping[str, Any]
    ) -> tuple[object, MutableMapping[str, Any]]:
        extra: dict[str, Any] = dict(kwargs.get("extra") or {})
        merged = {**self._context, **(extra.pop("context", None) or {})}
        if merged:
            extra["context"] = merged
        kwargs["extra"] = extra
        return msg, kwargs


def with_context(logger: logging.Logger, **context: Any) -> logging.LoggerAdapter[logging.Logger]:
    """Return a logger that adds ``context`` to every record."""
    return _ContextAdapter(logger, context)


__all__ = [
    "SERVICE_NAME",
    "ConsoleFormatter",
    "JsonFormatter",
    "configure_logging",
    "get_logger",
    "with_context",
]
