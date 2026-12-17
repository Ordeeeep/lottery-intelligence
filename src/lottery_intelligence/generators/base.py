"""Generation building blocks: constraints, sampling, tickets and the strategy base.

Honesty rule enforced here: **every strategy draws from the same uniform space of
valid combinations**. Strategies only reshape *which* combinations appear; none of
them changes the probability of winning, and the public output says so.
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..domain.spec import LotterySpec, NumberOrder
from ..exceptions import GenerationError, InvalidTicketError
from ..logging import get_logger
from ..statistics.distributions import band_index

_LOG = get_logger(__name__)

#: Printed next to every generated ticket set.
DISCLAIMER = (
    "Sorteios são eventos aleatórios e independentes: nenhuma estratégia aumenta a "
    "probabilidade de ganhar em relação a qualquer outra combinação válida."
)

#: Default number of numeric bands used by band-aware strategies.
DEFAULT_BANDS = 5


@dataclass(frozen=True)
class TicketConstraints:
    """User-defined restrictions applied to every generated ticket."""

    evens_min: int | None = None
    evens_max: int | None = None
    sum_min: int | None = None
    sum_max: int | None = None
    min_bands: int | None = None
    max_consecutive_run: int | None = None
    required: frozenset[int] = frozenset()
    excluded: frozenset[int] = frozenset()
    bands: int = DEFAULT_BANDS
    distinct: bool = False

    @property
    def is_empty(self) -> bool:
        """Whether no restriction at all was requested."""
        return not any(
            (
                self.evens_min is not None,
                self.evens_max is not None,
                self.sum_min is not None,
                self.sum_max is not None,
                self.min_bands is not None,
                self.max_consecutive_run is not None,
                self.required,
                self.excluded,
                self.distinct,
            )
        )

    def validate(self, spec: LotterySpec) -> None:
        """Reject constraints that are impossible or contradictory.

        Raises:
            GenerationError: with a message explaining what cannot be satisfied.
        """
        pool = set(spec.numbers.span)
        unknown = (self.required | self.excluded) - pool
        if unknown:
            raise GenerationError(
                f"{spec.slug}: numbers outside the universe in constraints",
                context={"lottery": spec.slug, "invalid": sorted(unknown)},
            )
        if self.distinct and len(pool - self.excluded) < spec.pick_size:
            raise GenerationError(f"Deixe pelo menos {spec.pick_size} valores disponíveis.")
        overlap = self.required & self.excluded
        if overlap:
            raise GenerationError(
                f"{spec.slug}: the same number is both required and excluded",
                context={"lottery": spec.slug, "numbers": sorted(overlap)},
            )
        if len(self.required) > spec.pick_size:
            raise GenerationError(
                f"{spec.slug}: {len(self.required)} required numbers, "
                f"but a ticket has {spec.pick_size}",
                context={"lottery": spec.slug},
            )
        if self.evens_min is not None and self.evens_min < 0:
            raise GenerationError(f"{spec.slug}: evens_min must be >= 0")
        if self.evens_max is not None and self.evens_max > spec.pick_size:
            raise GenerationError(f"{spec.slug}: evens_max must be <= pick_size ({spec.pick_size})")
        if (
            self.evens_min is not None
            and self.evens_max is not None
            and self.evens_min > self.evens_max
        ):
            raise GenerationError(f"{spec.slug}: evens_min must be <= evens_max")
        if self.sum_min is not None and self.sum_max is not None and self.sum_min > self.sum_max:
            raise GenerationError(f"{spec.slug}: sum_min must be <= sum_max")
        if self.min_bands is not None:
            limit = min(self.bands, spec.pick_size)
            if self.min_bands < 1 or self.min_bands > limit:
                raise GenerationError(
                    f"{spec.slug}: min_bands must be between 1 and {limit}",
                    context={"lottery": spec.slug, "bands": self.bands},
                )
        if self.bands < 1:
            raise GenerationError(f"{spec.slug}: bands must be >= 1")


@dataclass(frozen=True)
class GenerationRequest:
    """What to generate, with what randomness and under which constraints."""

    count: int = 1
    seed: int | None = None
    constraints: TicketConstraints = field(default_factory=TicketConstraints)
    max_attempts_per_ticket: int = 20_000

    def validate(self, spec: LotterySpec) -> None:
        """Check the request against the modality rules."""
        if self.count < 1:
            raise GenerationError(
                f"{spec.slug}: count must be >= 1", context={"lottery": spec.slug}
            )
        if self.max_attempts_per_ticket < 1:
            raise GenerationError(f"{spec.slug}: max_attempts_per_ticket must be >= 1")
        self.constraints.validate(spec)


class GeneratedTicket(BaseModel):
    """A valid ticket produced by a strategy."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    lottery: str = Field(min_length=1)
    numbers: tuple[int, ...] = Field(min_length=1)
    strategy: str = Field(min_length=1)
    seed: int | None = None

    @field_validator("numbers", mode="before")
    @classmethod
    def _coerce_numbers(cls, value: Any) -> tuple[int, ...]:
        if isinstance(value, str | bytes):
            raise ValueError("numbers must be an iterable of integers, not a string")
        return tuple(int(item) for item in value)

    @property
    def total(self) -> int:
        """Sum of the ticket numbers."""
        return sum(self.numbers)

    @property
    def evens(self) -> int:
        """How many even numbers the ticket has."""
        return sum(1 for number in self.numbers if number % 2 == 0)

    @property
    def odds(self) -> int:
        """How many odd numbers the ticket has."""
        return len(self.numbers) - self.evens

    def validate_against(self, spec: LotterySpec) -> GeneratedTicket:
        """Check the ticket against the catalog rules.

        Raises:
            InvalidTicketError: when size, range or uniqueness is violated.
        """
        if spec.slug != self.lottery:
            raise InvalidTicketError(
                f"ticket belongs to {self.lottery!r}, not to {spec.slug!r}",
                context={"lottery": self.lottery, "expected": spec.slug},
            )
        spec.validate_ticket(self.numbers)
        return self

    def as_text(self, spec: LotterySpec, *, separator: str = " - ") -> str:
        """Render the numbers with the modality padding."""
        return spec.format_numbers(self.numbers, separator=separator)

    def to_record(self, spec: LotterySpec) -> dict[str, Any]:
        """JSON-friendly representation, including derived statistics."""
        stats = ticket_stats(self.numbers, spec)
        return {
            "numbers": list(self.numbers),
            "text": self.as_text(spec),
            "sum": stats.total,
            "evens": stats.evens,
            "odds": stats.odds,
            "distinct_bands": stats.distinct_bands,
            "strategy": self.strategy,
        }


