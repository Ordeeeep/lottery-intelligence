"""Analytics tests: expected vs observed, report assembly and period comparison."""

from __future__ import annotations

import json
import math
from datetime import date

import pandas as pd
import pytest

from lottery_intelligence.analytics.expected import (
    compare_observed_expected,
    two_sided_p_value,
    variance_per_number,
)
from lottery_intelligence.analytics.reports import (
    build_report,
    period_comparison,
    report_from_frame,
)
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.spec import LotterySpec, NumberRules
from lottery_intelligence.exceptions import InsufficientDataError
from lottery_intelligence.statistics.frames import draw_frame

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


def make_draws(spec: LotterySpec = DEMO_SPEC) -> list[Draw]:
    return [
        Draw(lottery=spec.slug, contest=contest, draw_date=draw_date, numbers=numbers)
        for contest, draw_date, numbers in DRAWS
    ]


@pytest.fixture()
def frame() -> pd.DataFrame:
    return draw_frame(make_draws())


def test_two_sided_p_value_known_values() -> None:
    assert two_sided_p_value(0.0) == pytest.approx(1.0)
    assert two_sided_p_value(1.959964) == pytest.approx(0.05, abs=1e-4)
    assert two_sided_p_value(-1.959964) == pytest.approx(0.05, abs=1e-4)
    assert two_sided_p_value(3.0) < 0.01


def test_variance_for_unordered_lottery() -> None:
    # D=4, p = 3/10 -> 4 * 0.3 * 0.7
    assert variance_per_number(DEMO_SPEC, 4) == pytest.approx(0.84)


def test_variance_for_column_lottery() -> None:
    column_spec = LotterySpec(
        slug="col",
        name="Col",
        provider_slug="col",
        numbers=NumberRules(
            minimum=0, maximum=9, draw_size=7, pick_size=7, unique=False, order="column", digits=1
        ),
        prize_tiers=(7,),
    )
    # Each digit is a sum of 7 Bernoullis of 1/10 per draw.
    expected = 4 * 7 * 0.1 * 0.9
    assert variance_per_number(column_spec, 4) == pytest.approx(expected)


def test_compare_flags_only_what_is_really_extreme(frame: pd.DataFrame) -> None:
    comparison = compare_observed_expected(frame, DEMO_SPEC)

    flagged = {
        int(row["number"])
        for row in comparison.table[comparison.table["significant"]].to_dict("records")
    }
    bonferroni = {
        int(row["number"])
        for row in comparison.table[comparison.table["significant_bonferroni"]].to_dict("records")
    }

    assert flagged == {1, 2}
    assert bonferroni == {1}, "with 10 numbers, Bonferroni is strict"
    assert comparison.significant == 2
    assert comparison.universe == 10
    assert comparison.expected_false_positives == pytest.approx(0.5)


def test_compare_zscore_sign_and_magnitude(frame: pd.DataFrame) -> None:
    comparison = compare_observed_expected(frame, DEMO_SPEC).table.set_index("number")
    assert comparison.loc[1, "zscore"] == pytest.approx(2.8 / math.sqrt(0.84), rel=1e-6)
    assert comparison.loc[6, "zscore"] < 0
    assert comparison.loc[1, "p_value"] < comparison.loc[3, "p_value"]


def test_summary_is_honest_about_false_positives(frame: pd.DataFrame) -> None:
    comparison = compare_observed_expected(frame, DEMO_SPEC)
    assert "falsos positivos" in comparison.summary
    assert "Bonferroni" in comparison.summary


def test_report_assembles_every_analysis(frame: pd.DataFrame) -> None:
    report = report_from_frame(frame, DEMO_SPEC)

    assert report.draws == 4
    assert report.period_label == "concursos 1-4"
    assert report.first_date == date(2020, 1, 1)
    assert len(report.top) == 10
    assert not report.gaps.empty
    assert report.sums["mean"] == pytest.approx(8.5)
    assert report.repeats["comparisons"] == 3


def test_report_from_empty_frame_raises(frame: pd.DataFrame) -> None:
    with pytest.raises(InsufficientDataError, match="no draws"):
        report_from_frame(draw_frame([]), DEMO_SPEC)


def test_report_as_dict_is_json_serializable(frame: pd.DataFrame) -> None:
    payload = report_from_frame(frame, DEMO_SPEC).as_dict()
    rendered = json.dumps(payload, ensure_ascii=False)
    assert "demo" in rendered
    assert payload["draws"] == 4
    assert payload["frequency"]["top"][0]["number"] == 1
    assert isinstance(payload["sums"]["mean"], float)
    assert payload["expected"]["significant"] == 2


def test_build_report_accepts_domain_objects() -> None:
    report = build_report(make_draws(), DEMO_SPEC)
    assert report.draws == 4


def test_period_comparison_uses_percentages(frame: pd.DataFrame) -> None:
    comparison = period_comparison(frame, DEMO_SPEC, split_contest=3)
    top = comparison.iloc[0]
    assert int(top["number"]) in {5, 9}
    assert float(top["delta_pct"]) == pytest.approx(100 / 6, rel=1e-6)

    by_number = comparison.set_index("number")
    assert by_number.loc[1, "delta_pct"] == pytest.approx(0.0)
    assert by_number.loc[2, "delta_pct"] < 0


def test_period_comparison_requires_both_periods(frame: pd.DataFrame) -> None:
    with pytest.raises(InsufficientDataError, match="both periods"):
        period_comparison(frame, DEMO_SPEC, split_contest=99)
