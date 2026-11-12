"""Tests for the lottery specification model."""

from __future__ import annotations

import math
from collections.abc import Mapping

import pytest
from pydantic import ValidationError

from lottery_intelligence.domain.spec import LotterySpec, NumberOrder, NumberRules
from lottery_intelligence.exceptions import InvalidDrawError


def test_mega_sena_rules(mega_sena: LotterySpec) -> None:
    assert mega_sena.slug == "mega-sena"
    assert mega_sena.name == "Mega-Sena"
    assert mega_sena.universe_size == 60
    assert mega_sena.draw_size == 6
    assert mega_sena.pick_size == 6
    assert mega_sena.numbers.digits == 2
    assert mega_sena.outcome_space == 50_063_860
    assert mega_sena.ticket_space == 50_063_860


@pytest.mark.parametrize(
    ("slug", "outcomes"),
    [
        ("mega-sena", 50_063_860),
        ("lotofacil", 3_268_760),
        ("quina", 24_040_016),
        ("dia-de-sorte", 2_629_575),
        ("super-sete", 10_000_000),
    ],
)
def test_known_outcome_spaces(catalog: Mapping[str, LotterySpec], slug: str, outcomes: int) -> None:
    assert catalog[slug].outcome_space == outcomes


def test_ticket_space_differs_from_outcome_space_when_pick_differs(
    catalog: Mapping[str, LotterySpec],
) -> None:
    timemania = catalog["timemania"]
    assert timemania.draw_size == 7
    assert timemania.pick_size == 10
    assert timemania.outcome_space == math.comb(80, 7)
    assert timemania.ticket_space == math.comb(80, 10)

    lotomania = catalog["lotomania"]
    assert lotomania.outcome_space == math.comb(100, 20)
    assert lotomania.ticket_space == math.comb(100, 50)


def test_double_draw_contest(catalog: Mapping[str, LotterySpec]) -> None:
    dupla = catalog["dupla-sena"]
    assert dupla.draws_per_contest == 2
    assert dupla.numbers_per_contest == 12
    assert dupla.outcome_space == math.comb(60, 6)


def test_expected_probability_per_number(catalog: Mapping[str, LotterySpec]) -> None:
    assert catalog["lotofacil"].probability_number_in_draw == pytest.approx(0.6)
    assert catalog["mega-sena"].probability_number_in_draw == pytest.approx(0.1)
    # Column lotteries: one independent digit per column.
    assert catalog["super-sete"].probability_number_in_draw == pytest.approx(0.1)


def test_validate_numbers_accepts_valid_combination(mega_sena: LotterySpec) -> None:
    assert mega_sena.validate_numbers([37, 14, 22, 30, 31, 6]) == (6, 14, 22, 30, 31, 37)


def test_validate_numbers_is_idempotent_for_sorted_input(mega_sena: LotterySpec) -> None:
    numbers = (1, 2, 3, 4, 5, 6)
    assert mega_sena.validate_numbers(numbers) == numbers


def test_validate_numbers_rejects_wrong_size(mega_sena: LotterySpec) -> None:
    with pytest.raises(InvalidDrawError, match="expected 6 numbers"):
        mega_sena.validate_numbers([1, 2, 3])


def test_validate_numbers_rejects_out_of_range(mega_sena: LotterySpec) -> None:
    with pytest.raises(InvalidDrawError, match="outside the range"):
        mega_sena.validate_numbers([1, 2, 3, 4, 5, 61])


def test_validate_numbers_rejects_zero_for_one_based_lottery(mega_sena: LotterySpec) -> None:
    with pytest.raises(InvalidDrawError):
        mega_sena.validate_numbers([0, 1, 2, 3, 4, 5])


def test_validate_numbers_rejects_duplicates(mega_sena: LotterySpec) -> None:
    with pytest.raises(InvalidDrawError, match="repeated"):
        mega_sena.validate_numbers([1, 1, 2, 3, 4, 5])


def test_lotomania_accepts_zero(catalog: Mapping[str, LotterySpec]) -> None:
    numbers = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19)
    assert catalog["lotomania"].validate_numbers(numbers) == numbers


def test_column_order_preserves_positions(catalog: Mapping[str, LotterySpec]) -> None:
    super_sete = catalog["super-sete"]
    assert super_sete.numbers.order is NumberOrder.COLUMN
    numbers = (1, 1, 9, 7, 2, 6, 0)
    assert super_sete.validate_numbers(numbers) == numbers
    assert super_sete.numbers.unique is False


def test_column_order_rejects_out_of_range_digit(catalog: Mapping[str, LotterySpec]) -> None:
    with pytest.raises(InvalidDrawError):
        catalog["super-sete"].validate_numbers((1, 1, 9, 7, 2, 6, 10))


def test_extra_fields_declared(catalog: Mapping[str, LotterySpec]) -> None:
    assert catalog["timemania"].extra_keys == ("time_coracao",)
    assert catalog["dia-de-sorte"].extra_keys == ("mes_sorte",)
    assert catalog["mega-sena"].extra_keys == ()


def test_format_numbers_uses_modality_padding(catalog: Mapping[str, LotterySpec]) -> None:
    assert catalog["mega-sena"].format_numbers([6, 14]) == "06 - 14"
    assert catalog["super-sete"].format_numbers([1, 9]) == "1 - 9"


def test_spec_is_frozen(mega_sena: LotterySpec) -> None:
    with pytest.raises(ValidationError):
        mega_sena.name = "Outra"  # type: ignore[misc]


def test_number_rules_reject_inverted_range() -> None:
    with pytest.raises(ValidationError, match="greater than minimum"):
        NumberRules(minimum=60, maximum=1, draw_size=6, pick_size=6)


def test_number_rules_reject_draw_larger_than_universe() -> None:
    with pytest.raises(ValidationError, match="exceeds universe"):
        NumberRules(minimum=1, maximum=10, draw_size=20, pick_size=10)


def test_number_rules_reject_column_order_with_unique_numbers() -> None:
    with pytest.raises(ValidationError, match="unique=false"):
        NumberRules(
            minimum=0,
            maximum=9,
            draw_size=7,
            pick_size=7,
            unique=True,
            order=NumberOrder.COLUMN,
            digits=1,
        )


def test_spec_rejects_unsorted_prize_tiers() -> None:
    with pytest.raises(ValidationError, match="descending"):
        LotterySpec(
            slug="x",
            name="X",
            provider_slug="x",
            numbers=NumberRules(minimum=1, maximum=10, draw_size=5, pick_size=5),
            prize_tiers=(3, 5, 4),
        )


def test_spec_rejects_prize_tier_above_draw_size() -> None:
    with pytest.raises(ValidationError, match="not compatible"):
        LotterySpec(
            slug="x",
            name="X",
            provider_slug="x",
            numbers=NumberRules(minimum=1, maximum=10, draw_size=5, pick_size=5),
            prize_tiers=(6, 5),
        )


def test_spec_rejects_invalid_slug() -> None:
    with pytest.raises(ValidationError):
        LotterySpec(
            slug="Mega Sena",
            name="Mega Sena",
            provider_slug="x",
            numbers=NumberRules(minimum=1, maximum=10, draw_size=5, pick_size=5),
        )


def test_spec_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        LotterySpec.model_validate(
            {
                "slug": "x",
                "name": "X",
                "provider_slug": "x",
                "numbers": {"minimum": 1, "maximum": 10, "draw_size": 5, "pick_size": 5},
                "unexpected": True,
            }
        )
