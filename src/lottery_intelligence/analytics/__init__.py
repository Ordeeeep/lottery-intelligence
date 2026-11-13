"""Higher-level analysis: combines statistics with rules and persistence.

* :mod:`~lottery_intelligence.analytics.expected` -- observed versus theoretically
  expected frequencies, with the sampling uncertainty that makes deviations
  unremarkable.
* :mod:`~lottery_intelligence.analytics.reports` -- one report object per modality,
  shared by the CLI and (later) the dashboard.

If ``statistics`` answers "what does the data look like?", ``analytics`` answers
"what does it mean, and how does it compare?".
"""

from __future__ import annotations

from .expected import ExpectedComparison, compare_observed_expected, two_sided_p_value
from .reports import LotteryReport, build_report, period_comparison, report_from_frame

__all__ = [
    "ExpectedComparison",
    "LotteryReport",
    "build_report",
    "compare_observed_expected",
    "period_comparison",
    "report_from_frame",
    "two_sided_p_value",
]
