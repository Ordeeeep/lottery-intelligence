"""Canonical tabular representation of draws.

Every statistical function works on a **long frame**: one row per drawn number.

======================  ==========================================
column                  meaning
======================  ==========================================
``lottery``             modality slug
``contest``             contest number
``draw_index``          0 for a single draw, 1 for Dupla Sena's second draw
``draw_date``           draw date (datetime)
``position``            0-based position inside the draw (column, for Super Sete)
``number``              the drawn number
======================  ==========================================

One row per number (instead of a delimited column) is what makes per-number
aggregations, positional analysis and per-draw aggregations share the same code
path, for every modality.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from ..domain.draw import Draw
from ..domain.spec import LotterySpec

COLUMNS: tuple[str, ...] = (
    "lottery",
    "contest",
    "draw_index",
    "draw_date",
    "position",
    "number",
)

DRAW_KEYS: tuple[str, ...] = ("contest", "draw_index")


def draw_frame(draws: Iterable[Draw]) -> pd.DataFrame:
    """Build the long frame from domain objects, ordered chronologically."""
    rows = [
        {
            "lottery": draw.lottery,
            "contest": draw.contest,
            "draw_index": draw.draw_index,
            "draw_date": draw.draw_date,
            "position": position,
            "number": number,
        }
        for draw in draws
        for position, number in enumerate(draw.numbers)
    ]
    frame = pd.DataFrame(rows, columns=list(COLUMNS))
    if frame.empty:
        return _empty_frame()
    frame["draw_date"] = pd.to_datetime(frame["draw_date"])
    frame["contest"] = frame["contest"].astype("int64")
    frame["draw_index"] = frame["draw_index"].astype("int64")
    frame["position"] = frame["position"].astype("int64")
    frame["number"] = frame["number"].astype("int64")
    return frame.sort_values(["contest", "draw_index", "position"], ignore_index=True)


def empty_frame() -> pd.DataFrame:
    """Public alias for an empty, correctly typed frame."""
    return _empty_frame()


def _empty_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "lottery": pd.Series(dtype="object"),
            "contest": pd.Series(dtype="int64"),
            "draw_index": pd.Series(dtype="int64"),
            "draw_date": pd.Series(dtype="datetime64[ns]"),
            "position": pd.Series(dtype="int64"),
            "number": pd.Series(dtype="int64"),
        }
    )


def require_columns(frame: pd.DataFrame) -> None:
    """Fail fast when a caller passes an incompatible frame.

    Raises:
        ValueError: if any required column is missing.
    """
    missing = [column for column in COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"draw frame is missing column(s) {missing}; build it with draw_frame()")


def draw_count(frame: pd.DataFrame) -> int:
    """How many draws the frame holds (Dupla Sena counts twice per contest)."""
    if frame.empty:
        return 0
    return int(frame[list(DRAW_KEYS)].drop_duplicates().shape[0])


def numbers_per_draw(frame: pd.DataFrame, spec: LotterySpec) -> int:
    """Numbers drawn per draw, validated against the catalog."""
    if frame.empty:
        return spec.draw_size
    counts = frame.groupby(list(DRAW_KEYS)).size()
    if counts.empty:
        return spec.draw_size
    observed = {int(value) for value in counts.to_numpy()}
    if observed != {spec.draw_size}:
        raise ValueError(
            f"every draw must contain {spec.draw_size} numbers, found {sorted(observed)}"
        )
    return spec.draw_size


def ordered_draws(frame: pd.DataFrame) -> pd.DataFrame:
    """Unique draws in chronological order, with a zero-based ``seq`` index.

    ``seq`` is the unit used for "draws since last appearance": gaps measured in
    draws, not in calendar days, which is the only meaningful unit while the
    draw calendar changes over time.
    """
    require_columns(frame)
    if frame.empty:
        return pd.DataFrame(
            {
                "contest": pd.Series(dtype="int64"),
                "draw_index": pd.Series(dtype="int64"),
                "draw_date": pd.Series(dtype="datetime64[ns]"),
                "seq": pd.Series(dtype="int64"),
            }
        )
    draws = (
        frame[["contest", "draw_index", "draw_date"]]
        .drop_duplicates(subset=list(DRAW_KEYS))
        .sort_values(list(DRAW_KEYS))
        .reset_index(drop=True)
    )
    draws["seq"] = range(len(draws))
    return draws


def draw_sequence(frame: pd.DataFrame) -> dict[tuple[int, int], list[int]]:
    """Map each draw key to its numbers, in position order."""
    grouped: dict[tuple[int, int], list[int]] = {}
    if frame.empty:
        return grouped
    for contest, draw_index, number in zip(
        frame["contest"], frame["draw_index"], frame["number"], strict=True
    ):
        grouped.setdefault((int(contest), int(draw_index)), []).append(int(number))
    return grouped


def with_seq(frame: pd.DataFrame) -> pd.DataFrame:
    """Attach the chronological ``seq`` to every row."""
    ordered = ordered_draws(frame)
    if ordered.empty:
        return frame.assign(seq=pd.Series(dtype="int64"))
    return frame.merge(ordered[["contest", "draw_index", "seq"]], on=list(DRAW_KEYS), how="left")


__all__ = [
    "COLUMNS",
    "DRAW_KEYS",
    "draw_count",
    "draw_frame",
    "draw_sequence",
    "empty_frame",
    "numbers_per_draw",
    "ordered_draws",
    "require_columns",
    "with_seq",
]
