"""Slicing history by period: windows, contest ranges and date ranges."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from .frames import draw_count, ordered_draws, require_columns


def filter_period(
    frame: pd.DataFrame,
    *,
    start_contest: int | None = None,
    end_contest: int | None = None,
    start_date: date | str | None = None,
    end_date: date | str | None = None,
) -> pd.DataFrame:
    """Keep only the draws inside the requested window(s)."""
    require_columns(frame)
    filtered = frame
    if start_contest is not None:
        filtered = filtered[filtered["contest"] >= start_contest]
    if end_contest is not None:
        filtered = filtered[filtered["contest"] <= end_contest]
    if start_date is not None:
        filtered = filtered[filtered["draw_date"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        filtered = filtered[filtered["draw_date"] <= pd.Timestamp(end_date)]
    return filtered.sort_values(["contest", "draw_index", "position"], ignore_index=True)


def last_draws(frame: pd.DataFrame, count: int) -> pd.DataFrame:
    """The most recent ``count`` draws."""
    require_columns(frame)
    if count <= 0:
        return frame.iloc[0:0]
    ordered = ordered_draws(frame)
    if len(ordered) <= count:
        return frame
    keep = ordered.tail(count)[["contest", "draw_index"]]
    return frame.merge(keep, on=["contest", "draw_index"], how="inner").sort_values(
        ["contest", "draw_index", "position"], ignore_index=True
    )


def first_draws(frame: pd.DataFrame, count: int) -> pd.DataFrame:
    """The oldest ``count`` draws."""
    require_columns(frame)
    if count <= 0:
        return frame.iloc[0:0]
    ordered = ordered_draws(frame)
    if len(ordered) <= count:
        return frame
    keep = ordered.head(count)[["contest", "draw_index"]]
    return frame.merge(keep, on=["contest", "draw_index"], how="inner").sort_values(
        ["contest", "draw_index", "position"], ignore_index=True
    )


def split_at_contest(frame: pd.DataFrame, contest: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split into draws before and from ``contest`` onwards."""
    return (
        filter_period(frame, end_contest=contest - 1),
        filter_period(frame, start_contest=contest),
    )


def period_summary(frame: pd.DataFrame) -> dict[str, Any]:
    """Basic description of the window (used in report headers)."""
    require_columns(frame)
    draws = draw_count(frame)
    if draws == 0:
        return {
            "draws": 0,
            "first_contest": None,
            "last_contest": None,
            "first_date": None,
            "last_date": None,
        }
    return {
        "draws": draws,
        "first_contest": int(frame["contest"].min()),
        "last_contest": int(frame["contest"].max()),
        "first_date": pd.Timestamp(frame["draw_date"].min()).date(),
        "last_date": pd.Timestamp(frame["draw_date"].max()).date(),
    }


__all__ = ["filter_period", "first_draws", "last_draws", "period_summary", "split_at_contest"]
