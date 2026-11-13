"""Exception hierarchy for Lottery Intelligence.

Every error raised by the library derives from :class:`LotteryIntelligenceError`
so callers (CLI, dashboard, scheduled jobs) can handle the whole family with a
single ``except`` while still branching on specific failure modes.

Errors carry an optional ``context`` mapping that ends up in the structured
logs, which keeps log lines diagnosable without string parsing.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class LotteryIntelligenceError(Exception):
    """Base class for all domain errors raised by Lottery Intelligence."""

    def __init__(self, message: str, *, context: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.context: dict[str, Any] = dict(context or {})

    def __str__(self) -> str:
        if not self.context:
            return self.message
        details = ", ".join(f"{key}={value!r}" for key, value in sorted(self.context.items()))
        return f"{self.message} ({details})"


class ConfigurationError(LotteryIntelligenceError):
    """Raised when configuration or the lottery catalog is missing or invalid."""


class UnknownLotteryError(ConfigurationError):
    """Raised when a lottery slug is not present in the catalog."""

    def __init__(self, slug: str, known: tuple[str, ...] = ()) -> None:
        context: dict[str, Any] = {"slug": slug}
        if known:
            context["known"] = ", ".join(known)
        super().__init__(f"Unknown lottery slug: {slug!r}", context=context)
        self.slug = slug


class InvalidDrawError(LotteryIntelligenceError):
    """Raised when a draw violates the rules of its lottery."""


class InvalidTicketError(LotteryIntelligenceError):
    """Raised when a player's ticket violates the rules of its lottery."""


class CollectorError(LotteryIntelligenceError):
    """Base class for data collection failures."""


class SourceUnavailableError(CollectorError):
    """Raised when a remote data source cannot be reached or returns an error."""


class ParseError(CollectorError):
    """Raised when a source payload cannot be parsed into a draw."""


class PersistenceError(LotteryIntelligenceError):
    """Raised when reading or writing draws in the database fails."""


class InsufficientDataError(LotteryIntelligenceError):
    """Raised when an analysis needs more draws than are available."""


class GenerationError(LotteryIntelligenceError):
    """Raised when a ticket cannot be generated for the requested constraints."""


__all__ = [
    "CollectorError",
    "ConfigurationError",
    "GenerationError",
    "InsufficientDataError",
    "InvalidDrawError",
    "InvalidTicketError",
    "LotteryIntelligenceError",
    "ParseError",
    "PersistenceError",
    "SourceUnavailableError",
    "UnknownLotteryError",
]
