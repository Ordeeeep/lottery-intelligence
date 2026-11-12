"""Ticket generation: strategies that build valid combinations.

Planned modules (Etapa 6):

* ``base.py`` -- ``Strategy`` protocol, ``GenerationRequest`` and
  ``GeneratedTicket`` models, constraint validation and deduplication.
* ``strategies.py`` -- random, frequency-weighted, balanced parity, numeric
  band spread, sum-bounded, anti-clustering and user-defined strategies.
* ``compare.py`` -- side-by-side characteristics of strategies.

Every strategy samples from the same uniform space of valid combinations; the
strategies only reshape *which* combinations are produced. None of them changes
the probability of winning, and the public API documents that explicitly.
"""

from __future__ import annotations

__all__: list[str] = []
