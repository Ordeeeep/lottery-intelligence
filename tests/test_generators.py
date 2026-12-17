"""Generator tests: ticket validation, strategies, constraints and deduplication."""

from __future__ import annotations

import json
from collections.abc import Mapping

import pytest

from lottery_intelligence.domain.spec import LotterySpec, NumberRules
from lottery_intelligence.exceptions import GenerationError, InvalidTicketError
from lottery_intelligence.generators.base import (
    DISCLAIMER,
    GenerationRequest,
    TicketConstraints,
    ticket_stats,
)
from lottery_intelligence.generators.compare import COMPARISON_COLUMNS, compare_strategies
from lottery_intelligence.generators.strategies import (
    STRATEGIES,
    available_strategies,
    build_strategy,
)

DEMO_SPEC = LotterySpec(
    slug="demo",
    name="Demo",
    provider_slug="demo",
    numbers=NumberRules(minimum=1, maximum=10, draw_size=3, pick_size=3, digits=2),
    prize_tiers=(3, 2),
)

TINY_SPEC = LotterySpec(
    slug="tiny",
    name="Tiny",
    provider_slug="tiny",
    numbers=NumberRules(minimum=1, maximum=5, draw_size=2, pick_size=2, digits=1),
    prize_tiers=(2,),
)


# ------------------------------------------------------------ ticket validation


def test_validate_ticket_accepts_valid_ticket(mega_sena: LotterySpec) -> None:
    assert mega_sena.validate_ticket([37, 6, 14, 22, 30, 31]) == (6, 14, 22, 30, 31, 37)


def test_validate_ticket_rejects_wrong_size(mega_sena: LotterySpec) -> None:
    with pytest.raises(InvalidTicketError, match="expected 6 numbers"):
        mega_sena.validate_ticket([1, 2, 3])


def test_validate_ticket_rejects_duplicates(mega_sena: LotterySpec) -> None:
    with pytest.raises(InvalidTicketError, match="repeated"):
        mega_sena.validate_ticket([1, 1, 2, 3, 4, 5])


def test_validate_ticket_uses_pick_size_not_draw_size(catalog: Mapping[str, LotterySpec]) -> None:
    timemania = catalog["timemania"]
    assert timemania.draw_size == 7
    assert timemania.pick_size == 10
    ticket = tuple(range(1, 11))
    assert timemania.validate_ticket(ticket) == ticket


def test_validate_ticket_allows_repeats_for_column_lottery(
    catalog: Mapping[str, LotterySpec],
) -> None:
    super_sete = catalog["super-sete"]
    assert super_sete.validate_ticket((1, 1, 9, 7, 2, 6, 0)) == (1, 1, 9, 7, 2, 6, 0)


# ---------------------------------------------------------------- constraints


def test_constraints_reject_overlapping_required_and_excluded() -> None:
    constraints = TicketConstraints(required=frozenset({1}), excluded=frozenset({1}))
    with pytest.raises(GenerationError, match="both required and excluded"):
        constraints.validate(DEMO_SPEC)


def test_constraints_reject_too_many_required() -> None:
    constraints = TicketConstraints(required=frozenset({1, 2, 3, 4}))
    with pytest.raises(GenerationError, match="required numbers"):
        constraints.validate(DEMO_SPEC)


def test_constraints_reject_unknown_numbers() -> None:
    constraints = TicketConstraints(excluded=frozenset({99}))
    with pytest.raises(GenerationError, match="outside the universe"):
        constraints.validate(DEMO_SPEC)


def test_constraints_reject_inverted_sum() -> None:
    constraints = TicketConstraints(sum_min=20, sum_max=10)
    with pytest.raises(GenerationError, match="sum_min"):
        constraints.validate(DEMO_SPEC)


def test_constraints_reject_invalid_band_count() -> None:
    constraints = TicketConstraints(min_bands=5, bands=3)
    with pytest.raises(GenerationError, match="min_bands"):
        constraints.validate(DEMO_SPEC)


def test_empty_constraints_flag() -> None:
    assert TicketConstraints().is_empty
    assert not TicketConstraints(sum_min=10).is_empty


