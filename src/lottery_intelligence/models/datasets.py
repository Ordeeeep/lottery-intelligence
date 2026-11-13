"""Feature construction with strict temporal ordering.

Every feature for draw ``t`` is computed from draws ``0..t-1`` only. This is
enforced by construction here (index ``t`` is never read when building features
for ``t``) and by an automated leakage test in ``tests/test_ml_datasets.py``.

Why the fuss: lottery data is a time series, and one accidental ``shift(-1)``
turns a worthless model into a fake oracle. The guardrail is a test, not a
comment.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from ..domain.spec import LotterySpec
from ..statistics.frames import draw_sequence, ordered_draws, require_columns

#: Feature columns produced by :meth:`HistoryView.features_at`.
FEATURE_COLUMNS: tuple[str, ...] = (
    "frequency_all",
    "frequency_10",
    "frequency_50",
    "frequency_100",
    "gap",
    "last_draw",
)

#: Window sizes used by the frequency features.
WINDOWS: tuple[int, ...] = (10, 50, 100)


@dataclass(frozen=True)
class HistoryView:
    """Precomputed view of a history, able to describe any point in time.

    ``cumulative[i]`` holds the per-number counts in draws ``0..i-1`` and
    ``last_seen[i]`` holds the last draw index (``< i``) in which each number
    appeared, or ``-1``. Everything needed to describe draw ``i`` is available
    without touching draw ``i`` itself.
    """

    spec: LotterySpec
    contests: tuple[int, ...]
    draw_indices: tuple[int, ...]
    dates: tuple[date, ...]
    numbers: tuple[tuple[int, ...], ...]
    appearance: np.ndarray
    cumulative: np.ndarray
    last_seen: np.ndarray

    @property
    def size(self) -> int:
        """How many draws the view holds."""
        return len(self.numbers)

    @property
    def universe(self) -> int:
        """Size of the numeric universe."""
        return self.spec.universe_size

    @classmethod
    def from_frame(cls, frame: pd.DataFrame, spec: LotterySpec) -> HistoryView:
        """Build the view from the long frame used across the project."""
        require_columns(frame)
        if frame.empty:
            raise ValueError("cannot build a history view from an empty frame")

        sequences = draw_sequence(frame)
        ordered = ordered_draws(frame)
        keys = [(int(row[0]), int(row[1])) for row in ordered[["contest", "draw_index"]].to_numpy()]

        numbers = tuple(tuple(sequences[key]) for key in keys)
        contests = tuple(key[0] for key in keys)
        draw_indices = tuple(key[1] for key in keys)
        dates = tuple(pd.Timestamp(value).date() for value in ordered["draw_date"].to_numpy())

        size = len(numbers)
        appearance = np.zeros((size, spec.universe_size), dtype=bool)
        for index, draw_numbers in enumerate(numbers):
            for number in draw_numbers:
                appearance[index, number - spec.numbers.minimum] = True

        cumulative = np.zeros((size + 1, spec.universe_size), dtype=np.int32)
        cumulative[1:] = np.cumsum(appearance, axis=0)

        last_seen = np.full((size + 1, spec.universe_size), -1, dtype=np.int32)
        for index in range(1, size + 1):
            last_seen[index] = last_seen[index - 1]
            last_seen[index][appearance[index - 1]] = index - 1

        return cls(
            spec=spec,
            contests=contests,
            draw_indices=draw_indices,
            dates=dates,
            numbers=numbers,
            appearance=appearance,
            cumulative=cumulative,
            last_seen=last_seen,
        )

    # ------------------------------------------------------------- features

    def features_at(self, index: int) -> pd.DataFrame:
        """Per-number features describing draw ``index`` (using draws ``< index``)."""
        if not 0 <= index < self.size:
            raise IndexError(f"draw index {index} out of range 0..{self.size - 1}")

        totals = self.cumulative[index].astype(np.float64)
        windows: dict[str, np.ndarray] = {}
        for window in WINDOWS:
            start = max(0, index - window)
            windows[f"frequency_{window}"] = (
                self.cumulative[index] - self.cumulative[start]
            ).astype(np.float64)

        last = self.last_seen[index]
        gap = np.where(last >= 0, index - 1 - last, index).astype(np.float64)
        # ``last_seen`` starts at -1, so guard against index 0 matching the sentinel.
        last_draw = np.where((last >= 0) & (last == index - 1), 1.0, 0.0).astype(np.float64)

        frame = pd.DataFrame(
            {
                "number": np.arange(self.spec.numbers.minimum, self.spec.numbers.maximum + 1),
                "frequency_all": totals,
                **windows,
                "gap": gap,
                "last_draw": last_draw,
            }
        )
        return frame[["number", *FEATURE_COLUMNS]]

    def labels_at(self, index: int) -> np.ndarray:
        """Whether each number appeared in draw ``index``."""
        if not 0 <= index < self.size:
            raise IndexError(f"draw index {index} out of range 0..{self.size - 1}")
        return np.asarray(self.appearance[index], dtype=np.int8)

    def training_set(self, end: int, *, window: int | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Rows describing draws ``end-window .. end-1`` with their labels.

        ``end`` is the draw that will be predicted, so it is **not** included --
        that is the whole point of the leakage guard.
        """
        if not 0 <= end <= self.size:
            raise IndexError(f"end={end} out of range 0..{self.size}")
        start = 0 if window is None else max(0, end - window)
        if start >= end:
            raise ValueError(f"no training draws before index {end}")

        blocks = [
            self.features_at(index)[list(FEATURE_COLUMNS)].to_numpy() for index in range(start, end)
        ]
        features = np.concatenate(blocks, axis=0)
        labels = np.concatenate([self.labels_at(index) for index in range(start, end)], axis=0)
        return features, labels


def feature_names() -> list[str]:
    """Feature names, in the order used by the matrices."""
    return list(FEATURE_COLUMNS)


__all__ = ["FEATURE_COLUMNS", "WINDOWS", "HistoryView", "feature_names"]
