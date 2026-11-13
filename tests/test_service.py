"""Tests for the collection service: backfill, incremental sync, resume, failures."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

import pytest

from lottery_intelligence.collectors.service import CollectionService
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import SourceUnavailableError

SLUG = "mega-sena"


def make_draws(contest: int, *, count: int = 1, lottery: str = SLUG) -> list[Draw]:
    return [
        Draw(
            lottery=lottery,
            contest=contest,
            draw_index=index,
            draw_date=date(2020, 1, 1),
            numbers=(1, 2, 3, 4, 5, 6),
            source="fake",
        )
        for index in range(count)
    ]


class FakeCollector:
    def __init__(self, latest: int, *, draws_per_contest: int = 1) -> None:
        self.spec: LotterySpec  # set by the factory
        self.latest = latest
        self.draws_per_contest = draws_per_contest
        self.fetched: list[int] = []
        self.failing: set[int] = set()

    def fetch_latest(self) -> list[Draw]:
        return make_draws(self.latest, count=self.draws_per_contest)

    def fetch_contest(self, contest: int, *, force: bool = False) -> list[Draw]:
        self.fetched.append(contest)
        if contest in self.failing:
            raise SourceUnavailableError(f"boom at {contest}", context={"contest": contest})
        return make_draws(contest, count=self.draws_per_contest)


class MemorySink:
    def __init__(self) -> None:
        self.stored: dict[tuple[str, int, int], Draw] = {}

    def known_contests(self, lottery: str) -> set[int]:
        return {contest for (name, contest, _) in self.stored if name == lottery}

    def write(self, draws: Sequence[Draw]) -> int:
        written = 0
        for draw in draws:
            key = (draw.lottery, draw.contest, draw.draw_index)
            if key in self.stored:
                continue
            self.stored[key] = draw
            written += 1
        return written


@pytest.fixture()
def service_factory() -> Any:
    def build(collector: FakeCollector, sink: MemorySink) -> CollectionService:
        def factory(spec: LotterySpec, **_: object) -> FakeCollector:
            collector.spec = spec
            return collector

        return CollectionService(client=object(), sink=sink, collector_factory=factory)  # type: ignore[arg-type]

    return build


def test_full_backfill_collects_every_contest(
    service_factory: Any, catalog: Mapping[str, LotterySpec]
) -> None:
    collector = FakeCollector(latest=3)
    sink = MemorySink()
    report = service_factory(collector, sink).sync(catalog[SLUG], full=True)

    assert report.mode == "full"
    assert report.fetched == 3
    assert report.written == 3
    assert report.skipped == 0
    assert report.failed == 0
    assert report.ok
    assert {contest for (_, contest, _) in sink.stored} == {1, 2, 3}
    assert collector.fetched == [1, 2]


def test_incremental_starts_after_the_last_stored_contest(
    service_factory: Any, catalog: Mapping[str, LotterySpec]
) -> None:
    collector = FakeCollector(latest=5)
    sink = MemorySink()
    for contest in (1, 2, 3):
        sink.write(make_draws(contest))

    report = service_factory(collector, sink).sync(catalog[SLUG])

    assert report.mode == "incremental"
    assert report.first_contest == 4
    assert report.written == 2
    assert collector.fetched == [4]


def test_sync_is_idempotent(service_factory: Any, catalog: Mapping[str, LotterySpec]) -> None:
    collector = FakeCollector(latest=2)
    sink = MemorySink()
    service = service_factory(collector, sink)

    first = service.sync(catalog[SLUG], full=True)
    second = service.sync(catalog[SLUG])

    assert first.written == 2
    assert second.written == 0
    assert second.up_to_date
    assert len(sink.stored) == 2


def test_up_to_date_does_not_touch_the_sink(
    service_factory: Any, catalog: Mapping[str, LotterySpec]
) -> None:
    collector = FakeCollector(latest=2)
    sink = MemorySink()
    sink.write(make_draws(1))
    sink.write(make_draws(2))

    report = service_factory(collector, sink).sync(catalog[SLUG])

    assert report.up_to_date
    assert report.written == 0
    assert collector.fetched == []


def test_failure_on_one_contest_does_not_stop_the_run(
    service_factory: Any, catalog: Mapping[str, LotterySpec]
) -> None:
    collector = FakeCollector(latest=3)
    collector.failing = {2}
    sink = MemorySink()

    report = service_factory(collector, sink).sync(catalog[SLUG], full=True)

    assert report.failed == 1
    assert not report.ok
    assert report.failures[0].contest == 2
    assert "boom" in report.failures[0].error
    assert report.written == 2


def test_limit_caps_the_window(service_factory: Any, catalog: Mapping[str, LotterySpec]) -> None:
    collector = FakeCollector(latest=10)
    sink = MemorySink()

    report = service_factory(collector, sink).sync(catalog[SLUG], full=True, limit=2)

    assert report.written == 2
    assert max(contest for (_, contest, _) in sink.stored) == 2
    assert (report.first_contest, report.last_contest) == (1, 2), (
        "report the window, not the full history"
    )


def test_dry_run_plans_without_writing(
    service_factory: Any, catalog: Mapping[str, LotterySpec]
) -> None:
    collector = FakeCollector(latest=3)
    sink = MemorySink()

    report = service_factory(collector, sink).sync(catalog[SLUG], full=True, dry_run=True)

    assert report.fetched == 3
    assert report.written == 0
    assert sink.stored == {}
    assert collector.fetched == []


def test_force_refetches_stored_contests(
    service_factory: Any, catalog: Mapping[str, LotterySpec]
) -> None:
    collector = FakeCollector(latest=2)
    sink = MemorySink()
    sink.write(make_draws(1))
    sink.write(make_draws(2))

    report = service_factory(collector, sink).sync(catalog[SLUG], force=True)

    assert report.fetched == 2
    assert report.skipped == 0
    assert collector.fetched == [1]


def test_double_draw_lottery_stores_both_draws(
    service_factory: Any, catalog: Mapping[str, LotterySpec]
) -> None:
    collector = FakeCollector(latest=2, draws_per_contest=2)
    sink = MemorySink()

    report = service_factory(collector, sink).sync(catalog["dupla-sena"], full=True)

    assert report.written == 4
    assert len(sink.stored) == 4


def test_report_serializes_to_dict(
    service_factory: Any, catalog: Mapping[str, LotterySpec]
) -> None:
    report = service_factory(FakeCollector(latest=1), MemorySink()).sync(catalog[SLUG], full=True)
    payload = report.as_dict()
    assert payload["lottery"] == SLUG
    assert payload["range"] == [1, 1]
    assert payload["failures"] == []
