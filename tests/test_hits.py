"""Tests for ticket-versus-history evaluation."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from lottery_intelligence.analytics.hits import HIT_COLUMNS, count_hits, evaluate_tickets
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.spec import LotterySpec, NumberRules
from lottery_intelligence.statistics.frames import draw_frame

DEMO_SPEC = LotterySpec(
    slug="demo",
    name="Demo",
    provider_slug="demo",
    numbers=NumberRules(minimum=1, maximum=10, draw_size=3, pick_size=3, digits=2),
    prize_tiers=(3, 2),
)


@pytest.fixture()
def frame() -> pd.DataFrame:
    draws = [
        Draw(lottery="demo", contest=1, draw_date=date(2020, 1, 1), numbers=(1, 2, 3)),
        Draw(lottery="demo", contest=2, draw_date=date(2020, 1, 8), numbers=(1, 2, 4)),
        Draw(lottery="demo", contest=3, draw_date=date(2020, 1, 15), numbers=(1, 5, 9)),
    ]
    return draw_frame(draws)


def test_count_hits_uses_sets_for_unordered_lotteries() -> None:
    assert count_hits([1, 2, 3], [3, 2, 1], DEMO_SPEC) == 3
    assert count_hits([1, 2, 3], [1, 5, 9], DEMO_SPEC) == 1
    assert count_hits([4, 6, 8], [1, 5, 9], DEMO_SPEC) == 0


def test_count_hits_is_positional_for_column_lotteries(
    super_sete: LotterySpec,
) -> None:
    draw = (1, 1, 9, 7, 2, 6, 0)
    assert count_hits((1, 2, 9, 7, 0, 6, 0), draw, super_sete) == 5
    # Same digits, different columns: a set-based count would be wrong here.
    assert count_hits((2, 1, 7, 9, 6, 0, 1), draw, super_sete) == 1


def test_evaluate_tickets_reports_best_hit(frame: pd.DataFrame) -> None:
    evaluation = evaluate_tickets([[1, 2, 3], [6, 7, 8]], frame, DEMO_SPEC)

    assert list(evaluation.columns) == list(HIT_COLUMNS)
    assert evaluation.loc[0, "best_hits"] == 3
    assert evaluation.loc[0, "best_contest"] == 1
    assert bool(evaluation.loc[0, "prize"]) is True
    assert evaluation.loc[1, "best_hits"] == 0
    assert pd.isna(evaluation.loc[1, "best_contest"])
    assert bool(evaluation.loc[1, "prize"]) is False


def test_evaluate_tickets_counts_checked_draws(frame: pd.DataFrame) -> None:
    evaluation = evaluate_tickets([[1, 2, 3]], frame, DEMO_SPEC)
    assert int(evaluation.loc[0, "draws_checked"]) == 3


def test_evaluate_tickets_with_empty_history() -> None:
    evaluation = evaluate_tickets([[1, 2, 3]], draw_frame([]), DEMO_SPEC)
    assert int(evaluation.loc[0, "best_hits"]) == 0
    assert pd.isna(evaluation.loc[0, "best_contest"])
