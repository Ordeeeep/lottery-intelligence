"""Backtest tests: baseline statistics, signal detection and the honest verdict.

The synthetic "rigged" history exists to prove the machinery is not vacuous: when
a real pattern is planted, the backtest finds it. Real lotteries have no pattern,
which is exactly what the random-history test shows.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.spec import LotterySpec, NumberRules
from lottery_intelligence.exceptions import ConfigurationError, InsufficientDataError
from lottery_intelligence.models.baselines import (
    ColdModel,
    FrequencyModel,
    RandomModel,
    RecentModel,
    baseline_models,
)
from lottery_intelligence.models.datasets import HistoryView
from lottery_intelligence.models.experiments import (
    baseline_moments,
    build_model,
    compare_models,
    model_registry,
    run_backtest,
)
from lottery_intelligence.models.logistic import LogisticModel
from lottery_intelligence.statistics.frames import draw_frame

DEMO_SPEC = LotterySpec(
    slug="demo",
    name="Demo",
    provider_slug="demo",
    numbers=NumberRules(minimum=1, maximum=10, draw_size=3, pick_size=3, digits=2),
    prize_tiers=(3, 2),
)


def build_view(
    numbers_per_draw: list[tuple[int, ...]], spec: LotterySpec = DEMO_SPEC
) -> HistoryView:
    draws = [
        Draw(
            lottery=spec.slug,
            contest=index + 1,
            draw_date=date(2020, 1, 1) + timedelta(days=7 * index),
            numbers=numbers,
        )
        for index, numbers in enumerate(numbers_per_draw)
    ]
    return HistoryView.from_frame(draw_frame(draws), spec)


def rigged_history(size: int = 120) -> list[tuple[int, ...]]:
    """Numbers 1, 2 and 3 come up in every draw -- a pattern worth finding."""
    return [(1, 2, 3)] * size


def random_history(size: int = 120, seed: int = 7) -> list[tuple[int, ...]]:
    rng = random.Random(seed)
    universe = list(DEMO_SPEC.numbers.span)
    return [tuple(sorted(rng.sample(universe, 3))) for _ in range(size)]


# --------------------------------------------------------------- baselines


def test_baseline_moments_for_unordered_lottery(mega_sena: LotterySpec) -> None:
    mean, variance = baseline_moments(mega_sena)
    assert mean == pytest.approx(6 * 6 / 60)
    expected_variance = 6 * 0.1 * 0.9 * (60 - 6) / (60 - 1)
    assert variance == pytest.approx(expected_variance)


def test_baseline_moments_for_column_lottery(super_sete: LotterySpec) -> None:
    mean, variance = baseline_moments(super_sete)
    assert mean == pytest.approx(7 * 0.1)
    assert variance == pytest.approx(7 * 0.1 * 0.9)


def test_baseline_models_are_all_registered() -> None:
    names = {model.name for model in baseline_models()}
    assert names == {"random", "frequency", "recent", "cold"}
    assert set(model_registry()) == names | {"logistic"}


# ---------------------------------------------------------------- backtest


def test_backtest_detects_a_planted_pattern() -> None:
    view = build_view(rigged_history(120))
    result = run_backtest(view, FrequencyModel(), test_draws=40, min_train=40)

    assert result.test_draws == 40
    assert result.mean_hits == pytest.approx(3.0)
    assert result.expected_hits == pytest.approx(0.9)
    assert result.z_score > 10
    assert result.p_value < 1e-6
    assert result.verdict == "acima do esperado"


def test_random_model_matches_the_baseline_on_random_history() -> None:
    view = build_view(random_history(150, seed=11))
    result = run_backtest(view, RandomModel(), test_draws=80, min_train=60, seed=3)

    assert result.test_draws == 80
    assert result.mean_hits == pytest.approx(result.expected_hits, abs=0.35)
    assert abs(result.z_score) < 3
    assert result.verdict == "compatível com o acaso"


def test_frequency_model_finds_nothing_in_random_history() -> None:
    view = build_view(random_history(150, seed=13))
    result = run_backtest(view, FrequencyModel(), test_draws=80, min_train=60)

    assert abs(result.z_score) < 3, "with a fair history no ranking should look special"
    assert result.verdict in {"compatível com o acaso", "abaixo do esperado"}


def test_cold_model_is_a_control() -> None:
    view = build_view(random_history(150, seed=17))
    result = run_backtest(view, ColdModel(), test_draws=80, min_train=60)

    assert result.test_draws == 80
    assert abs(result.z_score) < 3


def test_recent_model_runs() -> None:
    view = build_view(random_history(150, seed=19))
    result = run_backtest(view, RecentModel(), test_draws=60, min_train=60)

    assert result.test_draws == 60


def test_logistic_model_learns_a_planted_pattern() -> None:
    view = build_view(rigged_history(120))
    result = run_backtest(
        view, LogisticModel(), test_draws=40, min_train=40, train_window=40, refit_every=40
    )

    assert result.mean_hits >= 2.0, "the planted signal should be learnable"
    assert result.z_score > 3


def test_logistic_model_falls_back_without_both_classes() -> None:
    view = build_view(rigged_history(80))
    model = LogisticModel()
    features, labels = view.training_set(20)
    labels[:] = 0  # force a single class
    model.fit(features, labels)

    assert not model.fitted
    ticket = model.predict(view.features_at(20), DEMO_SPEC, random.Random(1))
    assert len(ticket) == DEMO_SPEC.pick_size


def test_backtest_requires_enough_history() -> None:
    view = build_view(rigged_history(10))
    with pytest.raises(InsufficientDataError, match="need more than"):
        run_backtest(view, RandomModel(), test_draws=5, min_train=50)


def test_result_serializes_to_json() -> None:
    import json

    view = build_view(rigged_history(100))
    result = run_backtest(view, FrequencyModel(), test_draws=20, min_train=40)
    payload = json.loads(json.dumps(result.as_dict()))
    assert payload["model"] == "frequency"
    assert payload["verdict"] == "acima do esperado"
    assert payload["test_draws"] == 20


# --------------------------------------------------------------- comparison


def test_compare_models_builds_a_table() -> None:
    view = build_view(random_history(150, seed=23))
    table, results = compare_models(
        view, [RandomModel(), FrequencyModel()], test_draws=60, min_train=60, seed=5
    )

    assert list(table.columns) == [
        "model",
        "test_draws",
        "mean_hits",
        "expected_hits",
        "z_score",
        "p_value",
        "prize_hits",
        "verdict",
    ]
    assert set(table["model"]) == {"random", "frequency"}
    assert set(results) == {"random", "frequency"}
    assert table["expected_hits"].nunique() == 1, "same baseline for every model"
    assert isinstance(table, pd.DataFrame)


def test_compare_models_on_planted_pattern_flags_frequency() -> None:
    view = build_view(rigged_history(120))
    table, _ = compare_models(
        view, [RandomModel(), FrequencyModel()], test_draws=40, min_train=40, seed=7
    )
    verdicts = dict(zip(table["model"], table["verdict"], strict=True))
    assert verdicts["frequency"] == "acima do esperado"
    assert verdicts["random"] != "acima do esperado"


def test_build_model_rejects_unknown_name() -> None:
    with pytest.raises(ConfigurationError, match="unknown model"):
        build_model("magic")


def test_hits_are_within_possible_range() -> None:
    view = build_view(random_history(120, seed=29))
    result = run_backtest(view, FrequencyModel(), test_draws=40, min_train=40)
    assert all(0 <= value <= DEMO_SPEC.draw_size for value in result.hits)
    assert np.mean(result.hits) == pytest.approx(result.mean_hits)