def test_request_rejects_zero_count() -> None:
    with pytest.raises(GenerationError, match="count must be"):
        GenerationRequest(count=0).validate(DEMO_SPEC)


# ---------------------------------------------------------------- ticket stats


def test_ticket_stats_hand_computed() -> None:
    stats = ticket_stats((1, 2, 3, 10), DEMO_SPEC)
    assert stats.total == 16
    assert stats.evens == 2
    assert stats.odds == 2
    assert stats.consecutive_pairs == 2
    assert stats.max_consecutive_run == 3
    assert stats.bands == (2, 1, 0, 0, 1)
    assert stats.distinct_bands == 3


# ------------------------------------------------------------------ strategies


def test_random_strategy_generates_valid_unique_tickets(mega_sena: LotterySpec) -> None:
    strategy = build_strategy("random", mega_sena)
    result = strategy.generate(GenerationRequest(count=5, seed=42))

    assert len(result.tickets) == 5
    assert len({ticket.numbers for ticket in result.tickets}) == 5
    for ticket in result.tickets:
        assert len(ticket.numbers) == mega_sena.pick_size
        assert ticket.validate_against(mega_sena) is ticket
        assert ticket.strategy == "random"


def test_same_seed_reproduces_the_same_tickets(mega_sena: LotterySpec) -> None:
    first = build_strategy("random", mega_sena).generate(GenerationRequest(count=3, seed=7))
    second = build_strategy("random", mega_sena).generate(GenerationRequest(count=3, seed=7))
    other = build_strategy("random", mega_sena).generate(GenerationRequest(count=3, seed=8))

    assert [ticket.numbers for ticket in first.tickets] == [
        ticket.numbers for ticket in second.tickets
    ]
    assert [ticket.numbers for ticket in first.tickets] != [
        ticket.numbers for ticket in other.tickets
    ]


def test_exhausted_space_raises_generation_error() -> None:
    strategy = build_strategy("random", TINY_SPEC)
    # Universe 1..5, pick 2 -> exactly 10 possible tickets.
    with pytest.raises(GenerationError, match="could not generate"):
        strategy.generate(GenerationRequest(count=11, seed=1, max_attempts_per_ticket=200))


def test_frequency_strategy_favours_the_weighted_number(mega_sena: LotterySpec) -> None:
    weights = dict.fromkeys(mega_sena.numbers.span, 0)
    weights[13] = 10_000
    strategy = build_strategy("frequency", mega_sena, frequencies=weights)

    result = strategy.generate(GenerationRequest(count=10, seed=3))

    with_13 = sum(1 for ticket in result.tickets if 13 in ticket.numbers)
    assert with_13 >= 9


def test_frequency_strategy_without_history_behaves_like_random(mega_sena: LotterySpec) -> None:
    strategy = build_strategy("frequency", mega_sena)
    result = strategy.generate(GenerationRequest(count=2, seed=5))
    assert len(result.tickets) == 2


def test_balanced_strategy_keeps_parity(mega_sena: LotterySpec) -> None:
    strategy = build_strategy("balanced", mega_sena)
    result = strategy.generate(GenerationRequest(count=20, seed=11))

    assert {ticket.evens for ticket in result.tickets} == {3}


def test_spread_strategy_uses_many_bands(mega_sena: LotterySpec) -> None:
    strategy = build_strategy("spread", mega_sena)
    result = strategy.generate(GenerationRequest(count=10, seed=13))

    for ticket in result.tickets:
        stats = ticket_stats(ticket.numbers, mega_sena)
        assert stats.distinct_bands >= 4


def test_sum_strategy_keeps_sums_near_the_mean(mega_sena: LotterySpec) -> None:
    strategy = build_strategy("sum", mega_sena)
    result = strategy.generate(GenerationRequest(count=20, seed=17))

    low, high = strategy.expected_sum_window()
    assert low < 183.0 < high
    for ticket in result.tickets:
        assert low <= ticket.total <= high


def test_sum_strategy_respects_explicit_window(mega_sena: LotterySpec) -> None:
    constraints = TicketConstraints(sum_min=100, sum_max=120)
    strategy = build_strategy("sum", mega_sena)
    result = strategy.generate(GenerationRequest(count=5, seed=19, constraints=constraints))

    for ticket in result.tickets:
        assert 100 <= ticket.total <= 120


