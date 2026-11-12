"""Experimental machine learning area.

Planned modules (Etapa 8):

* ``datasets.py`` -- feature construction from draws *up to time t* only.
* ``baselines.py`` -- uniform random and frequency-based reference models.
* ``experiments.py`` -- walk-forward (expanding window) validation, metrics and
  comparison against the random baseline.
* ``registry.py`` -- experiment metadata so results are reproducible.

Guardrails enforced by design and by tests:

1. Features for contest ``t`` may only use draws strictly before ``t``.
2. Every experiment reports a random baseline computed on the same splits.
3. Results are reported as descriptive, never as predictive claims.
"""

from __future__ import annotations

__all__: list[str] = []
