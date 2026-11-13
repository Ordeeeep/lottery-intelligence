"""Gaps ("atraso"): how long each number has been missing.

Everything is measured **in draws**, not in calendar days: the draw calendar
changed several times (extra weekly draws, suspended contests), so "30 days" is
ambiguous while "30 draws" is not.
"""

from __future__ import annotations

from itertools import pairwise

import pandas as pd

from ..domain.spec import LotterySpec
from ..logging import get_logger
from .frames import ordered_draws, require_columns

_LOG = get_logger(__name__)

GAP_COLUMNS: tuple[str, ...] = (
    "number",
    "last_contest",
    "last_draw_date",
    "draws_since_last",
    "max_gap",
    "never_drawn",
)


def gap_table(frame: pd.DataFrame, spec: LotterySpec) -> pd.DataFrame:
    """Current and historical gaps for every number in the universe.

    ``draws_since_last`` counts draws after the number's last appearance (0 means
    it came up in the most recent draw). ``max_gap`` is the largest stretch
    without the number across the whole history, including the leading gap before
    its first appearance and the current trailing gap.
    """
    require_columns(frame)
    ordered = ordered_draws(frame)
    total = len(ordered)

    seqs: dict[int, list[int]] = {}
    if not frame.empty:
        merged = frame.merge(
            ordered[["contest", "draw_index", "seq"]], on=["contest", "draw_index"], how="left"
        )
        for number, seq in zip(merged["number"], merged["seq"], strict=True):
            seqs.setdefault(int(number), []).append(int(seq))
    for values in seqs.values():
        values.sort()

    rows = []
    for number in spec.numbers.span:
        appearances = seqs.get(number, [])
        if not appearances:
            rows.append(
                {
                    "number": number,
                    "last_contest": None,
                    "last_draw_date": None,
                    "draws_since_last": total,
                    "max_gap": total,
                    "never_drawn": True,
                }
            )
            continue
        last_seq = appearances[-1]
        gaps = [appearances[0]]
        gaps.extend(later - earlier - 1 for earlier, later in pairwise(appearances))
        gaps.append(total - 1 - last_seq)
        last_row = ordered.loc[ordered["seq"] == last_seq].iloc[0]
        rows.append(
            {
                "number": number,
                "last_contest": int(last_row["contest"]),
                "last_draw_date": last_row["draw_date"],
                "draws_since_last": total - 1 - last_seq,
                "max_gap": max(gaps),
                "never_drawn": False,
            }
        )
    return pd.DataFrame(rows, columns=list(GAP_COLUMNS))


def most_delayed(frame: pd.DataFrame, spec: LotterySpec, limit: int = 10) -> pd.DataFrame:
    """Numbers with the longest current gap."""
    table = gap_table(frame, spec)
    return (
        table.sort_values(["draws_since_last", "number"], ascending=[False, True])
        .head(limit)
        .reset_index(drop=True)
    )


def gap_summary(frame: pd.DataFrame, spec: LotterySpec) -> dict[str, float]:
    """Aggregate view of the gap table."""
    table = gap_table(frame, spec)
    if table.empty:
        return {"numbers": 0.0, "mean_gap": 0.0, "max_gap": 0.0, "never_drawn": 0.0}
    gaps = pd.to_numeric(table["draws_since_last"], errors="coerce").fillna(0.0)
    return {
        "numbers": float(len(table)),
        "mean_gap": float(gaps.mean()),
        "max_gap": float(gaps.max()),
        "never_drawn": float(table["never_drawn"].sum()),
    }


def is_overdue(frame: pd.DataFrame, spec: LotterySpec, *, factor: float = 2.0) -> pd.DataFrame:
    """Numbers whose current gap exceeds ``factor`` times the average gap.

    This is a descriptive flag, not a prediction: a long gap does not change the
    probability of the number appearing in the next draw.
    """
    table = gap_table(frame, spec)
    if table.empty:
        return table
    mean_gap = float(pd.to_numeric(table["draws_since_last"], errors="coerce").mean() or 0.0)
    threshold = mean_gap * factor
    flagged = table[pd.to_numeric(table["draws_since_last"], errors="coerce") > threshold]
    _LOG.debug(
        "overdue numbers computed",
        extra={"context": {"threshold": threshold, "flagged": len(flagged)}},
    )
    return flagged.sort_values("draws_since_last", ascending=False).reset_index(drop=True)


__all__ = [
    "GAP_COLUMNS",
    "gap_summary",
    "gap_table",
    "is_overdue",
    "most_delayed",
]
