"""Concrete strategies.

Each one changes *which* valid combinations are produced, never their probability.
All of them go through the same validation loop in :class:`BaseStrategy`, so a
generated ticket is always valid for the modality and never duplicated.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping
from typing import ClassVar

from ..domain.spec import LotterySpec, NumberOrder
from ..exceptions import GenerationError
from ..statistics.distributions import band_index
from .base import (
    BaseStrategy,
    TicketConstraints,
    TicketStats,
    _weighted_sample,
    choose_uniform,
    choose_weighted,
)

#: Fraction of the theoretical standard deviation used as the default sum window.
SUM_TOLERANCE = 0.75

#: Maximum tolerated run of consecutive numbers for the anti-clustering strategy.
MAX_RUN = 3


class RandomStrategy(BaseStrategy):
    """Uniform random tickets -- the reference every other strategy is compared to."""

    name: ClassVar[str] = "random"
    description: ClassVar[str] = "Combinações uniformes, equivalentes a um sorteio justo."

    def propose(self, rng: random.Random, constraints: TicketConstraints) -> tuple[int, ...]:
        return _uniform(rng, self.spec, constraints)


class FrequencyStrategy(BaseStrategy):
    """Samples numbers proportionally to their historical frequency.

    Historical frequency is a description of the past. This strategy reproduces the
    *past's* bias in the tickets; it does not make them more likely to win.
    """

    name: ClassVar[str] = "frequency"
    description: ClassVar[str] = "Pondera os números pela frequência histórica observada."
    requires_history: ClassVar[bool] = True

    def propose(self, rng: random.Random, constraints: TicketConstraints) -> tuple[int, ...]:
        weights = self.weights()
        if weights is None:
            return _uniform(rng, self.spec, constraints)
        if constraints.distinct and self.spec.numbers.order is NumberOrder.COLUMN:
            pool = list(self.spec.numbers.span)
            allowed = [n for n in pool if n not in constraints.excluded]
            scores = [
                w for n, w in zip(pool, weights, strict=True) if n not in constraints.excluded
            ]
            return tuple(_weighted_sample(rng, allowed, scores, self.spec.pick_size))
        return choose_weighted(rng, self.spec, weights)


class BalancedParityStrategy(BaseStrategy):
    """Keeps the even/odd split close to the universe's proportion."""

    name: ClassVar[str] = "balanced"
    description: ClassVar[str] = "Equilibra pares e ímpares na proporção do universo."

    def propose(self, rng: random.Random, constraints: TicketConstraints) -> tuple[int, ...]:
        spec = self.spec
        if spec.numbers.order is NumberOrder.COLUMN:
            return _uniform(rng, spec, constraints)
        pool = list(spec.numbers.span)
        evens = [number for number in pool if number % 2 == 0]
        odds = [number for number in pool if number % 2 != 0]
        target = round(spec.pick_size * len(evens) / len(pool))
        target = min(max(target, 0), spec.pick_size)
        if len(evens) < target or len(odds) < spec.pick_size - target:
            return _uniform(rng, spec, constraints)
        chosen = [*rng.sample(evens, target), *rng.sample(odds, spec.pick_size - target)]
        return tuple(sorted(chosen))


class BandSpreadStrategy(BaseStrategy):
    """Spreads picks across the numeric bands before filling the rest."""

    name: ClassVar[str] = "spread"
    description: ClassVar[str] = "Distribui as dezenas pelas faixas numéricas."

    def propose(self, rng: random.Random, constraints: TicketConstraints) -> tuple[int, ...]:
        spec = self.spec
        if spec.numbers.order is NumberOrder.COLUMN:
            return _uniform(rng, spec, constraints)
        bands = constraints.bands
        buckets: list[list[int]] = [[] for _ in range(bands)]
        for number in spec.numbers.span:
            buckets[band_index(number, spec, bands)].append(number)
        available = [index for index, bucket in enumerate(buckets) if bucket]
        if len(available) < min(spec.pick_size, bands):
            return _uniform(rng, spec, constraints)

        rng.shuffle(available)
        chosen = [rng.choice(buckets[band]) for band in available[: spec.pick_size]]
        pool = [number for number in spec.numbers.span if number not in chosen]
        needed = spec.pick_size - len(chosen)
        if needed > 0:
            if len(pool) < needed:
                return _uniform(rng, spec, constraints)
            chosen.extend(rng.sample(pool, needed))
        return tuple(sorted(chosen))


class SumBoundedStrategy(BaseStrategy):
    """Keeps the ticket sum inside a window around the theoretical mean.

    The window is mean +/- ``tolerance`` standard deviations of the sum of ``k``
    numbers sampled without replacement from the universe. If the user supplied
    explicit ``sum_min``/``sum_max``, those win.
    """

    name: ClassVar[str] = "sum"
    description: ClassVar[str] = "Mantém a soma das dezenas próxima da média teórica."

    def __init__(
        self,
        spec: LotterySpec,
        *,
        frequencies: Mapping[int, int] | None = None,
        tolerance: float = SUM_TOLERANCE,
    ) -> None:
        super().__init__(spec, frequencies=frequencies)
        self.tolerance = tolerance

    def expected_sum_window(self) -> tuple[float, float]:
        """Mean +/- tolerance * std of the ticket sum, under uniform sampling."""
        picks = self.spec.pick_size
        size = self.spec.universe_size
        mean = picks * (self.spec.numbers.minimum + self.spec.numbers.maximum) / 2.0
        variance = picks * (size + 1) * (size - picks) / 12.0
        deviation = math.sqrt(max(variance, 0.0))
        return mean - self.tolerance * deviation, mean + self.tolerance * deviation

    def propose(self, rng: random.Random, constraints: TicketConstraints) -> tuple[int, ...]:
        return _uniform(rng, self.spec, constraints)

    def accepts(
        self, numbers: tuple[int, ...], stats: TicketStats, constraints: TicketConstraints
    ) -> bool:
        if constraints.sum_min is not None or constraints.sum_max is not None:
            return True  # the generic constraint check already enforced it
        low, high = self.expected_sum_window()
        return low <= stats.total <= high


