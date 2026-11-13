"""Collection orchestration: backfill, incremental update and reporting.

The service decides *what* to fetch and *what* to store; the collector knows how
to talk to a source and the sink knows how to persist. That split is what makes
resuming a 24k-request backfill safe: progress lives in the sink, not in memory.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from ..domain.spec import LotterySpec
from ..exceptions import LotteryIntelligenceError
from ..logging import get_logger
from .base import Collector, build_collector
from .http import HttpClient
from .raw_store import RawStore
from .sinks import DrawSink

_LOG = get_logger(__name__)

Mode = Literal["full", "incremental"]

#: How often to emit a progress log line during long backfills.
PROGRESS_EVERY = 100


@dataclass(frozen=True)
class Failure:
    """One contest that could not be collected."""

    contest: int
    error: str
    context: dict[str, Any] = field(default_factory=dict)


@dataclass
class CollectionReport:
    """Outcome of one ``sync`` run."""

    lottery: str
    mode: Mode
    latest_available: int
    first_contest: int
    last_contest: int
    fetched: int = 0
    written: int = 0
    skipped: int = 0
    failed: int = 0
    failures: list[Failure] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Whether every contest in the window was collected."""
        return self.failed == 0

    @property
    def up_to_date(self) -> bool:
        """Whether there was nothing new to collect."""
        return self.first_contest > self.last_contest

    def as_dict(self) -> dict[str, Any]:
        """JSON-friendly summary used by the CLI and by logs."""
        return {
            "lottery": self.lottery,
            "mode": self.mode,
            "latest_available": self.latest_available,
            "range": [self.first_contest, self.last_contest],
            "fetched": self.fetched,
            "written": self.written,
            "skipped": self.skipped,
            "failed": self.failed,
            "failures": [{"contest": item.contest, "error": item.error} for item in self.failures],
        }


class CollectionService:
    """Coordinates collectors and a sink to keep a lottery history up to date."""

    def __init__(
        self,
        *,
        client: HttpClient,
        sink: DrawSink,
        raw_store: RawStore | None = None,
        collector_factory: Callable[..., Collector] = build_collector,
    ) -> None:
        self._client = client
        self._sink = sink
        self._raw_store = raw_store
        self._collector_factory = collector_factory

    def sync(
        self,
        spec: LotterySpec,
        *,
        full: bool = False,
        limit: int | None = None,
        force: bool = False,
        dry_run: bool = False,
    ) -> CollectionReport:
        """Bring the stored history of ``spec`` up to date.

        Args:
            spec: Lottery to sync.
            full: Start from contest 1 instead of the next missing contest.
            limit: Stop after ``limit`` contests in the window.
            force: Refetch from contest 1, ignoring what is already stored and
                bypassing the raw payload archive.
            dry_run: Plan and fetch nothing; report what would be done.

        Returns:
            A :class:`CollectionReport` with counters and per-contest failures.
        """
        collector = self._collector_factory(spec, client=self._client, raw_store=self._raw_store)
        latest_draws = collector.fetch_latest()
        if not latest_draws:
            raise LotteryIntelligenceError(
                f"{spec.slug}: source returned no draws for the latest contest",
                context={"lottery": spec.slug},
            )
        latest = max(draw.contest for draw in latest_draws)
        known = self._sink.known_contests(spec.slug)
        start = 1 if full or force else (max(known) + 1 if known else 1)
        report = CollectionReport(
            lottery=spec.slug,
            mode="full" if full else "incremental",
            latest_available=latest,
            first_contest=start,
            last_contest=latest,
        )

        if start > latest and not force:
            _LOG.info(
                "collection already up to date",
                extra={"context": {"lottery": spec.slug, "latest": latest}},
            )
            return report
        contests = list(range(start, latest + 1))
        if limit is not None:
            contests = contests[: max(limit, 0)]
        if not contests:
            return report
        report.first_contest = contests[0]
        report.last_contest = contests[-1]

        _LOG.info(
            "collection started",
            extra={
                "context": {
                    "lottery": spec.slug,
                    "mode": report.mode,
                    "range": [report.first_contest, report.last_contest],
                    "planned": len(contests),
                    "dry_run": dry_run,
                }
            },
        )

        for position, contest in enumerate(contests, start=1):
            if contest in known and not force:
                report.skipped += 1
                continue
            if dry_run:
                report.fetched += 1
                continue
            try:
                draws = (
                    latest_draws
                    if contest == latest
                    else collector.fetch_contest(contest, force=force)
                )
                report.fetched += len(draws)
                report.written += self._sink.write(draws)
            except LotteryIntelligenceError as error:
                report.failed += 1
                report.failures.append(
                    Failure(contest=contest, error=str(error), context=dict(error.context))
                )
                _LOG.warning(
                    "contest collection failed",
                    extra={
                        "context": {
                            "lottery": spec.slug,
                            "contest": contest,
                            "error": str(error),
                        }
                    },
                )
            if position % PROGRESS_EVERY == 0:
                _LOG.info(
                    "collection progress",
                    extra={
                        "context": {
                            "lottery": spec.slug,
                            "processed": position,
                            "planned": len(contests),
                            "written": report.written,
                            "failed": report.failed,
                        }
                    },
                )

        _LOG.info("collection finished", extra={"context": report.as_dict()})
        return report


__all__ = ["PROGRESS_EVERY", "CollectionReport", "CollectionService", "Failure", "Mode"]