@dataclass(frozen=True)
class TicketStats:
    """Descriptive characteristics of one ticket (used to compare strategies)."""

    total: int
    evens: int
    odds: int
    bands: tuple[int, ...]
    consecutive_pairs: int
    max_consecutive_run: int
    distinct_bands: int


@dataclass(frozen=True)
class GenerationResult:
    """Tickets produced by one strategy, plus how much work it took."""

    strategy: str
    seed: int | None
    spec: LotterySpec
    tickets: tuple[GeneratedTicket, ...]
    attempts: int

    def stats(self) -> list[TicketStats]:
        """Statistics for each ticket, in order."""
        return [ticket_stats(ticket.numbers, self.spec) for ticket in self.tickets]

    def as_dict(self) -> dict[str, Any]:
        """JSON-friendly payload for the CLI and future API."""
        return {
            "lottery": self.spec.slug,
            "name": self.spec.name,
            "strategy": self.strategy,
            "seed": self.seed,
            "count": len(self.tickets),
            "attempts": self.attempts,
            "disclaimer": DISCLAIMER,
            "tickets": [ticket.to_record(self.spec) for ticket in self.tickets],
        }


# ------------------------------------------------------------------ statistics


def ticket_stats(
    numbers: Sequence[int], spec: LotterySpec, *, bands: int = DEFAULT_BANDS
) -> TicketStats:
    """Compute the descriptive characteristics of a ticket."""
    values = list(numbers)
    evens = sum(1 for number in values if number % 2 == 0)
    band_counts = [0] * bands
    for number in values:
        band_counts[band_index(number, spec, bands)] += 1
    ordered = sorted(set(values))
    pairs = sum(1 for low, high in pairwise(ordered) if high - low == 1)
    run = 1
    longest = 1 if ordered else 0
    for low, high in pairwise(ordered):
        if high - low == 1:
            run += 1
            longest = max(longest, run)
        else:
            run = 1
    return TicketStats(
        total=sum(values),
        evens=evens,
        odds=len(values) - evens,
        bands=tuple(band_counts),
        consecutive_pairs=pairs,
        max_consecutive_run=longest,
        distinct_bands=sum(1 for count in band_counts if count > 0),
    )


