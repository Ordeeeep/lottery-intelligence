"""Observed versus expected frequency, with the uncertainty that matters.

The point of this module is to make ordinary randomness look ordinary. With 60
numbers and ``alpha = 0.05``, about 3 numbers will sit outside the interval by
chance alone; the report says so instead of highlighting them as "hot numbers".
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from ..domain.spec import LotterySpec, NumberOrder
from ..statistics.frames import draw_count, require_columns
from ..statistics.frequencies import frequency_table

Z_TO_P_DIVISOR = math.sqrt(2.0)


@dataclass(frozen=True)
class ExpectedComparison:
    """Result of comparing observed and expected counts per number."""

    table: pd.DataFrame
    alpha: float
    draws: int
    universe: int
    significant: int
    significant_bonferroni: int

    @property
    def expected_false_positives(self) -> float:
        """How many numbers would look "significant" purely by chance."""
        return self.alpha * self.universe

    @property
    def summary(self) -> str:
        """One-line, non-alarmist reading of the table."""
        return (
            f"{self.significant} de {self.universe} números fora da faixa esperada "
            f"(alfa={self.alpha}; ~{self.expected_false_positives:.1f} falsos positivos "
            "esperados por azar); "
            f"{self.significant_bonferroni} sobrevivem à correção de Bonferroni"
        )

    def as_dict(self) -> dict[str, float | int | str]:
        return {
            "alpha": self.alpha,
            "draws": self.draws,
            "universe": self.universe,
            "significant": self.significant,
            "significant_bonferroni": self.significant_bonferroni,
            "expected_false_positives": self.expected_false_positives,
            "summary": self.summary,
        }


def variance_per_number(spec: LotterySpec, draws: int) -> float:
    """Variance of the count of one number over ``draws`` draws.

    Unordered lotteries: each draw includes the number with probability
    ``draw_size / universe`` (one Bernoulli per draw).
    Column lotteries: each draw produces one digit per column, so a digit's count
    is a sum of ``draw_size`` independent Bernoullis of ``1 / universe``.
    """
    if spec.numbers.order is NumberOrder.COLUMN:
        probability = 1.0 / spec.universe_size
        return draws * spec.draw_size * probability * (1.0 - probability)
    probability = spec.draw_size / spec.universe_size
    return draws * probability * (1.0 - probability)


def two_sided_p_value(z_score: float) -> float:
    """Normal approximation of a two-sided p-value."""
    return math.erfc(abs(z_score) / Z_TO_P_DIVISOR)


def compare_observed_expected(
    frame: pd.DataFrame, spec: LotterySpec, *, alpha: float = 0.05
) -> ExpectedComparison:
    """Z-scores and p-values for each number's observed count.

    The normal approximation is used deliberately: counts are sums of Bernoullis,
    the histories are long, and the alternative (exact binomial per number) buys
    precision nobody will act on. The p-values are descriptive, not a test of
    "which number will come next".
    """
    require_columns(frame)
    draws = draw_count(frame)
    table = frequency_table(frame, spec)
    variance = variance_per_number(spec, draws)
    std_dev = math.sqrt(variance) if variance > 0 else 0.0
    bonferroni = alpha / spec.universe_size if spec.universe_size else alpha

    z_scores: list[float] = []
    p_values: list[float] = []
    significant: list[bool] = []
    significant_bonferroni: list[bool] = []
    for deviation in table["deviation"].tolist():
        z = float(deviation) / std_dev if std_dev else 0.0
        p = two_sided_p_value(z)
        z_scores.append(z)
        p_values.append(p)
        significant.append(p < alpha)
        significant_bonferroni.append(p < bonferroni)

    enriched = table.assign(
        std_dev=std_dev,
        zscore=z_scores,
        p_value=p_values,
        significant=significant,
        significant_bonferroni=significant_bonferroni,
    )
    return ExpectedComparison(
        table=enriched,
        alpha=alpha,
        draws=draws,
        universe=spec.universe_size,
        significant=sum(significant),
        significant_bonferroni=sum(significant_bonferroni),
    )


__all__ = [
    "ExpectedComparison",
    "compare_observed_expected",
    "two_sided_p_value",
    "variance_per_number",
]
