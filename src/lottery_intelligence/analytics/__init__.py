"""Higher-level analysis: combines statistics with persistence and rules.

Planned modules (Etapa 5):

* ``reports.py`` -- modality reports (summary tables consumed by the dashboard).
* ``expected.py`` -- observed versus theoretically expected values, with the
  sampling uncertainty that makes deviations unremarkable.
* ``backtest.py`` -- retrospective evaluation of strategies against random
  baselines, with strict temporal ordering (no look-ahead).

If ``statistics`` answers "what does the data look like?", ``analytics``
answers "what does it mean, and how does it compare?".
"""

from __future__ import annotations

__all__: list[str] = []
