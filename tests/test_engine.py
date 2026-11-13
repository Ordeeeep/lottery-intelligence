"""Tests for engine wiring: schema creation, SQLite pragmas and error mapping."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from lottery_intelligence.database.engine import Database
from lottery_intelligence.database.tables import DrawNumberRow, SourceRow
from lottery_intelligence.exceptions import PersistenceError


def test_create_schema_is_idempotent(database: Database) -> None:
    database.create_schema()
    database.create_schema()
    with database.session() as session:
        assert session.execute(text("SELECT COUNT(*) FROM draws")).scalar_one() == 0


def test_foreign_keys_are_enforced(database: Database) -> None:
    with database.session() as session:
        session.add(DrawNumberRow(draw_id=999, lottery="mega-sena", position=0, value=1))
        with pytest.raises(IntegrityError):
            session.commit()


def test_foreign_keys_pragma_is_on(database: Database) -> None:
    with database.session() as session:
        assert session.execute(text("PRAGMA foreign_keys")).scalar_one() == 1


def test_source_name_is_unique(database: Database) -> None:
    with database.session() as session:
        session.add(SourceRow(name="caixa", kind="official"))
        session.commit()
    with database.session() as session:
        session.add(SourceRow(name="caixa", kind="official"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_repository_from_database(database: Database) -> None:
    repository = database.repository()
    assert repository.count_draws() == 0


def test_dispose_is_safe(database: Database) -> None:
    database.dispose()
    database.dispose()


def test_persistence_error_is_raised_for_missing_schema() -> None:
    broken = Database.from_url("sqlite+pysqlite:///:memory:")
    try:
        with pytest.raises(PersistenceError):
            broken.repository().count_draws()
    finally:
        broken.dispose()
