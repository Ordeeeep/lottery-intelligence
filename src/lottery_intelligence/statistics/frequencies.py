"""Frequency of each number: absolute, relative, expected and deviation.

The expected value comes from the lottery rules, not from the data: for ``D``
draws of ``k`` numbers out of ``N``, every number is expected ``D * k / N``
times. Showing it next to the observed count is what turns a frequency chart
into an honest comparison.
"""

from __future__ import annotations

import pandas as pd

from ..domain.spec import LotterySpec
from .frames import draw_count, require_columns

FREQUENCY_COLUMNS: tuple[str, ...] = (
    "number",
    "count",
    "percentage",
    "expected",
    "deviation",
    "ratio",
)


def frequency_table(frame: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    """Per-number counts for the whole history in ``frame``.

    Returns:
        One row per number in the modality's universe, with ``count``,
        ``percentage`` of all drawn numbers, ``expected`` count, ``deviation``
        (observed minus expected) and ``ratio`` (observed / expected).
    """
    require_columns(frame)
    draws = draw_count(frame)
    total = float(len(frame))

    counts: dict[int, int] = {}
    if not frame.empty:
        for value in frame["number"]:
            number = int(value)
            counts[number] = counts.get(number, 0) + 1

    expected = draws * spec.draw_size / spec.universe_size
    rows = []
    for number in spec.numbers.span:
        count = counts.get(number, 0)
        rows.append(
            {
                "number": number,
                "count": count,
                "percentage": (count / total * 100.0) if total else 0.0,
                "expected": expected,
                "deviation": count - expected,
                "ratio": (count / expected) if expected else 0.0,
            }
        )
    return pd.DataFrame(rows, columns=list(FREQUENCY_COLUMNS))


def ranking(frame: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    """Frequency table sorted from most to least drawn (ties by number)."""
    table = frequency_table(frame, spec)
    return table.sort_values(["count", "number"], ascending=[False, True], ignore_index=True)


def top_numbers(frame: pd.DataFrame, spec: LotterySpec, limit: int = 10) -> pd.DataFrame:
    """The ``limit`` most drawn numbers."""
    return ranking(frame, spec).head(limit).reset_index(drop=True)


def bottom_numbers(frame: pd.DataFrame, spec: LotterySpec, limit: int = 10) -> pd.DataFrame:
    """The ``limit`` least drawn numbers."""
    table = frequency_table(frame, spec)
    return (
        table.sort_values(["count", "number"], ascending=[True, True])
        .head(limit)
        .reset_index(drop=True)
    )


def position_table(frame: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    """Counts per ``(position, number)``.

    For unordered lotteries this is just the distribution of which slot a number
    occupied; for column lotteries (Super Sete) it is *the* meaningful frequency:
    how often each digit came up in each column.
    """
    require_columns(frame)
    counts: dict[tuple[int, int], int] = {}
    if not frame.empty:
        for position, number in zip(frame["position"], frame["number"], strict=True):
            key = (int(position), int(number))
            counts[key] = counts.get(key, 0) + 1

    rows = [
        {"position": position, "number": number, "count": counts.get((position, number), 0)}
        for position in range(spec.draw_size)
        for number in spec.numbers.span
    ]
    return pd.DataFrame(rows, columns=["position", "number", "count"])


def most_drawn_in_position(frame: pd.DataFrame, spec: LotterySpec, limit: int = 3) -> pd.DataFrame:
    """Top numbers per position (mainly useful for Super Sete)."""
    table = position_table(frame, spec)
    ordered = table.sort_values(
        ["position", "count", "number"], ascending=[True, False, True], ignore_index=True
    )
    return ordered.groupby("position", group_keys=False).head(limit).reset_index(drop=True)


__all__ = [
    "FREQUENCY_COLUMNS",
    "bottom_numbers",
    "frequency_table",
    "most_drawn_in_position",
    "position_table",
    "ranking",
    "top_numbers",
]
