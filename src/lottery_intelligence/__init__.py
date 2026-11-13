"""Lottery Intelligence: statistical analysis of Brazilian lottery results.

The package is organised in layers with a single dependency direction:

``domain`` (rules) <- ``collectors`` / ``database`` <- ``statistics`` /
``analytics`` / ``generators`` <- ``app`` (dashboard) and ``cli``.

Nothing in ``domain`` imports I/O: the lottery rules are pure data, which keeps
them trivially testable and reusable by every other layer.

Warning:
    Lottery draws are independent random events. Every statistic produced by
    this project describes the *past* only. No frequency, pattern or model
    implemented here changes the probability of any valid combination.
"""

from __future__ import annotations

from .domain.draw import Draw, DrawKey
from .domain.registry import get_spec, list_specs, load_catalog
from .domain.spec import ExtraFieldSpec, LotterySpec, NumberOrder, NumberRules
from .exceptions import (
    CollectorError,
    ConfigurationError,
    GenerationError,
    InsufficientDataError,
    InvalidDrawError,
    LotteryIntelligenceError,
    ParseError,
    PersistenceError,
    SourceUnavailableError,
    UnknownLotteryError,
)

__version__ = "0.2.0"

__all__ = [
    "CollectorError",
    "ConfigurationError",
    "Draw",
    "DrawKey",
    "ExtraFieldSpec",
    "GenerationError",
    "InsufficientDataError",
    "InvalidDrawError",
    "LotteryIntelligenceError",
    "LotterySpec",
    "NumberOrder",
    "NumberRules",
    "ParseError",
    "PersistenceError",
    "SourceUnavailableError",
    "UnknownLotteryError",
    "__version__",
    "get_spec",
    "list_specs",
    "load_catalog",
]
