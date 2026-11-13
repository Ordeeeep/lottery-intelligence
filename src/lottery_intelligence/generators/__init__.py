"""Ticket generation: strategies that build valid combinations.

Public API:

* :class:`~lottery_intelligence.generators.base.GeneratedTicket` -- a validated ticket.
* :class:`~lottery_intelligence.generators.base.TicketConstraints` -- user restrictions
  (required/excluded numbers, parity, sum window, band spread, consecutive runs).
* :func:`~lottery_intelligence.generators.strategies.build_strategy` -- registry of the
  seven strategies.
* :func:`~lottery_intelligence.generators.compare.compare_strategies` -- side-by-side
  comparison, always including the uniform random reference.

Every strategy samples from the same uniform space of valid combinations; they
only reshape *which* combinations are produced. None of them changes the
probability of winning, and every output carries that disclaimer.
"""

from __future__ import annotations

from .base import (
    DISCLAIMER,
    BaseStrategy,
    GeneratedTicket,
    GenerationRequest,
    GenerationResult,
    TicketConstraints,
    TicketStats,
    ticket_stats,
)
from .compare import COMPARISON_COLUMNS, compare_strategies, random_seed
from .strategies import (
    STRATEGIES,
    available_strategies,
    build_strategy,
    requires_history,
    strategy_descriptions,
)

__all__ = [
    "COMPARISON_COLUMNS",
    "DISCLAIMER",
    "STRATEGIES",
    "BaseStrategy",
    "GeneratedTicket",
    "GenerationRequest",
    "GenerationResult",
    "TicketConstraints",
    "TicketStats",
    "available_strategies",
    "build_strategy",
    "compare_strategies",
    "random_seed",
    "requires_history",
    "strategy_descriptions",
    "ticket_stats",
]
