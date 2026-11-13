"""Lottery specifications: the single source of truth for each modality.

A :class:`LotterySpec` describes *the rules* of a lottery (universe of numbers,
how many are drawn, how many the player picks, extra fields, prize tiers).
Everything else in the project -- collectors, validators, statistics,
generators, dashboard -- derives its behaviour from this object.

The catalog is declared as YAML under ``config/lotteries/`` and materialised
here by :mod:`lottery_intelligence.domain.registry`. Adding a new modality is a
matter of dropping one YAML file: no Python changes are required.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..exceptions import InvalidDrawError, InvalidTicketError


class NumberOrder(StrEnum):
    """How a combination is stored.

    ``ASCENDING`` is the usual lottery combination (unordered set of numbers).
    ``COLUMN`` is positional, as in Super Sete: the i-th value belongs to the
    i-th column and repeated digits across columns are legitimate.
    """

    ASCENDING = "ascending"
    COLUMN = "column"


class ExtraFieldKind(StrEnum):
    """Semantic type of a secondary field drawn alongside the numbers."""

    TEAM = "team"
    MONTH = "month"
    OTHER = "other"


class NumberRules(BaseModel):
    """Numeric structure of a lottery."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    minimum: int = Field(ge=0, description="Lowest number in the universe.")
    maximum: int = Field(ge=1, description="Highest number in the universe.")
    draw_size: int = Field(ge=1, description="How many numbers are drawn per draw.")
    pick_size: int = Field(ge=1, description="How many numbers the player marks per ticket.")
    unique: bool = True
    order: NumberOrder = NumberOrder.ASCENDING
    digits: int = Field(default=2, ge=1, le=3, description="Zero padding used when rendering.")

    @model_validator(mode="after")
    def _check_consistency(self) -> NumberRules:
        if self.maximum <= self.minimum:
            raise ValueError(
                f"maximum ({self.maximum}) must be greater than minimum ({self.minimum})"
            )
        if self.draw_size > self.universe_size:
            raise ValueError(
                f"draw_size ({self.draw_size}) exceeds universe size ({self.universe_size})"
            )
        if self.pick_size > self.universe_size:
            raise ValueError(
                f"pick_size ({self.pick_size}) exceeds universe size ({self.universe_size})"
            )
        if self.order is NumberOrder.COLUMN:
            if self.unique:
                raise ValueError("column-order lotteries must set unique=false")
            if self.draw_size != self.pick_size:
                raise ValueError("column-order lotteries must draw exactly one number per column")
        return self

    @property
    def universe_size(self) -> int:
        """Number of distinct values available (e.g. 60 for Mega-Sena)."""
        return self.maximum - self.minimum + 1

    @property
    def span(self) -> range:
        """The full numeric universe as a range."""
        return range(self.minimum, self.maximum + 1)

    def contains(self, number: int) -> bool:
        """Return whether ``number`` belongs to the universe."""
        return self.minimum <= number <= self.maximum

    def format(self, number: int) -> str:
        """Render a number with the padding conventional for the modality."""
        return f"{number:0{self.digits}d}"


