"""Distribution analyses: parity, numeric bands, sums, sequences and repeats.

Each function returns a tidy frame: one row per draw for the per-draw views, and
one row per bucket for the summaries. That keeps the data usable both in the
dashboard (charts) and in tests (exact numbers).
"""

from __future__ import annotations

import math
from itertools import pairwise

import pandas as pd

from ..domain.spec import LotterySpec
from .frames import draw_sequence, ordered_draws, require_columns

# ------------------------------------------------------------------- parity


def parity_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Even/odd split of every draw."""
    require_columns(frame)
    rows = []
    for (contest, draw_index), numbers in sorted(draw_sequence(frame).items()):
        evens = sum(1 for number in numbers if number % 2 == 0)
        rows.append(
            {
                "contest": contest,
                "draw_index": draw_index,
                "evens": evens,
                "odds": len(numbers) - evens,
            }
        )
    return pd.DataFrame(rows, columns=["contest", "draw_index", "evens", "odds"])


def parity_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """How often each even/odd split occurred."""
    table = parity_table(frame)
    if table.empty:
        return pd.DataFrame(columns=["evens", "odds", "draws", "percentage"])
    total = len(table)
    grouped = (
        table.groupby(["evens", "odds"], as_index=False)
        .size()
        .rename(columns={"size": "draws"})
        .sort_values(["evens", "odds"])
    )
    grouped["percentage"] = grouped["draws"] / total * 100.0
    return grouped.reset_index(drop=True)


# ------------------------------------------------------------------- bands


def band_index(number: int, spec: LotterySpec, bands: int = 5) -> int:
    """Zero-based band of a number, splitting the universe into equal parts."""
    offset = number - spec.numbers.minimum
    return min(bands - 1, max(0, offset * bands // spec.universe_size))


def band_labels(spec: LotterySpec, bands: int = 5) -> list[str]:
    """Human-readable ranges, e.g. ``["1-12", "13-24", ...]``."""
    bounds: list[list[int | None]] = [[None, None] for _ in range(bands)]
    for number in spec.numbers.span:
        index = band_index(number, spec, bands)
        low, _ = bounds[index]
        bounds[index] = [number if low is None else low, number]
    return [
        f"{low}-{high}" if low is not None and high is not None else "vazio" for low, high in bounds
    ]


def band_table(frame: pd.DataFrame, spec: LotterySpec, bands: int = 5) -> pd.DataFrame:
    """Count of drawn numbers per band, for each draw."""
    require_columns(frame)
    labels = band_labels(spec, bands)
    rows = []
    for (contest, draw_index), numbers in sorted(draw_sequence(frame).items()):
        row: dict[str, int] = {"contest": contest, "draw_index": draw_index}
        for label in labels:
            row[label] = 0
        for number in numbers:
            row[labels[band_index(number, spec, bands)]] += 1
        rows.append(row)
    return pd.DataFrame(rows, columns=["contest", "draw_index", *labels])


def band_summary(frame: pd.DataFrame, spec: LotterySpec, bands: int = 5) -> pd.DataFrame:
    """Expected versus observed share of numbers in each band."""
    table = band_table(frame, spec, bands)
    labels = band_labels(spec, bands)
    total_numbers = len(frame)
    rows = []
    for label in labels:
        low, _, high = label.partition("-")
        width = (int(high) - int(low) + 1) if high else 0
        numbers = int(table[label].sum()) if not table.empty else 0
        rows.append(
            {
                "band": label,
                "numbers": numbers,
                "observed_percentage": (numbers / total_numbers * 100.0) if total_numbers else 0.0,
                "expected_percentage": (width / spec.universe_size * 100.0) if width else 0.0,
            }
        )
    return pd.DataFrame(
        rows, columns=["band", "numbers", "observed_percentage", "expected_percentage"]
    )


# -------------------------------------------------------------------- sums


def sum_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Sum (and extremes) of the numbers of each draw."""
    require_columns(frame)
    rows = []
    for (contest, draw_index), numbers in sorted(draw_sequence(frame).items()):
        rows.append(
            {
                "contest": contest,
                "draw_index": draw_index,
                "total": sum(numbers),
                "minimum": min(numbers),
                "maximum": max(numbers),
            }
        )
    return pd.DataFrame(rows, columns=["contest", "draw_index", "total", "minimum", "maximum"])


def sum_summary(table: pd.DataFrame) -> dict[str, float]:
    """Descriptive statistics of the sums of a set of draws."""
    if table.empty:
        return {
            "draws": 0.0,
            "mean": 0.0,
            "std": 0.0,
            "min": 0.0,
            "q1": 0.0,
            "median": 0.0,
            "q3": 0.0,
            "max": 0.0,
        }
    totals = pd.to_numeric(table["total"], errors="coerce")
    return {
        "draws": float(len(totals)),
        "mean": float(totals.mean()),
        "std": float(totals.std(ddof=0)) if len(totals) > 1 else 0.0,
        "min": float(totals.min()),
        "q1": float(totals.quantile(0.25)),
        "median": float(totals.median()),
        "q3": float(totals.quantile(0.75)),
        "max": float(totals.max()),
    }