class AntiClusterStrategy(BaseStrategy):
    """Rejects very concentrated tickets: long runs or a single band."""

    name: ClassVar[str] = "anticluster"
    description: ClassVar[str] = "Evita sequências longas e jogos concentrados em uma faixa."

    def propose(self, rng: random.Random, constraints: TicketConstraints) -> tuple[int, ...]:
        return _uniform(rng, self.spec, constraints)

    def accepts(
        self, numbers: tuple[int, ...], stats: TicketStats, constraints: TicketConstraints
    ) -> bool:
        if stats.max_consecutive_run >= MAX_RUN:
            return False
        return stats.distinct_bands > 1


class CustomStrategy(BaseStrategy):
    """Random tickets honouring the user's required/excluded numbers and limits."""

    name: ClassVar[str] = "custom"
    description: ClassVar[str] = "Aplica as restrições informadas pelo usuário."

    def propose(self, rng: random.Random, constraints: TicketConstraints) -> tuple[int, ...]:
        spec = self.spec
        required = sorted(constraints.required)
        excluded = set(constraints.excluded)
        if len(required) > spec.pick_size:
            raise GenerationError(
                f"{spec.slug}: too many required numbers for a {spec.pick_size}-number ticket",
                context={"lottery": spec.slug, "required": required},
            )

        if spec.numbers.order is NumberOrder.COLUMN:
            allowed = [number for number in spec.numbers.span if number not in excluded]
            if not allowed:
                raise GenerationError(
                    f"{spec.slug}: every number was excluded",
                    context={"lottery": spec.slug},
                )
            if constraints.distinct:
                pool = [n for n in allowed if n not in required]
                chosen = [*required, *rng.sample(pool, spec.pick_size - len(required))]
                rng.shuffle(chosen)
                return tuple(chosen)
            values: list[int | None] = [None] * spec.pick_size
            positions = list(range(spec.pick_size))
            rng.shuffle(positions)
            for number, position in zip(required, positions, strict=False):
                values[position] = number
            for index, value in enumerate(values):
                if value is None:
                    values[index] = rng.choice(allowed)
            return tuple(int(value) for value in values if value is not None)

        pool = [
            number
            for number in spec.numbers.span
            if number not in constraints.required and number not in excluded
        ]
        needed = spec.pick_size - len(required)
        if needed > len(pool):
            raise GenerationError(
                f"{spec.slug}: not enough allowed numbers to fill the ticket",
                context={
                    "lottery": spec.slug,
                    "available": len(pool),
                    "needed": needed,
                },
            )
        chosen = rng.sample(pool, needed) if needed else []
        return tuple(sorted([*required, *chosen]))


#: Registry used by the CLI and by the comparison table.
STRATEGIES: dict[str, type[BaseStrategy]] = {
    strategy.name: strategy
    for strategy in (
        RandomStrategy,
        FrequencyStrategy,
        BalancedParityStrategy,
        BandSpreadStrategy,
        SumBoundedStrategy,
        AntiClusterStrategy,
        CustomStrategy,
    )
}


def available_strategies() -> list[str]:
    """Strategy names, in registry order."""
    return list(STRATEGIES)


def strategy_descriptions() -> dict[str, str]:
    """Human-readable description per strategy (used in help and reports)."""
    return {name: strategy.description for name, strategy in STRATEGIES.items()}


def build_strategy(
    name: str,
    spec: LotterySpec,
    *,
    frequencies: Mapping[int, int] | None = None,
) -> BaseStrategy:
    """Instantiate a strategy by name.

    Raises:
        GenerationError: if the name is unknown.
    """
    try:
        strategy_class = STRATEGIES[name]
    except KeyError:
        raise GenerationError(
            f"unknown strategy {name!r}",
            context={"strategy": name, "known": ", ".join(STRATEGIES)},
        ) from None
    return strategy_class(spec, frequencies=frequencies)


def requires_history(name: str) -> bool:
    """Whether a strategy needs historical frequencies to do something different."""
    strategy = STRATEGIES.get(name)
    return bool(getattr(strategy, "requires_history", False))


__all__ = [
    "MAX_RUN",
    "STRATEGIES",
    "SUM_TOLERANCE",
    "AntiClusterStrategy",
    "BalancedParityStrategy",
    "BandSpreadStrategy",
    "CustomStrategy",
    "FrequencyStrategy",
    "RandomStrategy",
    "SumBoundedStrategy",
    "available_strategies",
    "build_strategy",
    "requires_history",
    "strategy_descriptions",
]


def _uniform(
    rng: random.Random, spec: LotterySpec, constraints: TicketConstraints
) -> tuple[int, ...]:
    if constraints.distinct and spec.numbers.order is NumberOrder.COLUMN:
        pool = [n for n in spec.numbers.span if n not in constraints.excluded]
        return tuple(rng.sample(pool, spec.pick_size))
    return choose_uniform(rng, spec)
