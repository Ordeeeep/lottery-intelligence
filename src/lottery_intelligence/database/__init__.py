"""Persistence layer: SQLAlchemy engine, schema and repositories.

Planned modules (Etapa 4):

* ``engine.py`` -- engine/session factory (PostgreSQL in production, SQLite for
  local runs and tests).
* ``tables.py`` -- declarative schema: ``draws``, ``draw_numbers``, ``sources``,
  ``ingestion_runs``.
* ``repositories.py`` -- ``DrawRepository`` with idempotent upsert on
  ``(lottery, contest, draw_index)`` and window queries used by analytics.
* ``migrations/`` -- Alembic revisions.

The schema stores numbers in a child table (one row per number, with a
``position`` column) so that column lotteries such as Super Sete and
per-number queries are both supported without schema changes.
"""

from __future__ import annotations

__all__: list[str] = []