def sum_distribution(table: pd.DataFrame, bins: int = 10) -> pd.DataFrame:
    """Histogram of the sums, ready to plot."""
    if table.empty:
        return pd.DataFrame(columns=["low", "high", "draws", "percentage"])
    totals = pd.to_numeric(table["total"], errors="coerce").dropna()
    if totals.empty:
        return pd.DataFrame(columns=["low", "high", "draws", "percentage"])
    low, high = float(totals.min()), float(totals.max())
    if math.isclose(low, high):
        return pd.DataFrame([{"low": low, "high": high, "draws": len(totals), "percentage": 100.0}])
    edges = [low + (high - low) * index / bins for index in range(bins + 1)]
    counts, _ = _histogram(totals.tolist(), edges)
    rows = [
        {
            "low": edges[index],
            "high": edges[index + 1],
            "draws": counts[index],
            "percentage": counts[index] / len(totals) * 100.0,
        }
        for index in range(bins)
    ]
    return pd.DataFrame(rows, columns=["low", "high", "draws", "percentage"])


def _histogram(values: list[float], edges: list[float]) -> tuple[list[int], list[float]]:
    counts = [0] * (len(edges) - 1)
    for value in values:
        for index in range(len(edges) - 1):
            if edges[index] <= value < edges[index + 1]:
                counts[index] += 1
                break
        else:
            counts[-1] += 1  # last bucket is closed on the right
    return counts, edges


# --------------------------------------------------------------- sequences


def _sequence_counts(numbers: list[int]) -> tuple[int, int]:
    """Adjacent pairs and triples (``12-13``, ``12-13-14``) inside one draw."""
    ordered = sorted(set(numbers))
    pairs = sum(1 for low, high in pairwise(ordered) if high - low == 1)
    triples = 0
    run = 1
    for low, high in pairwise(ordered):
        if high - low == 1:
            run += 1
        else:
            triples += max(0, run - 2)
            run = 1
    triples += max(0, run - 2)
    return pairs, triples


def sequence_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Consecutive pairs and triples per draw."""
    require_columns(frame)
    rows = []
    for (contest, draw_index), numbers in sorted(draw_sequence(frame).items()):
        pairs, triples = _sequence_counts(numbers)
        rows.append(
            {
                "contest": contest,
                "draw_index": draw_index,
                "consecutive_pairs": pairs,
                "consecutive_triples": triples,
            }
        )
    return pd.DataFrame(
        rows, columns=["contest", "draw_index", "consecutive_pairs", "consecutive_triples"]
    )


def sequence_summary(table: pd.DataFrame) -> pd.DataFrame:
    """Distribution of pair/triple counts across draws."""
    if table.empty:
        return pd.DataFrame(columns=["kind", "count", "draws", "percentage"])
    total = len(table)
    rows = []
    for kind, column in (
        ("consecutive_pairs", "consecutive_pairs"),
        ("consecutive_triples", "consecutive_triples"),
    ):
        grouped = table.groupby(column).size()
        for value, draws in zip(grouped.index.tolist(), grouped.to_numpy(), strict=True):
            count = int(value)
            occurrences = int(draws)
            rows.append(
                {
                    "kind": kind,
                    "count": count,
                    "draws": occurrences,
                    "percentage": occurrences / total * 100.0,
                }
            )
    return pd.DataFrame(rows, columns=["kind", "count", "draws", "percentage"])


# ---------------------------------------------------------------- repeats


def repeats_table(frame: pd.DataFrame) -> pd.DataFrame:
    """How many numbers repeated between consecutive draws."""
    require_columns(frame)
    ordered = ordered_draws(frame)
    sequences = draw_sequence(frame)
    rows = []
    keys = [
        (int(contest), int(draw_index))
        for contest, draw_index in zip(ordered["contest"], ordered["draw_index"], strict=True)
    ]
    for previous, current in pairwise(keys):
        previous_numbers = set(sequences.get(previous, []))
        current_numbers = set(sequences.get(current, []))
        rows.append(
            {
                "previous_contest": previous[0],
                "previous_draw_index": previous[1],
                "contest": current[0],
                "draw_index": current[1],
                "repeated": len(previous_numbers & current_numbers),
            }
        )
    return pd.DataFrame(
        rows,
        columns=["previous_contest", "previous_draw_index", "contest", "draw_index", "repeated"],
    )


def repeats_summary(table: pd.DataFrame) -> dict[str, float]:
    """Mean/min/max repeats and how often nothing repeated at all."""
    if table.empty:
        return {"comparisons": 0.0, "mean": 0.0, "min": 0.0, "max": 0.0, "zero_percentage": 0.0}
    repeated = pd.to_numeric(table["repeated"], errors="coerce")
    return {
        "comparisons": float(len(repeated)),
        "mean": float(repeated.mean()),
        "min": float(repeated.min()),
        "max": float(repeated.max()),
        "zero_percentage": float((repeated == 0).sum()) / len(repeated) * 100.0,
    }


__all__ = [
    "band_index",
    "band_labels",
    "band_summary",
    "band_table",
    "parity_summary",
    "parity_table",
    "repeats_summary",
    "repeats_table",
    "sequence_summary",
    "sequence_table",
    "sum_distribution",
    "sum_summary",
    "sum_table",
]
