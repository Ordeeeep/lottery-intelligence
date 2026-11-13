"""Command line interface: ``lottery-intel`` (or ``python -m lottery_intelligence``)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import __version__
from .collectors.http import HttpClient
from .collectors.raw_store import RawStore
from .collectors.service import CollectionReport, CollectionService, Failure
from .collectors.sinks import DrawSink, JsonlDrawSink
from .database.engine import Database
from .database.migrations import upgrade_database
from .database.repositories import DrawRepository, LotteryStats
from .database.sinks import DatabaseSink
from .domain.registry import load_catalog
from .domain.spec import LotterySpec
from .exceptions import LotteryIntelligenceError, UnknownLotteryError
from .logging import configure_logging, get_logger
from .settings import get_settings

_LOG = get_logger(__name__)

_LEFT_ALIGNED_COLUMNS = frozenset({0, 1, 2})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lottery-intel",
        description="Statistical analysis of Brazilian lottery results.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=None,
        help="directory with the lottery catalog (defaults to LI_CONFIG_DIR or config/lotteries)",
    )
    parser.add_argument(
        "--log-format",
        choices=("console", "json"),
        default=None,
        help="log renderer (defaults to LI_LOG_FORMAT)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    _add_lotteries_parser(subparsers)
    _add_collect_parser(subparsers)
    _add_db_parser(subparsers)
    return parser


def _add_lotteries_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("lotteries", help="list the modalities in the catalog")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.set_defaults(handler=_handle_lotteries)


def _add_collect_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "collect",
        help="download historical results and store them",
        description=(
            "Collect results from the configured source. Incremental by default: "
            "only contests missing from the store are fetched."
        ),
    )
    parser.add_argument(
        "--lottery",
        dest="lotteries",
        action="append",
        metavar="SLUG",
        help="lottery slug (repeatable), e.g. --lottery mega-sena",
    )
    parser.add_argument("--all", action="store_true", help="every lottery in the catalog")
    parser.add_argument(
        "--full",
        action="store_true",
        help="start from contest 1 instead of the first missing contest",
    )
    parser.add_argument("--limit", type=int, default=None, help="maximum contests per lottery")
    parser.add_argument("--force", action="store_true", help="refetch contests already stored")
    parser.add_argument("--dry-run", action="store_true", help="plan only, store nothing")
    parser.add_argument(
        "--sink",
        choices=("files", "database"),
        default="files",
        help=(
            "where to store results: files (NDJSON under data/processed) "
            "or database (LI_DATABASE_URL)"
        ),
    )
    parser.add_argument("--json", action="store_true", help="emit machine-readable report")
    parser.set_defaults(handler=_handle_collect)


def _add_db_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("db", help="inspect or initialize the analytical database")
    db_subparsers = parser.add_subparsers(dest="db_command", required=True)

    init = db_subparsers.add_parser("init", help="create the schema if it does not exist")
    init.set_defaults(handler=_handle_db, db_command="init")

    stats = db_subparsers.add_parser("stats", help="show what is stored, per lottery")
    stats.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    stats.set_defaults(handler=_handle_db, db_command="stats")


def _handle_lotteries(args: argparse.Namespace) -> int:
    catalog = load_catalog(args.config_dir)
    specs = [catalog[slug] for slug in sorted(catalog)]
    if args.json:
        serialized = [spec.model_dump(mode="json") for spec in specs]
        print(json.dumps(serialized, ensure_ascii=False, indent=2))
        return 0
    print(_render_table(specs))
    return 0


def _handle_collect(args: argparse.Namespace) -> int:
    if not args.all and not args.lotteries:
        print("error: informe --lottery <slug> ou --all", file=sys.stderr)
        return 2

    catalog = load_catalog(args.config_dir)
    slugs: list[str] = sorted(catalog) if args.all else list(args.lotteries)
    specs: list[LotterySpec] = []
    for slug in slugs:
        if slug not in catalog:
            raise UnknownLotteryError(slug, tuple(catalog))
        specs.append(catalog[slug])

    settings = get_settings()
    raw_store = RawStore(settings.raw_dir)
    database: Database | None = None
    repository: DrawRepository | None = None
    sink: DrawSink
    if args.sink == "database":
        database = Database.from_settings(settings)
        upgrade_database(settings.database_url)
        repository = database.repository()
        sink = DatabaseSink(repository)
    else:
        sink = JsonlDrawSink(settings.processed_dir)

    reports: list[CollectionReport] = []
    try:
        with HttpClient(
            timeout=settings.http_timeout,
            max_retries=settings.http_max_retries,
            backoff=settings.http_backoff,
            min_interval=settings.http_min_interval,
            user_agent=settings.http_user_agent,
        ) as client:
            service = CollectionService(client=client, sink=sink, raw_store=raw_store)
            for spec in specs:
                started_at = datetime.now(tz=UTC)
                report = service.sync(
                    spec,
                    full=args.full,
                    limit=args.limit,
                    force=args.force,
                    dry_run=args.dry_run,
                )
                reports.append(report)
                if repository is not None:
                    repository.record_run(
                        lottery=report.lottery,
                        mode=report.mode,
                        status="ok" if report.ok else "partial",
                        started_at=started_at,
                        finished_at=datetime.now(tz=UTC),
                        fetched=report.fetched,
                        written=report.written,
                        skipped=report.skipped,
                        failed=report.failed,
                        error_summary=_failure_summary(report),
                        app_version=__version__,
                    )
    finally:
        if database is not None:
            database.dispose()

    if args.json:
        print(json.dumps([report.as_dict() for report in reports], ensure_ascii=False, indent=2))
    else:
        print(_render_reports(reports))
    return 0 if all(report.ok for report in reports) else 1


def _handle_db(args: argparse.Namespace) -> int:
    settings = get_settings()
    database = Database.from_settings(settings)
    try:
        if args.db_command == "init":
            upgrade_database(settings.database_url)
            print(f"schema pronto em {settings.database_url}")
            return 0
        stats = database.repository().stats()
        if args.json:
            print(json.dumps([item.as_dict() for item in stats], ensure_ascii=False, indent=2))
            return 0
        if not stats:
            print(
                "banco vazio: rode 'lottery-intel db init' e depois "
                "'lottery-intel collect --sink database'"
            )
            return 0
        print(_render_stats(stats))
        return 0
    finally:
        database.dispose()


def _failure_summary(report: CollectionReport) -> str | None:
    """First failures, short enough to fit in a database column."""
    if not report.failures:
        return None
    return "; ".join(f"{item.contest}: {item.error}" for item in report.failures[:5])


# ------------------------------------------------------------------- rendering


def _format_row(
    cells: Sequence[str],
    widths: Sequence[int],
    left: frozenset[int] = _LEFT_ALIGNED_COLUMNS,
) -> str:
    """Join cells with per-column alignment."""
    return "  ".join(
        f"{cell:<{width}}" if index in left else f"{cell:>{width}}"
        for index, (cell, width) in enumerate(zip(cells, widths, strict=True))
    )


def _render_table(specs: list[LotterySpec]) -> str:
    rows = [
        (
            spec.slug,
            spec.name,
            str(spec.pick_size),
            str(spec.draw_size),
            str(spec.universe_size),
            f"{spec.outcome_space:,}",
            ", ".join(spec.extra_keys) or "-",
        )
        for spec in specs
    ]
    widths = [max(len(row[index]) for row in rows) for index in range(len(rows[0]))]
    headers = ("SLUG", "NAME", "PICK", "DRAW", "UNIVERSE", "OUTCOMES", "EXTRAS")
    header = _format_row(headers, widths)
    return "\n".join([header, "-" * len(header), *(_format_row(row, widths) for row in rows)])


def _render_reports(reports: list[CollectionReport]) -> str:
    rows = [
        (
            report.lottery,
            report.mode,
            str(report.latest_available),
            "-" if report.up_to_date else f"{report.first_contest}-{report.last_contest}",
            str(report.fetched),
            str(report.written),
            str(report.skipped),
            str(report.failed),
        )
        for report in reports
    ]
    widths = [max(len(row[index]) for row in rows) for index in range(len(rows[0]))]
    headers = ("LOTTERY", "MODE", "LATEST", "RANGE", "FETCHED", "WRITTEN", "SKIPPED", "FAILED")
    header = _format_row(headers, widths)
    lines = [header, "-" * len(header), *(_format_row(row, widths) for row in rows)]
    failures = [failure for report in reports for failure in report.failures]
    if failures:
        lines.append("")
        lines.append(f"{len(failures)} contest(s) failed; first 10:")
        lines.extend(
            f"  {report.lottery}#{failure.contest}: {failure.error}"
            for report, failure in _first_failures(reports)
        )
    return "\n".join(lines)


def _first_failures(
    reports: list[CollectionReport], limit: int = 10
) -> list[tuple[CollectionReport, Failure]]:
    collected: list[tuple[CollectionReport, Failure]] = []
    for report in reports:
        for failure in report.failures:
            collected.append((report, failure))
            if len(collected) >= limit:
                return collected
    return collected


def _render_stats(stats: Sequence[LotteryStats]) -> str:
    rows = [
        (
            item.lottery,
            str(item.draws),
            f"{item.first_contest}-{item.last_contest}" if item.first_contest else "-",
            item.first_date.isoformat() if item.first_date else "-",
            item.last_date.isoformat() if item.last_date else "-",
        )
        for item in stats
    ]
    widths = [max(len(row[index]) for row in rows) for index in range(len(rows[0]))]
    headers = ("LOTTERY", "DRAWS", "CONTEST RANGE", "FIRST DATE", "LAST DATE")
    left = frozenset({0, 2, 3, 4})
    header = _format_row(headers, widths, left)
    return "\n".join([header, "-" * len(header), *(_format_row(row, widths, left) for row in rows)])


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. Returns a process exit code."""
    parser = build_parser()
    args: Any = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(
        level=settings.log_level,
        json_output=(args.log_format or settings.log_format) == "json",
        force=True,
    )
    try:
        handler = args.handler
        result: int = handler(args)
        return result
    except LotteryIntelligenceError as error:
        _LOG.error(str(error), extra={"context": error.context})
        return 1


if __name__ == "__main__":  # pragma: no cover - exercised through ``main``
    sys.exit(main())
