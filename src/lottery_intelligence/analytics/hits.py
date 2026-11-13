"""Compare generated tickets against real draws.

This answers "how would this ticket have done in the past?", which is a
*description*, not a forecast: hitting the top tier in the past draws says
nothing about the next one.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pandas as pd

from ..domain.spec import LotterySpec, NumberOrder
from ..statistics.frames import draw_sequence, require_columns

HIT_COLUMNS: tuple[str, ...] = (
    "ticket",
    "best_hits",
    "best_contest",
    "best_numbers",
    "draws_checked",
    "prize",
)


def count_hits(ticket: Sequence[int], draw_numbers: Sequence[int], spec: LotterySpec) -> int:
    """How many numbers of ``ticket`` appear in ``draw_numbers``.

    For column lotteries (Super Sete) a hit means the same digit in the same
    column, not merely the same digit somewhere in the draw.
    """
    if spec.numbers.order is NumberOrder.COLUMN:
        return sum(
            1
            for ticket_number, draw_number in zip(ticket, draw_numbers, strict=True)
            if ticket_number == draw_number
        )
    return len(set(ticket) & set(draw_numbers))


def evaluate_tickets(
    tickets: Sequence[Sequence[int]], frame: pd.DataFrame, spec: LotterySpec
) -> pd.DataFrame:
    """Best result of each ticket against every draw in ``frame``.

    Returns:
        One row per ticket, with the best hit count, the contest where it
        happened, and whether that hit falls in a prize tier.
    """
    require_columns(frame)
    draws = draw_sequence(frame)
    rows: list[dict[str, Any]] = []

    for index, ticket in enumerate(tickets):
        best_hits = 0
        best_contest: int | None = None
        best_numbers: tuple[int, ...] = ()
        for (contest, _draw_index), numbers in draws.items():
            hits = count_hits(ticket, numbers, spec)
            if hits > best_hits:
                best_hits = hits
                best_contest = contest
                best_numbers = tuple(numbers)
        rows.append(
            {
                "ticket": index,
                "best_hits": best_hits,
                "best_contest": best_contest,
                "best_numbers": best_numbers,
                "draws_checked": len(draws),
                "prize": best_hits in spec.prize_tiers,
            }
        )

    return pd.DataFrame(rows, columns=list(HIT_COLUMNS))


__all__ = ["HIT_COLUMNS", "count_hits", "evaluate_tickets"]