# -------------------------------------------------------------------- sampling


def choose_uniform(rng: random.Random, spec: LotterySpec) -> tuple[int, ...]:
    """One uniformly random, valid ticket."""
    pool = list(spec.numbers.span)
    if spec.numbers.order is NumberOrder.COLUMN:
        return tuple(rng.choice(pool) for _ in range(spec.pick_size))
    return tuple(sorted(rng.sample(pool, spec.pick_size)))


def choose_weighted(
    rng: random.Random, spec: LotterySpec, weights: Sequence[float]
) -> tuple[int, ...]:
    """One ticket whose numbers are sampled proportionally to ``weights``."""
    pool = list(spec.numbers.span)
    if len(weights) != len(pool):
        raise GenerationError(
            f"{spec.slug}: weights must have one entry per number in the universe",
            context={"lottery": spec.slug, "universe": len(pool), "weights": len(weights)},
        )
    if spec.numbers.order is NumberOrder.COLUMN:
        return tuple(_weighted_choice(rng, pool, weights) for _ in range(spec.pick_size))
    chosen = _weighted_sample(rng, pool, weights, spec.pick_size)
    return tuple(sorted(chosen))


def _weighted_choice(rng: random.Random, items: Sequence[int], weights: Sequence[float]) -> int:
    index = _weighted_index(rng, weights)
    return items[index]


def _weighted_index(rng: random.Random, weights: Sequence[float]) -> int:
    total = float(sum(weights))
    if total <= 0:
        return rng.randrange(len(weights))
    threshold = rng.random() * total
    cumulative = 0.0
    for index, weight in enumerate(weights):
        cumulative += max(float(weight), 0.0)
        if threshold <= cumulative:
            return index
    return len(weights) - 1


def _weighted_sample(
    rng: random.Random, items: Sequence[int], weights: Sequence[float], count: int
) -> list[int]:
    pool = list(items)
    remaining = [max(float(weight), 0.0) for weight in weights]
    chosen: list[int] = []
    for _ in range(count):
        index = _weighted_index(rng, remaining)
        chosen.append(pool.pop(index))
        remaining.pop(index)
    return chosen


# ------------------------------------------------------------------- strategies