def test_anticluster_avoids_long_runs(mega_sena: LotterySpec) -> None:
    strategy = build_strategy("anticluster", mega_sena)
    result = strategy.generate(GenerationRequest(count=15, seed=23))

    for ticket in result.tickets:
        stats = ticket_stats(ticket.numbers, mega_sena)
        assert stats.max_consecutive_run < 3
        assert stats.distinct_bands > 1


def test_custom_strategy_honours_required_and_excluded(mega_sena: LotterySpec) -> None:
    constraints = TicketConstraints(required=frozenset({5, 10}), excluded=frozenset({1, 2}))
    strategy = build_strategy("custom", mega_sena)
    result = strategy.generate(GenerationRequest(count=5, seed=29, constraints=constraints))

    for ticket in result.tickets:
        assert {5, 10} <= set(ticket.numbers)
        assert not {1, 2} & set(ticket.numbers)


def test_custom_strategy_handles_column_lottery(super_sete: LotterySpec) -> None:
    constraints = TicketConstraints(required=frozenset({9}))
    strategy = build_strategy("custom", super_sete)
    result = strategy.generate(GenerationRequest(count=5, seed=31, constraints=constraints))

    for ticket in result.tickets:
        assert len(ticket.numbers) == super_sete.pick_size
        assert 9 in ticket.numbers
        ticket.validate_against(super_sete)


def test_result_serializes_to_json(mega_sena: LotterySpec) -> None:
    result = build_strategy("random", mega_sena).generate(GenerationRequest(count=2, seed=37))
    payload = json.loads(json.dumps(result.as_dict(), ensure_ascii=False))
    assert payload["strategy"] == "random"
    assert payload["count"] == 2
    assert payload["disclaimer"] == DISCLAIMER
    assert len(payload["tickets"]) == 2
    assert payload["tickets"][0]["text"].count("-") == 5


def test_registry_exposes_every_strategy() -> None:
    names = available_strategies()
    assert set(names) == {
        "random",
        "frequency",
        "balanced",
        "spread",
        "sum",
        "anticluster",
        "custom",
    }
    assert set(STRATEGIES) == set(names)


def test_unknown_strategy_raises(mega_sena: LotterySpec) -> None:
    with pytest.raises(GenerationError, match="unknown strategy"):
        build_strategy("inexistente", mega_sena)


# ----------------------------------------------------------------- comparison


def test_compare_strategies_table(mega_sena: LotterySpec) -> None:
    table = compare_strategies(mega_sena, games=10, seed=41)

    assert list(table.columns) == list(COMPARISON_COLUMNS)
    assert len(table) == len(STRATEGIES)
    assert set(table["strategy"]) == set(STRATEGIES)
    reference = table[table["strategy"] == "random"].iloc[0]
    assert reference["games"] == 10
    assert reference["unique"] == 10
    assert table["games"].min() == 10, "no strategy should fail without constraints"


def test_compare_strategies_records_failures_without_crashing(mega_sena: LotterySpec) -> None:
    # Six required numbers fill the whole ticket: only one combination exists,
    # so asking for two distinct tickets must fail for every strategy.
    constraints = TicketConstraints(required=frozenset(range(1, 7)))
    table = compare_strategies(
        mega_sena,
        games=2,
        seed=43,
        constraints=constraints,
        max_attempts_per_ticket=300,
    )

    assert len(table) == len(STRATEGIES)
    assert set(table["games"]) == {0}
    assert table["note"].str.len().gt(0).all()


@pytest.mark.parametrize("strategy", available_strategies())
def test_distinct_columns(super_sete: LotterySpec, strategy: str) -> None:
    rules = TicketConstraints(distinct=True, excluded=frozenset({2, 5, 8}))
    generator = build_strategy(strategy, super_sete, frequencies=dict.fromkeys(range(10), 1))
    result = generator.generate(GenerationRequest(count=10, seed=42, constraints=rules))
    assert all(set(t.numbers) == {0, 1, 3, 4, 6, 7, 9} for t in result.tickets)
    assert super_sete.validate_ticket((7, 3, 2, 6, 8, 6, 0)) == (7, 3, 2, 6, 8, 6, 0)
