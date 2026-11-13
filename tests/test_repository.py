"""Tests for the repository: idempotent upserts, queries and statistics."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime

import pytest

from lottery_intelligence.database.engine import Database
from lottery_intelligence.database.repositories import DrawRepository, LotteryStats
from lottery_intelligence.domain.draw import Draw


def draw(
    contest: int = 1,
    *,
    lottery: str = "mega-sena",
    numbers: tuple[int, ...] = (1, 2, 3, 4, 5, 6),
    draw_index: int = 0,
    extras: dict[str, str] | None = None,
    source: str = "caixa",
) -> Draw:
    return Draw(
        lottery=lottery,
        contest=contest,
        draw_index=draw_index,
        draw_date=date(2020, 1, 1),
        numbers=numbers,
        extras=extras or {},
        source=source,
        source_url=f"https://example.test/{lottery}/{contest}",
    )


def test_upsert_inserts_and_reads_back(repository: DrawRepository) -> None:
    assert repository.upsert([draw(1)]) == 1

    stored = repository.get("mega-sena", 1)
    assert stored is not None
    assert stored.numbers == (1, 2, 3, 4, 5, 6)
    assert stored.draw_date == date(2020, 1, 1)
    assert stored.source == "caixa"
    assert repository.count_draws() == 1


def test_upsert_is_idempotent(repository: DrawRepository) -> None:
    assert repository.upsert([draw(1)]) == 1
    assert repository.upsert([draw(1)]) == 0
    assert repository.count_draws() == 1


def test_double_draws_are_separate_rows(repository: DrawRepository) -> None:
    first = draw(3031, numbers=(13, 16, 18, 21, 27, 28), draw_index=0)
    second = draw(3031, numbers=(3, 11, 16, 18, 32, 37), draw_index=1)

    assert repository.upsert([first, second]) == 2
    assert repository.known_contests("mega-sena") == {3031}
    assert repository.count_draws("mega-sena") == 2
    assert repository.get("mega-sena", 3031, 1) is not None


def test_number_order_is_preserved(repository: DrawRepository) -> None:
    super_sete = draw(
        921,
        lottery="super-sete",
        numbers=(1, 1, 9, 7, 2, 6, 0),
        source="loteriascaixa-api",
    )
    repository.upsert([super_sete])

    stored = repository.get("super-sete", 921)
    assert stored is not None
    assert stored.numbers == (1, 1, 9, 7, 2, 6, 0)


def test_extras_roundtrip(repository: DrawRepository) -> None:
    timemania = draw(
        2466,
        lottery="timemania",
        numbers=(16, 17, 48, 49, 53, 56, 64),
        extras={"time_coracao": "GUARANI /SP"},
    )
    repository.upsert([timemania])

    stored = repository.get("timemania", 2466)
    assert stored is not None
    assert stored.extras == {"time_coracao": "GUARANI /SP"}


def test_source_kind_is_registered(repository: DrawRepository, database: Database) -> None:
    from sqlalchemy import select

    from lottery_intelligence.database.tables import SourceRow

    repository.upsert([draw(1), draw(2, lottery="super-sete", source="loteriascaixa-api")])
    with database.session() as session:
        kinds = {row.name: row.kind for row in session.execute(select(SourceRow)).scalars()}
    assert kinds == {"caixa": "official", "loteriascaixa-api": "mirror"}


def test_republished_draw_is_replaced_with_a_warning(
    repository: DrawRepository, caplog: pytest.LogCaptureFixture
) -> None:
    repository.upsert([draw(1, numbers=(1, 2, 3, 4, 5, 6))])

    with caplog.at_level(logging.WARNING, logger="lottery_intelligence.database.repositories"):
        repository.upsert([draw(1, numbers=(1, 2, 3, 4, 5, 60))])

    stored = repository.get("mega-sena", 1)
    assert stored is not None
    assert stored.numbers == (1, 2, 3, 4, 5, 60)
    assert "republished" in caplog.text
    assert repository.count_draws() == 1


def test_known_contests_and_latest(repository: DrawRepository) -> None:
    repository.upsert([draw(1), draw(3), draw(7)])
    assert repository.known_contests("mega-sena") == {1, 3, 7}
    assert repository.latest_contest("mega-sena") == 7
    assert repository.latest_contest("quina") is None


def test_missing_contests_finds_gaps(repository: DrawRepository) -> None:
    repository.upsert([draw(1), draw(3), draw(4)])
    assert repository.missing_contests("mega-sena") == [2]
    assert repository.missing_contests("quina") == []


def test_list_draws_orders_and_paginates(repository: DrawRepository) -> None:
    repository.upsert([draw(1), draw(2), draw(3)])

    newest = repository.list_draws("mega-sena", limit=2)
    oldest = repository.list_draws("mega-sena", newest_first=False)

    assert [item.contest for item in newest] == [3, 2]
    assert [item.contest for item in oldest] == [1, 2, 3]


def test_stats_aggregate_per_lottery(repository: DrawRepository) -> None:
    repository.upsert(
        [
            draw(1),
            draw(2),
            draw(10, lottery="quina", numbers=(1, 2, 3, 4, 5)),
        ]
    )
    stats = {item.lottery: item for item in repository.stats()}

    assert set(stats) == {"mega-sena", "quina"}
    mega = stats["mega-sena"]
    assert isinstance(mega, LotteryStats)
    assert (mega.draws, mega.first_contest, mega.last_contest) == (2, 1, 2)
    assert mega.first_date == date(2020, 1, 1)
    assert mega.as_dict()["last_date"] == "2020-01-01"


def test_record_run(repository: DrawRepository) -> None:
    run_id = repository.record_run(
        lottery="mega-sena",
        mode="incremental",
        status="ok",
        started_at=datetime(2026, 11, 12, 12, 0, tzinfo=UTC),
        finished_at=datetime(2026, 11, 12, 12, 1, tzinfo=UTC),
        fetched=3,
        written=3,
        skipped=0,
        failed=0,
        app_version="0.3.0",
    )
    assert run_id >= 1


def test_empty_database_queries(repository: DrawRepository) -> None:
    assert repository.known_contests("mega-sena") == set()
    assert repository.count_draws() == 0
    assert repository.stats() == []
    assert repository.get("mega-sena", 1) is None


def test_persistence_error_wraps_database_failure(repository: DrawRepository) -> None:
    """A schema-less database must surface as PersistenceError, not a raw driver error."""
    from lottery_intelligence.database.engine import Database
    from lottery_intelligence.exceptions import PersistenceError

    empty = Database.from_url("sqlite+pysqlite:///:memory:")
    try:
        with pytest.raises(PersistenceError):
            empty.repository().upsert([draw(1)])
    finally:
        empty.dispose()
