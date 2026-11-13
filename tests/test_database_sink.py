"""Tests for the database sink and its integration with the collection service."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

import pytest

from lottery_intelligence.collectors.service import CollectionService
from lottery_intelligence.collectors.sinks import DrawSink
from lottery_intelligence.database.repositories import DrawRepository
from lottery_intelligence.database.sinks import DatabaseSink
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.spec import LotterySpec


def make_draw(contest: int, *, lottery: str = "mega-sena") -> Draw:
    return Draw(
        lottery=lottery,
        contest=contest,
        draw_date=date(2020, 1, 1),
        numbers=(1, 2, 3, 4, 5, 6),
        source="caixa",
    )


class FakeCollector:
    def __init__(self, latest: int) -> None:
        self.spec: LotterySpec | None = None
        self.latest = latest
        self.fetched: list[int] = []

    def fetch_latest(self) -> list[Draw]:
        return [make_draw(self.latest)]

    def fetch_contest(self, contest: int, *, force: bool = False) -> list[Draw]:
        self.fetched.append(contest)
        return [make_draw(contest)]


def test_sink_satisfies_the_protocol(repository: DrawRepository) -> None:
    assert isinstance(DatabaseSink(repository), DrawSink)


def test_sink_write_is_idempotent(repository: DrawRepository) -> None:
    sink = DatabaseSink(repository)

    assert sink.write([make_draw(1)]) == 1
    assert sink.write([make_draw(1)]) == 0
    assert sink.known_contests("mega-sena") == {1}
    assert repository.count_draws() == 1


def test_collection_service_persists_into_the_database(
    repository: DrawRepository, catalog: Mapping[str, LotterySpec]
) -> None:
    collector = FakeCollector(latest=3)

    def factory(spec: LotterySpec, **_: object) -> FakeCollector:
        collector.spec = spec
        return collector

    service = CollectionService(
        client=object(),  # type: ignore[arg-type]
        sink=DatabaseSink(repository),
        collector_factory=factory,
    )
    report = service.sync(catalog["mega-sena"], full=True)

    assert report.written == 3
    assert repository.count_draws("mega-sena") == 3
    assert repository.latest_contest("mega-sena") == 3


def test_second_sync_is_a_no_op(
    repository: DrawRepository, catalog: Mapping[str, LotterySpec]
) -> None:
    collector = FakeCollector(latest=2)
    service = CollectionService(
        client=object(),  # type: ignore[arg-type]
        sink=DatabaseSink(repository),
        collector_factory=lambda _spec, **_: collector,
    )

    service.sync(catalog["mega-sena"], full=True)
    second = service.sync(catalog["mega-sena"])

    assert second.up_to_date
    assert second.written == 0
    assert repository.count_draws() == 2


def test_draws_roundtrip_through_the_database(repository: DrawRepository, mega_draw: Draw) -> None:
    sink = DatabaseSink(repository)
    sink.write([mega_draw])

    stored = repository.get("mega-sena", mega_draw.contest)
    assert stored is not None
    assert stored.numbers == mega_draw.numbers
    assert stored.draw_date == mega_draw.draw_date
    assert stored.source == mega_draw.source
    assert stored.source_url == mega_draw.source_url


@pytest.mark.parametrize("lottery", ["mega-sena", "super-sete"])
def test_sink_accepts_any_modality(repository: DrawRepository, lottery: str) -> None:
    draw = make_draw(1, lottery=lottery)
    sink = DatabaseSink(repository)
    assert sink.write([draw]) == 1
    assert sink.known_contests(lottery) == {1}
    assert repository.count_draws(lottery) == 1


def test_sink_ignores_empty_batches(repository: DrawRepository) -> None:
    sink = DatabaseSink(repository)
    assert sink.write([]) == 0
    assert repository.count_draws() == 0
