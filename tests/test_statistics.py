"""Statistics tests, using a tiny synthetic lottery with hand-computed answers.

Universe 1..10, three numbers per draw, four draws:

    C1: 1 2 3
    C2: 1 2 4
    C3: 1 5 9
    C4: 1 2 3

Counts: 1 -> 4, 2 -> 3, 3 -> 2, 4/5/9 -> 1, 6/7/8/10 -> 0.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.spec import LotterySpec, NumberRules
from lottery_intelligence.statistics.distributions import (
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
from lottery_intelligence.statistics.frames import (
    draw_count,
    draw_frame,
    draw_sequence,
    numbers_per_draw,
    ordered_draws,
    require_columns,
)
from lottery_intelligence.statistics.frequencies import (
    bottom_numbers,
    frequency_table,
    position_table,
    ranking,
    top_numbers,
)
from lottery_intelligence.statistics.gaps import gap_summary, gap_table, most_delayed
from lottery_intelligence.statistics.periods import (
    filter_period,
    first_draws,
    last_draws,
    period_summary,
    split_at_contest,
)

DEMO_SPEC = LotterySpec(
    slug="demo",
    name="Demo",
    provider_slug="demo",
    numbers=NumberRules(minimum=1, maximum=10, draw_size=3, pick_size=3, digits=2),
    prize_tiers=(3, 2),
)

DRAWS = [
    (1, date(2020, 1, 1), (1, 2, 3)),
    (2, date(2020, 1, 8), (1, 2, 4)),
    (3, date(2020, 1, 15), (1, 5, 9)),
    (4, date(2020, 1, 22), (1, 2, 3)),
]


@pytest.fixture()
def frame() -> pd.DataFrame:
    draws = [
        Draw(lottery="demo", contest=contest, draw_date=draw_date, numbers=numbers)
        for contest, draw_date, numbers in DRAWS
    ]
    return draw_frame(draws)


def test_draw_frame_shape_and_order(frame: pd.DataFrame) -> None:
    assert list(frame.columns) == [
        "lottery",
        "contest",
        "draw_index",
        "draw_date",
        "position",
        "number",
    ]
    assert len(frame) == 12
    assert draw_count(frame) == 4
    assert frame["draw_date"].dtype.kind == "M"
    first = frame[frame["contest"] == 1]
    assert first["number"].tolist() == [1, 2, 3]
    assert first["position"].tolist() == [0, 1, 2]


def test_numbers_per_draw_validates(frame: pd.DataFrame) -> None:
    assert numbers_per_draw(frame, DEMO_SPEC) == 3


def test_numbers_per_draw_rejects_incomplete_draw(frame: pd.DataFrame) -> None:
    broken = frame[~((frame["contest"] == 2) & (frame["position"] == 2))]
    with pytest.raises(ValueError, match="must contain 3 numbers"):
        numbers_per_draw(broken, DEMO_SPEC)


def test_require_columns_rejects_foreign_frame() -> None:
    with pytest.raises(ValueError, match="missing column"):
        require_columns(pd.DataFrame({"number": [1, 2]}))


def test_ordered_draws_assigns_sequence(frame: pd.DataFrame) -> None:
    ordered = ordered_draws(frame)
    assert ordered["contest"].tolist() == [1, 2, 3, 4]
    assert ordered["seq"].tolist() == [0, 1, 2, 3]


def test_draw_sequence_groups_numbers(frame: pd.DataFrame) -> None:
    sequences = draw_sequence(frame)
    assert sequences[(1, 0)] == [1, 2, 3]
    assert sequences[(3, 0)] == [1, 5, 9]


def test_frequency_counts_match_hand_computation(frame: pd.DataFrame) -> None:
    table = frequency_table(frame, DEMO_SPEC)
    counts = dict(zip(table["number"], table["count"], strict=True))
    assert counts == {1: 4, 2: 3, 3: 2, 4: 1, 5: 1, 6: 0, 7: 0, 8: 0, 9: 1, 10: 0}
    assert table["count"].sum() == 12


def test_frequency_percentage_and_expected(frame: pd.DataFrame) -> None:
    table = frequency_table(frame, DEMO_SPEC)
    row = table[table["number"] == 1].iloc[0]
    assert row["percentage"] == pytest.approx(4 / 12 * 100)
    assert row["expected"] == pytest.approx(4 * 3 / 10)
    assert row["deviation"] == pytest.approx(4 - 1.2)
    assert row["ratio"] == pytest.approx(4 / 1.2)


def test_ranking_and_top_bottom(frame: pd.DataFrame) -> None:
    assert ranking(frame, DEMO_SPEC)["number"].tolist()[:3] == [1, 2, 3]
    assert top_numbers(frame, DEMO_SPEC, limit=2)["number"].tolist() == [1, 2]
    assert bottom_numbers(frame, DEMO_SPEC, limit=2)["number"].tolist() == [6, 7]


def test_position_table_counts_per_slot() -> None:
    spec = LotterySpec(
        slug="posicional",
        name="Posicional",
        provider_slug="posicional",
        numbers=NumberRules(
            minimum=0, maximum=9, draw_size=2, pick_size=2, unique=False, order="column", digits=1
        ),
        prize_tiers=(2,),
    )
    draws = [
        Draw(lottery="posicional", contest=1, draw_date=date(2020, 1, 1), numbers=(1, 1)),
        Draw(lottery="posicional", contest=2, draw_date=date(2020, 1, 8), numbers=(1, 7)),
    ]
    table = position_table(draw_frame(draws), spec)
    assert table[(table["position"] == 0) & (table["number"] == 1)]["count"].iloc[0] == 2
    assert table[(table["position"] == 1) & (table["number"] == 1)]["count"].iloc[0] == 1
    assert table[(table["position"] == 1) & (table["number"] == 7)]["count"].iloc[0] == 1


def test_gap_table_current_gap(frame: pd.DataFrame) -> None:
    table = gap_table(frame, DEMO_SPEC).set_index("number")
    assert table.loc[1, "draws_since_last"] == 0
    assert table.loc[4, "draws_since_last"] == 2
    assert table.loc[9, "draws_since_last"] == 1
    assert bool(table.loc[6, "never_drawn"]) is True
    assert table.loc[6, "draws_since_last"] == 4


def test_gap_table_max_gap(frame: pd.DataFrame) -> None:
    table = gap_table(frame, DEMO_SPEC).set_index("number")
    assert table.loc[1, "max_gap"] == 0
    assert table.loc[4, "max_gap"] == 2
    assert table.loc[6, "max_gap"] == 4


def test_most_delayed_puts_never_drawn_first(frame: pd.DataFrame) -> None:
    delayed = most_delayed(frame, DEMO_SPEC)
    assert int(delayed.iloc[0]["draws_since_last"]) == 4


def test_gap_summary(frame: pd.DataFrame) -> None:
    summary = gap_summary(frame, DEMO_SPEC)
    assert summary["numbers"] == 10
    assert summary["never_drawn"] == 4


def test_parity_table(frame: pd.DataFrame) -> None:
    table = parity_table(frame)
    assert table["evens"].tolist() == [1, 2, 0, 1]
    assert table["odds"].tolist() == [2, 1, 3, 2]


def test_parity_summary(frame: pd.DataFrame) -> None:
    summary = parity_summary(frame).set_index(["evens", "odds"])
    assert summary.loc[(1, 2), "draws"] == 2
    assert summary.loc[(1, 2), "percentage"] == pytest.approx(50.0)


def test_band_labels_and_table(frame: pd.DataFrame) -> None:
    assert band_labels(DEMO_SPEC, bands=5) == ["1-2", "3-4", "5-6", "7-8", "9-10"]
    table = band_table(frame, DEMO_SPEC, bands=5)
    assert table["1-2"].tolist() == [2, 2, 1, 2]
    assert table["3-4"].tolist() == [1, 1, 0, 1]
    assert table["9-10"].tolist() == [0, 0, 1, 0]


def test_band_summary_expected_and_observed(frame: pd.DataFrame) -> None:
    summary = band_summary(frame, DEMO_SPEC, bands=5).set_index("band")
    assert summary.loc["1-2", "numbers"] == 7
    assert summary.loc["1-2", "observed_percentage"] == pytest.approx(7 / 12 * 100)
    assert summary.loc["1-2", "expected_percentage"] == pytest.approx(20.0)


def test_sum_table_and_summary(frame: pd.DataFrame) -> None:
    table = sum_table(frame)
    assert table["total"].tolist() == [6, 7, 15, 6]
    summary = sum_summary(table)
    assert summary["mean"] == pytest.approx(8.5)
    assert summary["median"] == pytest.approx(6.5)
    assert summary["min"] == 6
    assert summary["max"] == 15
    assert summary["std"] == pytest.approx(3.7749, rel=1e-3)


def test_sum_distribution_covers_every_draw(frame: pd.DataFrame) -> None:
    distribution = sum_distribution(sum_table(frame), bins=4)
    assert int(distribution["draws"].sum()) == 4


def test_sequence_table(frame: pd.DataFrame) -> None:
    table = sequence_table(frame)
    assert table["consecutive_pairs"].tolist() == [2, 1, 0, 2]
    assert table["consecutive_triples"].tolist() == [1, 0, 0, 1]


def test_sequence_summary(frame: pd.DataFrame) -> None:
    summary = sequence_summary(sequence_table(frame))
    pairs = summary[summary["kind"] == "consecutive_pairs"].set_index("count")
    assert pairs.loc[2, "draws"] == 2
    assert pairs.loc[2, "percentage"] == pytest.approx(50.0)


def test_repeats_table(frame: pd.DataFrame) -> None:
    table = repeats_table(frame)
    assert table["repeated"].tolist() == [2, 1, 1]


def test_repeats_summary(frame: pd.DataFrame) -> None:
    summary = repeats_summary(repeats_table(frame))
    assert summary["comparisons"] == 3
    assert summary["mean"] == pytest.approx(4 / 3)
    assert summary["max"] == 2
    assert summary["zero_percentage"] == 0.0


def test_filter_period_by_contest(frame: pd.DataFrame) -> None:
    filtered = filter_period(frame, start_contest=2, end_contest=3)
    assert sorted(set(filtered["contest"])) == [2, 3]
    assert draw_count(filtered) == 2


def test_filter_period_by_date(frame: pd.DataFrame) -> None:
    filtered = filter_period(frame, start_date=date(2020, 1, 8), end_date=date(2020, 1, 15))
    assert draw_count(filtered) == 2


def test_last_and_first_draws(frame: pd.DataFrame) -> None:
    assert sorted(set(last_draws(frame, 2)["contest"])) == [3, 4]
    assert sorted(set(first_draws(frame, 2)["contest"])) == [1, 2]
    assert draw_count(last_draws(frame, 0)) == 0
    assert draw_count(last_draws(frame, 99)) == 4


def test_split_at_contest(frame: pd.DataFrame) -> None:
    before, after = split_at_contest(frame, 3)
    assert draw_count(before) == 2
    assert draw_count(after) == 2


def test_period_summary(frame: pd.DataFrame) -> None:
    summary = period_summary(frame)
    assert summary["draws"] == 4
    assert summary["first_contest"] == 1
    assert summary["last_contest"] == 4
    assert summary["first_date"] == date(2020, 1, 1)


def test_empty_frame_is_handled_gracefully() -> None:
    empty = draw_frame([])
    assert empty.empty
    assert draw_count(empty) == 0
    assert frequency_table(empty, DEMO_SPEC)["count"].sum() == 0
    assert parity_table(empty).empty
    assert sum_summary(sum_table(empty))["draws"] == 0
