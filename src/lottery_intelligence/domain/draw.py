"""The ``Draw`` value object: one normalized contest result."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any, NamedTuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..exceptions import InvalidDrawError
from .spec import LotterySpec

#: Tolerated clock skew between the source and the local machine, in days.
FUTURE_TOLERANCE = timedelta(days=1)


class DrawKey(NamedTuple):
    """Natural identity of a draw.

    A contest can produce more than one draw (Dupla Sena), hence ``draw_index``.
    """

    lottery: str
    contest: int
    draw_index: int = 0

    def __str__(self) -> str:
        if self.draw_index == 0:
            return f"{self.lottery}#{self.contest}"
        return f"{self.lottery}#{self.contest}/{self.draw_index + 1}"


class Draw(BaseModel):
    """A single, already normalized lottery result.

    The model stores numbers in the canonical form of the modality (ascending,
    or positional for column lotteries). Structural validation happens here;
    rule validation against the catalog happens in :meth:`validate_against`.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    lottery: str = Field(min_length=1)
    contest: int = Field(ge=1)
    draw_index: int = Field(default=0, ge=0)
    draw_date: date
    numbers: tuple[int, ...] = Field(min_length=1)
    extras: Mapping[str, str] = Field(default_factory=dict)
    source: str = "unknown"
    source_url: str | None = None
    collected_at: datetime | None = None

    @field_validator("numbers", mode="before")
    @classmethod
    def _coerce_numbers(cls, value: Any) -> tuple[int, ...]:
        if isinstance(value, str | bytes):
            raise ValueError("numbers must be an iterable of integers, not a string")
        return tuple(int(item) for item in value)

    @field_validator("extras")
    @classmethod
    def _freeze_extras(cls, value: Mapping[str, str]) -> dict[str, str]:
        return {str(key): str(item).strip() for key, item in value.items()}

    @property
    def key(self) -> DrawKey:
        """Natural identity used for idempotent upserts."""
        return DrawKey(self.lottery, self.contest, self.draw_index)

    @property
    def numbers_sorted(self) -> tuple[int, ...]:
        """Numbers in ascending order, useful for display regardless of modality."""
        return tuple(sorted(self.numbers))

    def validate_against(self, spec: LotterySpec, *, today: date | None = None) -> Draw:
        """Check this draw against a :class:`LotterySpec`.

        Returns:
            The same draw, for chaining.

        Raises:
            InvalidDrawError: when any rule is violated.
        """
        if spec.slug != self.lottery:
            raise InvalidDrawError(
                f"draw belongs to {self.lottery!r}, not to {spec.slug!r}",
                context={"lottery": self.lottery, "expected": spec.slug},
            )
        if self.draw_index >= spec.draws_per_contest:
            raise InvalidDrawError(
                f"{spec.slug}: draw_index {self.draw_index} exceeds draws_per_contest "
                f"({spec.draws_per_contest})",
                context={"lottery": spec.slug, "contest": self.contest},
            )
        spec.validate_numbers(self.numbers, draw_index=self.draw_index)

        missing = set(spec.extra_keys) - set(self.extras)
        if missing:
            raise InvalidDrawError(
                f"{spec.slug}: missing extra fields {sorted(missing)}",
                context={
                    "lottery": spec.slug,
                    "contest": self.contest,
                    "extras": sorted(self.extras),
                },
            )
        unknown = set(self.extras) - set(spec.extra_keys)
        if unknown:
            raise InvalidDrawError(
                f"{spec.slug}: unexpected extra fields {sorted(unknown)}",
                context={"lottery": spec.slug, "contest": self.contest},
            )

        reference = today or date.today()
        if self.draw_date > reference + FUTURE_TOLERANCE:
            raise InvalidDrawError(
                f"{spec.slug}: draw date {self.draw_date} is in the future",
                context={"lottery": spec.slug, "contest": self.contest},
            )
        return self

    def to_record(self) -> dict[str, Any]:
        """Flat, JSON-friendly representation used by persistence and exports."""
        return {
            "lottery": self.lottery,
            "contest": self.contest,
            "draw_index": self.draw_index,
            "draw_date": self.draw_date.isoformat(),
            "numbers": ",".join(str(number) for number in self.numbers),
            "extras": dict(self.extras),
            "source": self.source,
            "source_url": self.source_url,
            "collected_at": self.collected_at.isoformat() if self.collected_at else None,
        }


__all__ = ["FUTURE_TOLERANCE", "Draw", "DrawKey"]
