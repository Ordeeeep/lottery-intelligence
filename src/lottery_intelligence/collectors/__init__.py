"""Collection layer: fetch contest results from external sources.

Planned modules (Etapa 3):

* ``base.py`` -- ``HttpClient`` with timeout, exponential backoff, polite
  rate limiting and structured logging; ``Collector`` protocol shared by all
  providers.
* ``caixa.py`` -- official Caixa JSON API (``servicebus2.caixa.gov.br``) for
  the seven modalities it exposes, plus historical backfill.
* ``mirror.py`` -- documented fallback for Super Sete, which the official
  endpoint does not serve.
* ``normalizer.py`` -- source payload -> :class:`~lottery_intelligence.domain.draw.Draw`.
* ``service.py`` -- orchestrates backfill, incremental update and deduplication.

Design rule: collectors never write to the database. They return validated
``Draw`` objects; persistence is the job of the ``database`` layer.
"""

from __future__ import annotations

__all__: list[str] = []
