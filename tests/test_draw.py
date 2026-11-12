"""Tests for the Draw value object."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from lottery_intelligence.domain.draw import Draw, DrawKey
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import InvalidDrawError


def test_draw_key_identity(mega_draw: Draw) -> None:
    assert mega_draw.key == DrawKey("mega-sena", 3084, 0)
    assert str(mega_draw.key) == "mega-sena#3084"


def test_draw_key_renders_draw_index_for_double_draws() -> None:
    assert str(DrawKey("dupla-sena", 3031, 1)) == "dupla-sena#3031/2"


def test_numbers_are_coerced_to_integers() -> None:
    draw = Draw(lottery="x", contest=1, draw_date=date(2020, 1, 1), numbers=("01", "02"))
    assert draw.numbers == (1, 2)


def test_numbers_sorted_is_available_for_display() -> None:
    draw = Draw(lottery="x", contest=1, draw_date=date(2020, 1, 1), numbers=(9, 1, 5))
    assert draw.numbers_sorted == (1, 5, 9)
    assert draw.numbers == (9, 1, 5)


def test_extras_are_trimmed() -> None:
    draw = Draw(
        lottery="timemania",
        contest=1,
        draw_date=date(2020, 1, 1),
        numbers=(1, 2, 3, 4, 5, 6, 7),
        extras={"time_coracao": "  GUARANI /SP  "},
    )
    assert draw.extras == {"time_coracao": "GUARANI /SP"}


def test_draw_is_frozen(mega_draw: Draw) -> None:
    with pytest.raises(ValidationError):
        mega_draw.contest = 1  # type: ignore[misc]


def test_validate_against_accepts_matching_spec(mega_draw: Draw, mega_sena: LotterySpec) -> None:
    assert mega_draw.validate_against(mega_sena, today=date(2026, 11, 12)) is mega_draw


def test_validate_against_rejects_other_lottery(mega_draw: Draw, timemania: LotterySpec) -> None:
    with pytest.raises(InvalidDrawError, match="belongs to"):
        mega_draw.validate_against(timemania)


def test_validate_against_rejects_wrong_size(mega_sena: LotterySpec) -> None:
    draw = Draw(lottery="mega-sena", contest=1, draw_date=date(2020, 1, 1), numbers=(1, 2, 3))
    with pytest.raises(InvalidDrawError, match="expected 6 numbers"):
        draw.validate_against(mega_sena)


def test_validate_against_rejects_draw_index_above_limit(
    catalog: Mapping[str, LotterySpec],
) -> None:
    dupla = catalog["dupla-sena"]
    draw = Draw(
        lottery="dupla-sena",
        contest=1,
        draw_index=2,
        draw_date=date(2020, 1, 1),
        numbers=(1, 2, 3, 4, 5, 6),
    )
    with pytest.raises(InvalidDrawError, match="draw_index"):
        draw.validate_against(dupla)


def test_validate_against_requires_declared_extras(
    timemania: LotterySpec,
) -> None:
    draw = Draw(
        lottery="timemania",
        contest=1,
        draw_date=date(2020, 1, 1),
        numbers=(1, 2, 3, 4, 5, 6, 7),
    )
    with pytest.raises(InvalidDrawError, match="missing extra fields"):
        draw.validate_against(timemania)


def test_validate_against_rejects_undeclared_extras(mega_sena: LotterySpec) -> None:
    draw = Draw(
        lottery="mega-sena",
        contest=1,
        draw_date=date(2020, 1, 1),
        numbers=(1, 2, 3, 4, 5, 6),
        extras={"mes_sorte": "Janeiro"},
    )
    with pytest.raises(InvalidDrawError, match="unexpected extra fields"):
        draw.validate_against(mega_sena)


def test_validate_against_rejects_future_draw_date(mega_sena: LotterySpec) -> None:
    draw = Draw(
        lottery="mega-sena",
        contest=1,
        draw_date=date(2026, 12, 31),
        numbers=(1, 2, 3, 4, 5, 6),
    )
    with pytest.raises(InvalidDrawError, match="future"):
        draw.validate_against(mega_sena, today=date(2026, 11, 12))


def test_validate_against_tolerates_small_clock_skew(mega_sena: LotterySpec) -> None:
    draw = Draw(
        lottery="mega-sena",
        contest=1,
        draw_date=date(2026, 11, 13),
        numbers=(1, 2, 3, 4, 5, 6),
    )
    draw.validate_against(mega_sena, today=date(2026, 11, 12))


def test_to_record_is_json_friendly(mega_draw: Draw) -> None:
    record = mega_draw.to_record()
    assert record["numbers"] == "6,14,22,30,31,37"
    assert record["draw_date"] == "2026-11-10"
    assert record["draw_index"] == 0
    assert record["extras"] == {}


def test_to_record_serializes_collected_at() -> None:
    draw = Draw(
        lottery="mega-sena",
        contest=1,
        draw_date=date(2020, 1, 1),
        numbers=(1, 2, 3, 4, 5, 6),
        collected_at=datetime(2024, 5, 1, 12, 30, tzinfo=UTC),
    )
    assert draw.to_record()["collected_at"] == "2024-05-01T12:30:00+00:00"


def test_contest_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        Draw(lottery="x", contest=0, draw_date=date(2020, 1, 1), numbers=(1,))


def test_numbers_must_not_be_a_string() -> None:
    with pytest.raises(ValidationError):
        Draw(lottery="x", contest=1, draw_date=date(2020, 1, 1), numbers="123456")