class BaseStrategy(ABC):
    """Shared sampling/validation loop; subclasses only propose candidates."""

    name: ClassVar[str] = "base"
    description: ClassVar[str] = ""
    #: Whether the strategy needs historical frequencies to behave differently.
    requires_history: ClassVar[bool] = False

    def __init__(self, spec: LotterySpec, *, frequencies: Mapping[int, int] | None = None) -> None:
        self.spec = spec
        self._frequencies = dict(frequencies or {})

    @property
    def has_history(self) -> bool:
        """Whether historical frequencies were provided."""
        return bool(self._frequencies)

    def weights(self) -> list[float] | None:
        """Observed counts with Laplace smoothing, aligned to the universe."""
        if not self._frequencies:
            return None
        return [self._frequencies.get(number, 0) + 1.0 for number in self.spec.numbers.span]

    @abstractmethod
    def propose(self, rng: random.Random, constraints: TicketConstraints) -> tuple[int, ...]:
        """Produce a candidate ticket (not necessarily accepted)."""
        raise NotImplementedError

    def accepts(
        self,
        _numbers: tuple[int, ...],
        _stats: TicketStats,
        _constraints: TicketConstraints,
    ) -> bool:
        """Strategy-specific rejection rule, applied after generic constraints."""
        return True

    def generate(self, request: GenerationRequest) -> GenerationResult:
        """Generate ``request.count`` distinct, valid tickets.

        Raises:
            GenerationError: when the constraints cannot be satisfied.
        """
        request.validate(self.spec)
        rng = random.Random(request.seed)
        tickets: list[GeneratedTicket] = []
        seen: set[tuple[int, ...]] = set()
        attempts = 0

        while len(tickets) < request.count:
            produced = False
            for _ in range(request.max_attempts_per_ticket):
                attempts += 1
                try:
                    candidate = self.spec.validate_ticket(self.propose(rng, request.constraints))
                except InvalidTicketError:
                    continue
                if request.constraints.distinct and len(set(candidate)) != len(candidate):
                    continue
                if candidate in seen:
                    continue
                stats = ticket_stats(candidate, self.spec, bands=request.constraints.bands)
                if not _matches_constraints(candidate, stats, request.constraints):
                    continue
                if not self.accepts(candidate, stats, request.constraints):
                    continue
                seen.add(candidate)
                tickets.append(
                    GeneratedTicket(
                        lottery=self.spec.slug,
                        numbers=candidate,
                        strategy=self.name,
                        seed=request.seed,
                    )
                )
                produced = True
                break
            if not produced:
                raise GenerationError(
                    f"{self.spec.slug}: could not generate {request.count} distinct "
                    f"ticket(s) with strategy {self.name!r} after {attempts} attempts",
                    context={
                        "lottery": self.spec.slug,
                        "strategy": self.name,
                        "count": request.count,
                        "generated": len(tickets),
                        "attempts": attempts,
                        "constraints": _describe(request.constraints),
                    },
                )

        _LOG.debug(
            "tickets generated",
            extra={
                "context": {
                    "lottery": self.spec.slug,
                    "strategy": self.name,
                    "count": len(tickets),
                    "attempts": attempts,
                }
            },
        )
        return GenerationResult(
            strategy=self.name,
            seed=request.seed,
            spec=self.spec,
            tickets=tuple(tickets),
            attempts=attempts,
        )


def _matches_constraints(
    numbers: tuple[int, ...], stats: TicketStats, constraints: TicketConstraints
) -> bool:
    if constraints.required and not constraints.required.issubset(numbers):
        return False
    if constraints.excluded and constraints.excluded.intersection(numbers):
        return False
    if constraints.evens_min is not None and stats.evens < constraints.evens_min:
        return False
    if constraints.evens_max is not None and stats.evens > constraints.evens_max:
        return False
    if constraints.sum_min is not None and stats.total < constraints.sum_min:
        return False
    if constraints.sum_max is not None and stats.total > constraints.sum_max:
        return False
    if constraints.min_bands is not None and stats.distinct_bands < constraints.min_bands:
        return False
    return not (
        constraints.max_consecutive_run is not None
        and stats.max_consecutive_run > constraints.max_consecutive_run
    )


def _describe(constraints: TicketConstraints) -> dict[str, Any]:
    return {
        "evens": [constraints.evens_min, constraints.evens_max],
        "sum": [constraints.sum_min, constraints.sum_max],
        "min_bands": constraints.min_bands,
        "max_consecutive_run": constraints.max_consecutive_run,
        "required": sorted(constraints.required),
        "distinct": constraints.distinct,
        "excluded": sorted(constraints.excluded),
    }


__all__ = [
    "DEFAULT_BANDS",
    "DISCLAIMER",
    "BaseStrategy",
    "GeneratedTicket",
    "GenerationRequest",
    "GenerationResult",
    "TicketConstraints",
    "TicketStats",
    "choose_uniform",
    "choose_weighted",
    "ticket_stats",
]
