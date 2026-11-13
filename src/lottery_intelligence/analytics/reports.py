"""Report assembly: one object with every analysis of a lottery history.

``statistics`` answers "what does the data look like?"; this module decides what
belongs in a report and in which order, so the CLI and the dashboard render the
same numbers.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import numpy as np
import pandas as pd

from ..domain.draw import Draw
from ..domain.spec import LotterySpec
from ..exceptions import InsufficientDataError
from ..statistics.distributions import (
    band_summary,
    parity_summary,
    repeats_summary,
    repeats_table,
    sequence_summary,
    sequence_table,
    sum_summary,
    sum_table,
)
from ..statistics.frames import draw_count, draw_frame, require_columns
from ..statistics.frequencies import bottom_numbers, frequency_table, top_numbers
from ..statistics.gaps import gap_summary, most_delayed
from ..statistics.periods import period_summary, split_at_contest
from .expected import ExpectedComparison, compare_observed_expected


@dataclass(frozen=True)
class LotteryReport:
    """Everything the project knows about one modality's history."""

    spec: LotterySpec
    generated_at: datetime
    draws: int
    first_contest: int | None
    last_contest: int | None
    first_date: date | None
    last_date: date | None
    frequency: pd.DataFrame
    top: pd.DataFrame
    bottom: pd.DataFrame
    gaps: pd.DataFrame
    gap_stats: dict[str, float]
    parity: pd.DataFrame
    bands: pd.DataFrame
    sums: dict[str, float]
    sequences: pd.DataFrame
    repeats: dict[str, float]
    expected: ExpectedComparison

    @property
    def period_label(self) -> str:
        """Human-readable window, e.g. ``concursos 1-268``."""
        if self.first_contest is None or self.last_contest is None:
            return "sem dados"
        return f"concursos {self.first_contest}-{self.last_contest}"

    def as_dict(self) -> dict[str, Any]:
        """JSON-friendly projection used by ``lottery-intel stats --json``."""
        return {
            "lottery": self.spec.slug,
            "name": self.spec.name,
            "generated_at": self.generated_at.isoformat(),
            "draws": self.draws,
            "period": {
                "first_contest": self.first_contest,
                "last_contest": self.last_contest,
                "first_date": self.first_date.isoformat() if self.first_date else None,
                "last_date": self.last_date.isoformat() if self.last_date else None,
            },
            "frequency": {
                "top": _records(self.top),
                "bottom": _records(self.bottom),
            },
            "gaps": {
                "most_delayed": _records(self.gaps.head(10)),
                "summary": self.gap_stats,
            },
            "parity": _records(self.parity),
            "bands": _records(self.bands),
            "sums": self.sums,
            "sequences": _records(self.sequences),
            "repeats": self.repeats,
            "expected": self.expected.as_dict(),
        }


def build_report(draws: list[Draw], spec: LotterySpec, *, bands: int = 5) -> LotteryReport:
    """Build the report directly from domain objects."""
    return report_from_frame(draw_frame(draws), spec, bands=bands)


def report_from_frame(frame: pd.DataFrame, spec: LotterySpec, *, bands: int = 5) -> LotteryReport:
    """Build the report from a long frame.

    Raises:
        InsufficientDataError: when the frame has no draws.
    """
    require_columns(frame)
    draws = draw_count(frame)
    if draws == 0:
        raise InsufficientDataError(
            f"{spec.slug}: no draws to analyse",
            context={"lottery": spec.slug, "hint": "run `lottery-intel collect` first"},
        )

    window = period_summary(frame)
    frequency = frequency_table(frame, spec)
    sums = sum_table(frame)
    sequences = sequence_table(frame)
    repeats = repeats_table(frame)

    return LotteryReport(
        spec=spec,
        generated_at=datetime.now(tz=UTC),
        draws=draws,
        first_contest=window["first_contest"],
        last_contest=window["last_contest"],
        first_date=window["first_date"],
        last_date=window["last_date"],
        frequency=frequency,
        top=top_numbers(frame, spec, limit=10),
        bottom=bottom_numbers(frame, spec, limit=10),
        gaps=most_delayed(frame, spec, limit=10),
        gap_stats=gap_summary(frame, spec),
        parity=parity_summary(frame),
        bands=band_summary(frame, spec, bands=bands),
        sums=sum_summary(sums),
        sequences=sequence_summary(sequences),
        repeats=repeats_summary(repeats),
        expected=compare_observed_expected(frame, spec),
    )


def period_comparison(
    frame: pd.DataFrame, spec: LotterySpec, *, split_contest: int
) -> pd.DataFrame:
    """Compare the frequency of each number before and after ``split_contest``.

    Percentages are used instead of counts because the two periods have different
    lengths; a delta of 1.5 percentage points is meaningful, a delta of 3 draws is
    not.
    """
    before, after = split_at_contest(frame, split_contest)
    if draw_count(before) == 0 or draw_count(after) == 0:
        raise InsufficientDataError(
            f"{spec.slug}: both periods need at least one draw to be compared",
            context={
                "lottery": spec.slug,
                "split_contest": split_contest,
                "before": draw_count(before),
                "after": draw_count(after),
            },
        )

    left = frequency_table(before, spec)[["number", "count", "percentage"]].rename(
        columns={"count": "before_count", "percentage": "before_pct"}
    )
    right = frequency_table(after, spec)[["number", "count", "percentage"]].rename(
        columns={"count": "after_count", "percentage": "after_pct"}
    )
    merged = left.merge(right, on="number", how="inner")
    merged["delta_pct"] = merged["after_pct"] - merged["before_pct"]
    return merged.sort_values("delta_pct", ascending=False, ignore_index=True)[
        ["number", "before_count", "before_pct", "after_count", "after_pct", "delta_pct"]
    ]


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a frame to JSON-safe records (numpy scalars and dates unwrapped)."""
    records: list[dict[str, Any]] = []
    for record in frame.to_dict("records"):
        clean: dict[str, Any] = {}
        for key, value in record.items():
            name = str(key)
            if isinstance(value, pd.Timestamp):
                clean[name] = value.date().isoformat()
            elif isinstance(value, np.generic):
                clean[name] = value.item()
            elif isinstance(value, bool | int | float | str) or value is None:
                clean[name] = value
            else:
                clean[name] = str(value)
        records.append(clean)
    return records


__all__ = ["LotteryReport", "build_report", "period_comparison", "report_from_frame"]
