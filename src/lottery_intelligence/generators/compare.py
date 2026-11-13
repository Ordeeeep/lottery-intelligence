"""Side-by-side comparison of generation strategies.

The comparison exists to show that strategies differ in *shape*, not in odds:
same number of games, same universe, different sums/parity/bands — and every row
includes the uniform random strategy as the reference.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from statistics import fmean, pstdev

import pandas as pd

from ..domain.spec import LotterySpec
from ..exceptions import GenerationError
from .base import GenerationRequest, TicketConstraints, TicketStats
from .strategies import STRATEGIES, build_strategy

COMPARISON_COLUMNS: tuple[str, ...] = (
    "strategy",
    "games",
    "unique",
    "mean_sum",
    "std_sum",
    "mean_evens",
    "mean_pairs",
    "mean_bands",
    "mean_max_run",
    "note",
)


def compare_strategies(
    spec: LotterySpec,
    *,
    games: int = 50,
    seed: int | None = 12345,
    strategies: Sequence[str] | None = None,
    frequencies: Mapping[int, int] | None = None,
    constraints: TicketConstraints | None = None,
    max_attempts_per_ticket: int = 20_000,
) -> pd.DataFrame:
    """Generate ``games`` tickets per strategy and compare their characteristics.

    Every strategy receives the *same seed*, so the comparison isolates the
    strategy's shape rather than luck of the draw.
    """
    names = list(strategies) if strategies is not None else list(STRATEGIES)
    request_constraints = constraints or TicketConstraints()
    rows: list[dict[str, object]] = []

    for name in names:
        try:
            strategy = build_strategy(name, spec, frequencies=frequencies)
            result = strategy.generate(
                GenerationRequest(
                    count=games,
                    seed=seed,
                    constraints=request_constraints,
                    max_attempts_per_ticket=max_attempts_per_ticket,
                )
            )
        except GenerationError as error:
            rows.append(_failed_row(name, error))
            continue
        stats = result.stats()
        rows.append(
            {
                "strategy": name,
                "games": len(stats),
                "unique": len({ticket.numbers for ticket in result.tickets}),
                "mean_sum": _mean(stats, "total"),
                "std_sum": _std(stats, "total"),
                "mean_evens": _mean(stats, "evens"),
                "mean_pairs": _mean(stats, "consecutive_pairs"),
                "mean_bands": _mean(stats, "distinct_bands"),
                "mean_max_run": _mean(stats, "max_consecutive_run"),
                "note": "",
            }
        )

    return pd.DataFrame(rows, columns=list(COMPARISON_COLUMNS))


def random_seed() -> int:
    """A fresh seed, so callers can record it and reproduce the run."""
    return random.SystemRandom().randrange(1, 2**31 - 1)


def _mean(stats: Sequence[TicketStats], field: str) -> float:
    values = [float(getattr(stat, field)) for stat in stats]
    return fmean(values) if values else 0.0


def _std(stats: Sequence[TicketStats], field: str) -> float:
    values = [float(getattr(stat, field)) for stat in stats]
    return pstdev(values) if len(values) > 1 else 0.0


def _failed_row(name: str, error: GenerationError) -> dict[str, object]:
    return {
        "strategy": name,
        "games": 0,
        "unique": 0,
        "mean_sum": 0.0,
        "std_sum": 0.0,
        "mean_evens": 0.0,
        "mean_pairs": 0.0,
        "mean_bands": 0.0,
        "mean_max_run": 0.0,
        "note": str(error)[:120],
    }


__all__ = ["COMPARISON_COLUMNS", "compare_strategies", "random_seed"]
