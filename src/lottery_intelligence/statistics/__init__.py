"""Descriptive statistics over historical draws.

Every function is a pure transformation of a long-format frame
``(lottery, contest, draw_index, draw_date, position, number)``, which keeps the
code agnostic to the modality:

* :mod:`~lottery_intelligence.statistics.frames` -- building and validating the frame.
* :mod:`~lottery_intelligence.statistics.frequencies` -- absolute/relative/expected frequency.
* :mod:`~lottery_intelligence.statistics.gaps` -- time since the last occurrence.
* :mod:`~lottery_intelligence.statistics.distributions` -- parity, bands, sums, sequences, repeats.
* :mod:`~lottery_intelligence.statistics.periods` -- windows and date ranges.

Pure functions, no database access: the caller passes a frame, which makes every
statistic easy to unit test with a handful of hand-built draws.
"""

from __future__ import annotations

from .distributions import (
    band_index,
    band_labels,
    band_summary,
    band_table,
    parity_summary,
    parity_table,
    repeats_summary,
    repeats_table,
    sequence_summary,
    sequence_table,
    sum_distribution,
    sum_summary,
    sum_table,
)
from .frames import (
    draw_count,
    draw_frame,
    draw_sequence,
    empty_frame,
    numbers_per_draw,
    ordered_draws,
    require_columns,
    with_seq,
)
from .frequencies import (
    bottom_numbers,
    frequency_table,
    most_drawn_in_position,
    position_table,
    ranking,
    top_numbers,
)
from .gaps import gap_summary, gap_table, is_overdue, most_delayed
from .periods import (
    filter_period,
    first_draws,
    last_draws,
    period_summary,
    split_at_contest,
)

__all__ = [
    "band_index",
    "band_labels",
    "band_summary",
    "band_table",
    "bottom_numbers",
    "draw_count",
    "draw_frame",
    "draw_sequence",
    "empty_frame",
    "filter_period",
    "first_draws",
    "frequency_table",
    "gap_summary",
    "gap_table",
    "is_overdue",
    "last_draws",
    "most_delayed",
    "most_drawn_in_position",
    "numbers_per_draw",
    "ordered_draws",
    "parity_summary",
    "parity_table",
    "period_summary",
    "position_table",
    "ranking",
    "repeats_summary",
    "repeats_table",
    "require_columns",
    "sequence_summary",
    "sequence_table",
    "split_at_contest",
    "sum_distribution",
    "sum_summary",
    "sum_table",
    "top_numbers",
    "with_seq",
]
