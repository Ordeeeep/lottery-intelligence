"""Experimental machine learning area.

Public API:

* :class:`~lottery_intelligence.models.datasets.HistoryView` -- features for draw
  ``t`` built strictly from draws ``< t``.
* Baselines in :mod:`~lottery_intelligence.models.baselines` (random, frequency,
  recent, cold) and the optional logistic model in
  :mod:`~lottery_intelligence.models.logistic`.
* :func:`~lottery_intelligence.models.experiments.run_backtest` and
  :func:`~lottery_intelligence.models.experiments.compare_models` -- walk-forward
  evaluation with a proper statistical comparison against the random reference.

Guardrails enforced by design and by tests:

1. Features for contest ``t`` use only draws strictly before ``t``.
2. Every experiment reports the theoretical baseline of a random ticket.
3. Results are descriptive: a model that looks good here has not been shown to
   predict anything, and the report says so.
"""

from __future__ import annotations

from .baselines import (
    ColdModel,
    FrequencyModel,
    RandomModel,
    RankingModel,
    RecentModel,
    TicketModel,
    baseline_models,
)
from .datasets import FEATURE_COLUMNS, HistoryView, feature_names
from .experiments import (
    ALPHA,
    BacktestResult,
    baseline_moments,
    build_model,
    compare_models,
    model_registry,
    run_backtest,
)
from .logistic import LogisticModel, build_logistic_model

__all__ = [
    "ALPHA",
    "FEATURE_COLUMNS",
    "BacktestResult",
    "ColdModel",
    "FrequencyModel",
    "HistoryView",
    "LogisticModel",
    "RandomModel",
    "RankingModel",
    "RecentModel",
    "TicketModel",
    "baseline_models",
    "baseline_moments",
    "build_logistic_model",
    "build_model",
    "compare_models",
    "feature_names",
    "model_registry",
    "run_backtest",
]