class ExtraFieldSpec(BaseModel):
    """A field drawn together with the numbers (e.g. Time do Coração)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1)
    kind: ExtraFieldKind = ExtraFieldKind.OTHER


class LotterySpec(BaseModel):
    """Complete rule set of one lottery modality."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    name: str = Field(min_length=1)
    provider: str = "caixa"
    provider_slug: str = Field(min_length=1, description="Identifier used by the provider API.")
    official_url: str | None = None
    numbers: NumberRules
    draws_per_contest: int = Field(default=1, ge=1, le=4)
    prize_tiers: tuple[int, ...] = ()
    extras: tuple[ExtraFieldSpec, ...] = ()
    notes: str | None = None

    @field_validator("prize_tiers")
    @classmethod
    def _check_tiers(cls, tiers: tuple[int, ...]) -> tuple[int, ...]:
        if tuple(sorted(set(tiers), reverse=True)) != tiers:
            raise ValueError("prize_tiers must be unique and in descending order")
        return tiers

    @model_validator(mode="after")
    def _check_tiers_fit(self) -> LotterySpec:
        for tier in self.prize_tiers:
            if tier < 0 or tier > self.numbers.draw_size:
                raise ValueError(
                    f"prize tier {tier} is not compatible with draw_size {self.numbers.draw_size}"
                )
        keys = [extra.key for extra in self.extras]
        if len(keys) != len(set(keys)):
            raise ValueError("extras must have unique keys")
        return self

    # ------------------------------------------------------------------ sizes

    @property
    def universe_size(self) -> int:
        """Size of the numeric universe."""
        return self.numbers.universe_size

    @property
    def draw_size(self) -> int:
        """Numbers drawn per draw."""
        return self.numbers.draw_size

    @property
    def pick_size(self) -> int:
        """Numbers a player marks per ticket."""
        return self.numbers.pick_size

    @property
    def extra_keys(self) -> tuple[str, ...]:
        """Keys of the extra fields, in declaration order."""
        return tuple(extra.key for extra in self.extras)

    @property
    def numbers_per_contest(self) -> int:
        """Total numbers drawn in a contest (Dupla Sena draws twice)."""
        return self.numbers.draw_size * self.draws_per_contest

    @property
    def outcome_space(self) -> int:
        """Number of distinct possible draw results.

        This is the denominator of the probability of hitting the top prize with
        a single ticket, and the theoretical space the history is sampled from.
        """
        if self.numbers.order is NumberOrder.COLUMN:
            return int(self.universe_size**self.draw_size)
        return math.comb(self.universe_size, self.draw_size)

    @property
    def ticket_space(self) -> int:
        """Number of distinct tickets a player can hand in."""
        if self.numbers.order is NumberOrder.COLUMN:
            return int(self.universe_size**self.pick_size)
        return math.comb(self.universe_size, self.pick_size)

    @property
    def probability_number_in_draw(self) -> float:
        """Probability that a given number appears in one draw.

        For unordered lotteries every number has ``draw_size / universe_size``
        chance; for column lotteries each column is an independent digit with
        ``1 / universe_size`` chance.
        """
        if self.numbers.order is NumberOrder.COLUMN:
            return 1.0 / self.universe_size
        return self.draw_size / self.universe_size

    # ------------------------------------------------------------- validation

    def canonicalize(self, numbers: Iterable[int]) -> tuple[int, ...]:
        """Return numbers in the canonical storage order for this modality."""
        values = tuple(numbers)
        if self.numbers.order is NumberOrder.COLUMN:
            return values
        return tuple(sorted(values))

    def validate_numbers(self, numbers: Sequence[int], *, draw_index: int = 0) -> tuple[int, ...]:
        """Validate a combination against the rules and return it canonicalized.

        Raises:
            InvalidDrawError: if size, range or uniqueness is violated.
        """
        values = tuple(numbers)
        expected = self.numbers.draw_size
        if len(values) != expected:
            raise InvalidDrawError(
                f"{self.slug}: expected {expected} numbers, got {len(values)}",
                context={"lottery": self.slug, "numbers": values, "draw_index": draw_index},
            )
        outside = [value for value in values if not self.numbers.contains(value)]
        if outside:
            raise InvalidDrawError(
                f"{self.slug}: numbers outside the range "
                f"{self.numbers.minimum}-{self.numbers.maximum}",
                context={"lottery": self.slug, "invalid": outside},
            )
        if self.numbers.unique and len(set(values)) != expected:
            repeated = sorted({value for value in values if values.count(value) > 1})
            raise InvalidDrawError(
                f"{self.slug}: repeated numbers are not allowed",
                context={"lottery": self.slug, "repeated": repeated},
            )
        return self.canonicalize(values)

    def format_numbers(self, numbers: Sequence[int], *, separator: str = " - ") -> str:
        """Render a combination using the modality padding."""
        return separator.join(self.numbers.format(number) for number in numbers)

    def validate_ticket(self, numbers: Sequence[int]) -> tuple[int, ...]:
        """Validate a player's ticket (``pick_size`` numbers) and canonicalize it.

        Different from :meth:`validate_numbers`, which validates what was drawn.
        Lotomania (50 picks), Timemania (10 picks) and Super Sete (one digit per
        column) only make sense here.

        Raises:
            InvalidTicketError: if size, range or uniqueness is violated.
        """
        values = tuple(numbers)
        expected = self.numbers.pick_size
        if len(values) != expected:
            raise InvalidTicketError(
                f"{self.slug}: expected {expected} numbers, got {len(values)}",
                context={"lottery": self.slug, "numbers": values},
            )
        outside = [value for value in values if not self.numbers.contains(value)]
        if outside:
            raise InvalidTicketError(
                f"{self.slug}: numbers outside the range "
                f"{self.numbers.minimum}-{self.numbers.maximum}",
                context={"lottery": self.slug, "invalid": outside},
            )
        if self.numbers.unique and len(set(values)) != expected:
            repeated = sorted({value for value in values if values.count(value) > 1})
            raise InvalidTicketError(
                f"{self.slug}: repeated numbers are not allowed",
                context={"lottery": self.slug, "repeated": repeated},
            )
        return self.canonicalize(values)


__all__ = [
    "ExtraFieldKind",
    "ExtraFieldSpec",
    "LotterySpec",
    "NumberOrder",
    "NumberRules",
]
