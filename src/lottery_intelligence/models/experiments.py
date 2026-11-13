"""Walk-forward backtesting, measured against the random reference.

Every prediction for draw ``t`` is made after training only on draws ``< t``.
The comparison is statistical, not anecdotal: the mean hits of a model are
tested against the hypergeometric (or binomial, for column lotteries) baseline
of a uniform ticket.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from ..analytics.expected import two_sided_p_value
from ..analytics.hits import count_hits
from ..domain.spec import LotterySpec, NumberOrder
from ..exceptions import ConfigurationError, InsufficientDataError
from ..logging import get_logger
from .baselines import ColdModel, FrequencyModel, RandomModel, RecentModel, TicketModel
from .datasets import HistoryView

_LOG = get_logger(__name__)

#: Minimum number of draws before the first prediction.
MIN_TRAIN_DRAWS = 50
#: How many draws to predict by default.
DEFAULT_TEST_DRAWS = 100
#: Training window (draws) used for each refit.
DEFAULT_TRAIN_WINDOW = 500
#: Refit the model every N predictions.
DEFAULT_REFIT_EVERY = 50
#: Seed for the random baseline and any tie-breaking.
DEFAULT_SEED = 42
#: Significance level used to flag an advantage.
ALPHA = 0.01


@dataclass(frozen=True)
class BacktestResult:
    """Outcome of one model on one walk-forward run."""

    model: str
    lottery: str
    test_draws: int
    mean_hits: float
    std_hits: float
    expected_hits: float
    z_score: float
    p_value: float
    prize_hits: int
    hits: tuple[int, ...]
    contests: tuple[int, ...]

    @property
    def verdict(self) -> str:
        """Plain-language reading of the p-value."""
        if self.test_draws == 0:
            return "sem dados"
        if self.p_value < ALPHA and self.z_score > 0:
            return "acima do esperado"
        if self.p_value < ALPHA and self.z_score < 0:
            return "abaixo do esperado"
        return "compatível com o acaso"

    def as_dict(self) -> dict[str, Any]:
        """JSON-friendly summary."""
        return {
            "model": self.model,
            "lottery": self.lottery,
            "test_draws": self.test_draws,
            "mean_hits": round(self.mean_hits, 4),
            "std_hits": round(self.std_hits, 4),
            "expected_hits": round(self.expected_hits, 4),
            "z_score": round(self.z_score, 3),
            "p_value": round(self.p_value, 4),
            "prize_hits": self.prize_hits,
            "verdict": self.verdict,
        }


def baseline_moments(spec: LotterySpec) -> tuple[float, float]:
    """Mean and variance of the hits of a uniform random ticket, per draw.

    Unordered lotteries follow the hypergeometric distribution (drawing without
    replacement); column lotteries are ``pick_size`` independent Bernoullis.
    """
    picks = spec.pick_size
    universe = spec.universe_size
    if spec.numbers.order is NumberOrder.COLUMN:
        probability = 1.0 / universe
        return picks * probability, picks * probability * (1.0 - probability)

    probability = spec.draw_size / universe
    if universe <= 1:
        return picks * probability, 0.0
    variance = picks * probability * (1.0 - probability) * (universe - picks) / (universe - 1)
    return picks * probability, variance


def run_backtest(
    view: HistoryView,
    model: TicketModel,
    *,
    test_draws: int = DEFAULT_TEST_DRAWS,
    train_window: int = DEFAULT_TRAIN_WINDOW,
    refit_every: int = DEFAULT_REFIT_EVERY,
    seed: int = DEFAULT_SEED,
    min_train: int = MIN_TRAIN_DRAWS,
) -> BacktestResult:
    """Predict ``test_draws`` draws in order, retraining only on the past.

    Raises:
        InsufficientDataError: when there are not enough draws to start.
    """
    if view.size <= min_train:
        raise InsufficientDataError(
            f"{view.spec.slug}: need more than {min_train} draws to backtest, got {view.size}",
            context={"lottery": view.spec.slug, "draws": view.size},
        )
    start = max(min_train, view.size - test_draws)
    if start >= view.size:  # pragma: no cover - guarded by the check above
        raise InsufficientDataError(f"{view.spec.slug}: no draws left to predict")

    rng = random.Random(seed)
    model.fit(*view.training_set(start, window=train_window))
    last_fit = start

    hits: list[int] = []
    contests: list[int] = []
    for index in range(start, view.size):
        if index - last_fit >= refit_every:
            model.fit(*view.training_set(index, window=train_window))
            last_fit = index
        ticket = model.predict(view.features_at(index), view.spec, rng)
        hits.append(count_hits(ticket, view.numbers[index], view.spec))
        contests.append(view.contests[index])

    expected, variance = baseline_moments(view.spec)
    sample = np.asarray(hits, dtype=np.float64)
    mean_hits = float(sample.mean()) if sample.size else 0.0
    std_hits = float(sample.std(ddof=0)) if sample.size else 0.0
    standard_error = math.sqrt(variance / sample.size) if variance > 0 and sample.size else 0.0
    z_score = (mean_hits - expected) / standard_error if standard_error else 0.0
    p_value = two_sided_p_value(z_score)
    prize_hits = sum(1 for value in hits if value in view.spec.prize_tiers)

    _LOG.info(
        "backtest finished",
        extra={
            "context": {
                "lottery": view.spec.slug,
                "model": model.name,
                "test_draws": len(hits),
                "mean_hits": round(mean_hits, 3),
                "z": round(z_score, 3),
            }
        },
    )
    return BacktestResult(
        model=model.name,
        lottery=view.spec.slug,
        test_draws=len(hits),
        mean_hits=mean_hits,
        std_hits=std_hits,
        expected_hits=expected,
        z_score=z_score,
        p_value=p_value,
        prize_hits=prize_hits,
        hits=tuple(hits),
        contests=tuple(contests),
    )


def compare_models(
    view: HistoryView,
    models: list[TicketModel],
    *,
    test_draws: int = DEFAULT_TEST_DRAWS,
    train_window: int = DEFAULT_TRAIN_WINDOW,
    refit_every: int = DEFAULT_REFIT_EVERY,
    seed: int = DEFAULT_SEED,
    min_train: int = MIN_TRAIN_DRAWS,
) -> tuple[pd.DataFrame, dict[str, BacktestResult]]:
    """Run several models on the same window and collect a comparison table."""
    rows: list[dict[str, Any]] = []
    results: dict[str, BacktestResult] = {}
    for model in models:
        result = run_backtest(
            view,
            model,
            test_draws=test_draws,
            train_window=train_window,
            refit_every=refit_every,
            seed=seed,
            min_train=min_train,
        )
        results[model.name] = result
        rows.append(
            {
                "model": result.model,
                "test_draws": result.test_draws,
                "mean_hits": result.mean_hits,
                "expected_hits": result.expected_hits,
                "z_score": result.z_score,
                "p_value": result.p_value,
                "prize_hits": result.prize_hits,
                "verdict": result.verdict,
            }
        )
    columns = [
        "model",
        "test_draws",
        "mean_hits",
        "expected_hits",
        "z_score",
        "p_value",
        "prize_hits",
        "verdict",
    ]
    return pd.DataFrame(rows, columns=columns), results


def model_registry() -> dict[str, Any]:
    """Model name to factory, used by the CLI."""
    from .logistic import build_logistic_model

    return {
        "random": RandomModel,
        "frequency": FrequencyModel,
        "recent": RecentModel,
        "cold": ColdModel,
        "logistic": build_logistic_model,
    }


def build_model(name: str) -> TicketModel:
    """Instantiate a model by name.

    Raises:
        ConfigurationError: if the name is unknown.
    """
    registry = model_registry()
    try:
        factory = registry[name]
    except KeyError:
        raise ConfigurationError(
            f"unknown model {name!r}",
            context={"model": name, "known": ", ".join(registry)},
        ) from None
    model: TicketModel = factory()
    return model


__all__ = [
    "ALPHA",
    "DEFAULT_REFIT_EVERY",
    "DEFAULT_SEED",
    "DEFAULT_TEST_DRAWS",
    "DEFAULT_TRAIN_WINDOW",
    "MIN_TRAIN_DRAWS",
    "BacktestResult",
    "baseline_moments",
    "build_model",
    "compare_models",
    "model_registry",
    "run_backtest",
]
