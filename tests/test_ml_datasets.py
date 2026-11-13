"""Feature tests, including the leakage guardrail.

The key property: features for draw ``t`` must not change when future draws are
appended to the history. If someone ever adds a ``shift(-1)``, these tests fail.
"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.spec import LotterySpec, NumberRules
from lottery_intelligence.models.datasets import FEATURE_COLUMNS, HistoryView
from lottery_intelligence.statistics.frames import draw_frame

DEMO_SPEC = LotterySpec(
    slug="demo",
    name="Demo",
    provider_slug="demo",
    numbers=NumberRules(minimum=1, maximum=10, draw_size=3, pick_size=3, digits=2),
    prize_tiers=(3, 2),
)

DRAWS = [
    (1, 2, 3),
    (1, 2, 4),
    (1, 5, 9),
    (1, 2, 3),
    (4, 6, 8),
    (2, 3, 10),
]


def make_frame(count: int | None = None) -> pd.DataFrame:
    selected = DRAWS if count is None else DRAWS[:count]
    draws = [
        Draw(
            lottery="demo",
            contest=index + 1,
            draw_date=date(2020, 1, 1) + timedelta(days=7 * index),
            numbers=numbers,
        )
        for index, numbers in enumerate(selected)
    ]
    return draw_frame(draws)


@pytest.fixture()
def view() -> HistoryView:
    return HistoryView.from_frame(make_frame(), DEMO_SPEC)


def test_view_shape(view: HistoryView) -> None:
    assert view.size == len(DRAWS)
    assert view.universe == 10
    assert view.numbers[0] == (1, 2, 3)
    assert view.contests == tuple(range(1, len(DRAWS) + 1))


def test_features_columns(view: HistoryView) -> None:
    features = view.features_at(3)
    assert list(features.columns) == ["number", *FEATURE_COLUMNS]
    assert len(features) == 10


def test_features_at_zero_are_empty(view: HistoryView) -> None:
    features = view.features_at(0).set_index("number")
    assert features["frequency_all"].sum() == 0
    assert features["gap"].tolist() == [0.0] * 10
    assert features["last_draw"].sum() == 0


def test_features_counts_match_history(view: HistoryView) -> None:
    # Before draw index 3 the history is: (1,2,3), (1,2,4), (1,5,9).
    features = view.features_at(3).set_index("number")
    assert features.loc[1, "frequency_all"] == 3
    assert features.loc[2, "frequency_all"] == 2
    assert features.loc[9, "frequency_all"] == 1
    assert features.loc[10, "frequency_all"] == 0


def test_gap_is_measured_in_draws(view: HistoryView) -> None:
    features = view.features_at(3).set_index("number")
    assert features.loc[1, "gap"] == 0  # appeared in draw index 2
    assert features.loc[3, "gap"] == 2  # last seen at index 0
    assert features.loc[10, "gap"] == 3  # never seen -> all elapsed draws


def test_last_draw_flag(view: HistoryView) -> None:
    features = view.features_at(3).set_index("number")
    assert features.loc[1, "last_draw"] == 1
    assert features.loc[2, "last_draw"] == 0


def test_window_features_use_recent_draws(view: HistoryView) -> None:
    features = view.features_at(5).set_index("number")
    # History: (1,2,3) (1,2,4) (1,5,9) (1,2,3) (4,6,8)
    assert features.loc[4, "frequency_10"] == 2
    assert features.loc[7, "frequency_10"] == 0
    assert features.loc[1, "frequency_10"] == 4


def test_features_do_not_use_the_target_draw(view: HistoryView) -> None:
    """Appending future draws must not change past features (leak guardrail)."""
    shorter = HistoryView.from_frame(make_frame(3), DEMO_SPEC)
    longer = HistoryView.from_frame(make_frame(), DEMO_SPEC)

    for index in range(3):
        pd.testing.assert_frame_equal(shorter.features_at(index), longer.features_at(index))


def test_features_ignore_future_only_numbers(view: HistoryView) -> None:
    # Number 10 only appears in the last draw; before it, gap must equal the
    # number of elapsed draws and frequency must be zero.
    features = view.features_at(5).set_index("number")
    assert features.loc[10, "frequency_all"] == 0
    assert features.loc[10, "gap"] == 5


def test_labels_at(view: HistoryView) -> None:
    labels = view.labels_at(3)
    assert labels.sum() == 3
    assert labels[0] == 1  # number 1
    assert labels[1] == 1  # number 2
    assert labels[2] == 1  # number 3
    assert labels[9] == 0  # number 10 did not appear


def test_labels_are_binary_per_number(view: HistoryView) -> None:
    labels = view.labels_at(0)
    assert labels.dtype == np.int8
    assert sorted(np.unique(labels)) == [0, 1]


def test_training_set_excludes_the_target_draw(view: HistoryView) -> None:
    features, labels = view.training_set(4)
    assert features.shape == (4 * 10, len(FEATURE_COLUMNS))
    assert labels.shape == (4 * 10,)
    # The last block must describe draw 3 (numbers 1,2,3), not draw 4.
    last_block = labels[-10:]
    assert int(last_block.sum()) == 3
    assert last_block[0] == 1 and last_block[1] == 1 and last_block[2] == 1
    assert int(labels.sum()) == sum(view.appearance[index].sum() for index in range(4))


def test_training_set_window(view: HistoryView) -> None:
    features, labels = view.training_set(4, window=2)
    assert features.shape == (2 * 10, len(FEATURE_COLUMNS))
    assert labels.shape == (2 * 10,)
    # Window covers draws 2 and 3 -> (1,5,9) and (1,2,3)
    assert int(labels.sum()) == 6


def test_training_set_rejects_empty_window(view: HistoryView) -> None:
    with pytest.raises(ValueError, match="no training draws"):
        view.training_set(0)


def test_features_at_out_of_range(view: HistoryView) -> None:
    with pytest.raises(IndexError):
        view.features_at(view.size)
