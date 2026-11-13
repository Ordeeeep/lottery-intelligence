"""Supervised model: one logistic regression per number, per refit.

The task is "will this number appear in the next draw?", trained on rows built
only from previous draws. It is a deliberately simple model: with a fair lottery
there is nothing to learn, and a simple model makes that visible instead of
hiding it behind capacity.
"""

from __future__ import annotations

import random

import numpy as np
import pandas as pd

from ..domain.spec import LotterySpec
from ..exceptions import GenerationError
from ..logging import get_logger
from .datasets import FEATURE_COLUMNS

_LOG = get_logger(__name__)


class LogisticModel:
    """Rank numbers by ``P(appears in the next draw)`` from a logistic regression."""

    name = "logistic"
    description = "Regressão logística por dezena, com features só do passado."

    def __init__(self, *, max_iter: int = 300, c: float = 1.0) -> None:
        self.max_iter = max_iter
        self.c = c
        self._estimator: object | None = None
        self._fallback = False

    @property
    def fitted(self) -> bool:
        """Whether the estimator learned something usable."""
        return self._estimator is not None and not self._fallback

    def fit(self, features: np.ndarray, labels: np.ndarray) -> None:
        """Train on the rows describing past draws."""
        from sklearn.linear_model import LogisticRegression

        if features.size == 0 or labels.size == 0:
            self._fallback = True
            return
        if len(np.unique(labels)) < 2:
            # A single class cannot be learned; fall back to uniform scoring.
            _LOG.debug("logistic model falling back: single class in training labels")
            self._fallback = True
            return
        estimator = LogisticRegression(max_iter=self.max_iter, C=self.c, solver="lbfgs")
        estimator.fit(features, labels)
        self._estimator = estimator
        self._fallback = False

    def predict(
        self, features: pd.DataFrame, spec: LotterySpec, rng: random.Random
    ) -> tuple[int, ...]:
        """Pick the most likely numbers, or a random ticket if unfit."""
        if not self.fitted:
            from ..generators.base import choose_uniform

            return choose_uniform(rng, spec)

        from sklearn.linear_model import LogisticRegression

        estimator = self._estimator
        assert isinstance(estimator, LogisticRegression)
        matrix = features[list(FEATURE_COLUMNS)].to_numpy()
        probabilities = estimator.predict_proba(matrix)[:, 1]
        order = np.argsort(-probabilities, kind="stable")[: spec.pick_size]
        numbers = features["number"].to_numpy()[order]
        return tuple(sorted(int(value) for value in numbers))


def build_logistic_model() -> LogisticModel:
    """Factory used by the CLI/experiments registry."""
    try:
        import sklearn  # noqa: F401
    except ImportError as error:  # pragma: no cover - exercised only without the extra
        raise GenerationError(
            "scikit-learn is not installed",
            context={"hint": "pip install 'lottery-intelligence[ml]'"},
        ) from error
    return LogisticModel()


__all__ = ["LogisticModel", "build_logistic_model"]
