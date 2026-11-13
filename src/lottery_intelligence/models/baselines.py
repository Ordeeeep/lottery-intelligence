"""Reference models. The random one is the yardstick every experiment needs.

Baselines are deliberately simple and deterministic (except the random one):
if a complex model cannot beat "pick the most frequent numbers", that is the
result -- and it is worth publishing.
"""

from __future__ import annotations

import random
from typing import Protocol, runtime_checkable

import numpy as np
import pandas as pd

from ..domain.spec import LotterySpec
from ..generators.base import choose_uniform
from .datasets import FEATURE_COLUMNS


@runtime_checkable
class TicketModel(Protocol):
    """What the backtester needs from a model."""

    name: str
    description: str

    def fit(self, features: np.ndarray, labels: np.ndarray) -> None:
        """Learn from rows describing past draws (``features``/``labels``)."""
        ...

    def predict(
        self, features: pd.DataFrame, spec: LotterySpec, rng: random.Random
    ) -> tuple[int, ...]:
        """Choose ``pick_size`` numbers for the draw described by ``features``."""
        ...


class RandomModel:
    """Uniform random tickets -- the honest reference."""

    name = "random"
    description = "Escolhe dezenas uniformemente ao acaso."

    def fit(self, features: np.ndarray, labels: np.ndarray) -> None:
        """Randomness needs no training."""
        return

    def predict(
        self, features: pd.DataFrame, spec: LotterySpec, rng: random.Random
    ) -> tuple[int, ...]:
        return choose_uniform(rng, spec)


class RankingModel:
    """Takes the ``pick_size`` numbers with the best (or worst) feature value."""

    description = ""

    def __init__(self, column: str, *, ascending: bool = False) -> None:
        if column not in FEATURE_COLUMNS:
            raise ValueError(f"unknown feature column: {column}")
        self.column = column
        self.ascending = ascending

    def fit(self, features: np.ndarray, labels: np.ndarray) -> None:
        """Ranking models are stateless: the feature already carries the signal."""
        return

    def predict(
        self, features: pd.DataFrame, spec: LotterySpec, rng: random.Random
    ) -> tuple[int, ...]:
        ordered = features.sort_values(
            [self.column, "number"], ascending=[self.ascending, True], kind="stable"
        )
        chosen = ordered["number"].to_numpy()[: spec.pick_size]
        return tuple(int(value) for value in chosen)


class FrequencyModel(RankingModel):
    """Most drawn numbers over the whole history seen so far."""

    name = "frequency"
    description = "Escolhe as dezenas mais sorteadas no histórico disponível."

    def __init__(self) -> None:
        super().__init__("frequency_all", ascending=False)


class RecentModel(RankingModel):
    """Most drawn numbers in the last 50 draws."""

    name = "recent"
    description = "Escolhe as dezenas mais sorteadas nos últimos 50 sorteios."

    def __init__(self) -> None:
        super().__init__("frequency_50", ascending=False)


class ColdModel(RankingModel):
    """Least drawn numbers -- a control: if 'hot' numbers worked, this should fail."""

    name = "cold"
    description = "Escolhe as dezenas menos sorteadas (grupo de controle)."

    def __init__(self) -> None:
        super().__init__("frequency_all", ascending=True)


def baseline_models() -> list[TicketModel]:
    """The reference models, in presentation order."""
    return [RandomModel(), FrequencyModel(), RecentModel(), ColdModel()]


__all__ = [
    "ColdModel",
    "FrequencyModel",
    "RandomModel",
    "RankingModel",
    "RecentModel",
    "TicketModel",
    "baseline_models",
]
