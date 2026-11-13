"""Persistence layer: SQLAlchemy engine, schema and repositories.

Public API:

* :class:`~lottery_intelligence.database.engine.Database` -- engine + session
  factory facade (PostgreSQL in production, SQLite for local runs and tests).
* :class:`~lottery_intelligence.database.repositories.DrawRepository` --
  idempotent upsert on ``(lottery, contest, draw_index)``, window queries and
  per-lottery statistics.
* :class:`~lottery_intelligence.database.sinks.DatabaseSink` -- adapts the
  repository to the ``DrawSink`` contract used by the collection service.

Schema lives in :mod:`lottery_intelligence.database.tables`; migrations live in
``migrations/`` (Alembic). Numbers are stored one row per number with a
``position`` column, so column lotteries such as Super Sete and per-number
analytics share the same schema.
"""

from __future__ import annotations

from .engine import Database, create_engine_for_url, create_schema, create_session_factory
from .migrations import alembic_config, database_schema_ready, upgrade_database
from .repositories import SOURCE_KINDS, DrawRepository, LotteryStats
from .sinks import DatabaseSink
from .tables import (
    Base,
    DrawExtraRow,
    DrawNumberRow,
    DrawRow,
    GeneratedTicketRow,
    IngestionRunRow,
    SourceRow,
)

__all__ = [
    "SOURCE_KINDS",
    "Base",
    "Database",
    "DatabaseSink",
    "DrawExtraRow",
    "DrawNumberRow",
    "DrawRepository",
    "DrawRow",
    "GeneratedTicketRow",
    "IngestionRunRow",
    "LotteryStats",
    "SourceRow",
    "TicketRecord",
    "alembic_config",
    "create_engine_for_url",
    "create_schema",
    "create_session_factory",
    "database_schema_ready",
    "upgrade_database",
]
