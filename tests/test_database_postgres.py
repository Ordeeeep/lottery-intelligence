"""Integration tests against a real PostgreSQL server.

Skipped by default: they need ``LI_TEST_DATABASE_URL`` pointing at a disposable
database. As a safety rail, the URL must contain "test" so a stray production
connection string cannot be wiped by the teardown.

    $env:LI_TEST_DATABASE_URL="postgresql+psycopg://lottery:lottery@localhost:5432/lottery_test"
    pytest -m integration
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from lottery_intelligence.database import Base, Database

pytestmark = pytest.mark.integration

URL = os.environ.get("LI_TEST_DATABASE_URL", "")


@pytest.fixture()
def postgres() -> Iterator[Database]:
    if not URL:
        pytest.skip("LI_TEST_DATABASE_URL is not set")
    if "test" not in URL.lower():
        pytest.skip("refusing to touch a database whose URL does not contain 'test'")
    database = Database.from_url(URL)
    Base.metadata.drop_all(database.engine)
    database.create_schema()
    try:
        yield database
    finally:
        Base.metadata.drop_all(database.engine)
        database.dispose()


def test_upsert_roundtrip_on_postgres(postgres: Database, mega_draw: object) -> None:
    from lottery_intelligence.domain.draw import Draw

    assert isinstance(mega_draw, Draw)
    repository = postgres.repository()

    assert repository.upsert([mega_draw]) == 1
    assert repository.upsert([mega_draw]) == 0
    assert repository.count_draws("mega-sena") == 1

    stored = repository.get("mega-sena", mega_draw.contest)
    assert stored is not None
    assert stored.numbers == mega_draw.numbers
    assert stored.source == "caixa"


def test_unique_constraint_on_postgres(postgres: Database) -> None:
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    repository = postgres.repository()
    from datetime import date

    from lottery_intelligence.domain.draw import Draw

    draw = Draw(
        lottery="quina",
        contest=1,
        draw_date=date(2020, 1, 1),
        numbers=(1, 2, 3, 4, 5),
        source="caixa",
    )
    repository.upsert([draw])

    with postgres.session() as session, pytest.raises(IntegrityError):
        session.execute(
            text(
                "INSERT INTO draws (lottery, contest, draw_index, draw_date, source_id) "
                "VALUES ('quina', 1, 0, '2020-01-01', 1)"
            )
        )
        session.commit()
