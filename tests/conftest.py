"""Shared fixtures."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from datetime import date

import pytest

from lottery_intelligence.database.engine import Database
from lottery_intelligence.database.repositories import DrawRepository
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.registry import load_catalog
from lottery_intelligence.domain.spec import LotterySpec


@pytest.fixture(scope="session")
def catalog() -> Mapping[str, LotterySpec]:
    """The catalog shipped with the repository."""
    return load_catalog()


@pytest.fixture()
def mega_sena(catalog: Mapping[str, LotterySpec]) -> LotterySpec:
    return catalog["mega-sena"]


@pytest.fixture()
def timemania(catalog: Mapping[str, LotterySpec]) -> LotterySpec:
    return catalog["timemania"]


@pytest.fixture()
def super_sete(catalog: Mapping[str, LotterySpec]) -> LotterySpec:
    return catalog["super-sete"]


@pytest.fixture()
def mega_draw() -> Draw:
    return Draw(
        lottery="mega-sena",
        contest=3084,
        draw_date=date(2026, 11, 10),
        numbers=(6, 14, 22, 30, 31, 37),
        source="caixa",
        source_url="https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena/3084",
    )


@pytest.fixture()
def database() -> Iterator[Database]:
    """In-memory SQLite database with the full schema (shared connection)."""
    db = Database.from_url("sqlite+pysqlite:///:memory:")
    db.create_schema()
    try:
        yield db
    finally:
        db.dispose()


@pytest.fixture()
def repository(database: Database) -> DrawRepository:
    return database.repository()
