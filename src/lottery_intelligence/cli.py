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
from .analytics.reports import LotteryReport, report_from_frame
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
from .exceptions import GenerationError, LotteryIntelligenceError, UnknownLotteryError
from .generators.base import (
    DISCLAIMER,
    GenerationRequest,
    GenerationResult,
    TicketConstraints,
    ticket_stats,
)
from .generators.compare import compare_strategies, random_seed
from .generators.strategies import (
    available_strategies,
    build_strategy,
    requires_history,
    strategy_descriptions,
)
from .logging import configure_logging, get_logger
from .models.datasets import HistoryView
from .models.experiments import (
    ALPHA,
    DEFAULT_REFIT_EVERY,
    DEFAULT_SEED,
    DEFAULT_TEST_DRAWS,
    DEFAULT_TRAIN_WINDOW,
    build_model,
    compare_models,
    model_registry,
)
from .settings import get_settings
from .statistics.frames import draw_frame
from .statistics.frequencies import frequency_table
from .statistics.periods import last_draws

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
    _add_stats_parser(subparsers)
    _add_generate_parser(subparsers)
    _add_ml_parser(subparsers)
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


def _add_stats_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "stats",
        help="statistical report for one modality (reads from the database)",
        description=(
            "Descriptive statistics of the stored history: frequency, gaps, parity, "
            "bands, sums, consecutive sequences and repeats between contests. "
            "Observed values are always shown next to the expected ones."
        ),
    )
    parser.add_argument("--lottery", required=True, metavar="SLUG", help="e.g. mega-sena")
    parser.add_argument(
        "--window",
        type=int,
        default=None,
        help="restrict the analysis to the last N draws",
    )
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.set_defaults(handler=_handle_stats)


def _add_generate_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    descriptions = strategy_descriptions()
    parser = subparsers.add_parser(
        "generate",
        help="generate valid tickets with a strategy",
        description=(
            "Generate valid tickets. Strategies reshape which combinations appear; "
            "none of them changes the probability of winning."
        ),
        epilog="Estratégias: "
        + "; ".join(f"{name} ({text})" for name, text in descriptions.items()),
    )
    parser.add_argument("--lottery", required=True, metavar="SLUG", help="e.g. mega-sena")
    parser.add_argument("--count", "-n", type=int, default=1, help="how many tickets")
    parser.add_argument(
        "--strategy",
        choices=available_strategies(),
        default="random",
        help="generation strategy (default: random)",
    )
    parser.add_argument("--seed", type=int, default=None, help="seed for reproducibility")
    parser.add_argument(
        "--compare",
        action="store_true",
        help="compare every strategy side by side instead of generating",
    )
    parser.add_argument(
        "--from-history",
        action="store_true",
        help="use stored draws as frequency weights (needs data in the database)",
    )
    parser.add_argument("--sum-min", type=int, default=None, help="minimum ticket sum")
    parser.add_argument("--sum-max", type=int, default=None, help="maximum ticket sum")
    parser.add_argument("--evens-min", type=int, default=None, help="minimum even numbers")
    parser.add_argument("--evens-max", type=int, default=None, help="maximum even numbers")
    parser.add_argument("--min-bands", type=int, default=None, help="minimum distinct bands")
    parser.add_argument("--max-run", type=int, default=None, help="maximum consecutive run")
    parser.add_argument("--require", default=None, metavar="N,N,...", help="numbers to include")
    parser.add_argument("--exclude", default=None, metavar="N,N,...", help="numbers to avoid")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.set_defaults(handler=_handle_generate)


def _add_ml_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "ml",
        help="experimental: walk-forward backtesting against the random baseline",
        description=(
            "Predict each of the last N draws using only the draws before it, then compare "
            "the mean hits against the theoretical random baseline. This is an experiment "
            "about whether a pattern exists -- not a predictor."
        ),
        epilog="Modelos: " + ", ".join(model_registry()),
    )
    parser.add_argument("--lottery", required=True, metavar="SLUG", help="e.g. mega-sena")
    parser.add_argument(
        "--models",
        default=None,
        metavar="A,B",
        help="comma-separated models (default: all)",
    )
    parser.add_argument("--test-draws", type=int, default=None, help="how many draws to predict")
    parser.add_argument(
        "--train-window", type=int, default=DEFAULT_TRAIN_WINDOW, help="training draws per refit"
    )
    parser.add_argument(
        "--refit-every", type=int, default=DEFAULT_REFIT_EVERY, help="refit every N predictions"
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="seed for the baseline")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.set_defaults(handler=_handle_ml)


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


def _handle_generate(args: argparse.Namespace) -> int:
    catalog = load_catalog(args.config_dir)
    if args.lottery not in catalog:
        raise UnknownLotteryError(args.lottery, tuple(catalog))
    spec = catalog[args.lottery]
    settings = get_settings()
    constraints = _build_constraints(args)
    frequencies = _load_frequencies(spec, settings) if args.from_history else None
    seed = args.seed if args.seed is not None else random_seed()

    if args.compare:
        table = compare_strategies(
            spec,
            games=args.count,
            seed=seed,
            frequencies=frequencies,
            constraints=constraints,
        )
        if args.json:
            print(json.dumps(_comparison_records(table), ensure_ascii=False, indent=2))
            return 0
        print(_render_comparison(table))
        return 0

    if requires_history(args.strategy) and frequencies is None:
        print(
            "aviso: estratégia 'frequency' sem histórico no banco; usando pesos uniformes "
            "(rode 'collect --sink database' ou passe --from-history)",
            file=sys.stderr,
        )

    strategy = build_strategy(args.strategy, spec, frequencies=frequencies)
    result = strategy.generate(
        GenerationRequest(count=args.count, seed=seed, constraints=constraints)
    )
    if args.json:
        print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
        return 0
    print(_render_tickets(result))
    return 0


def _build_constraints(args: argparse.Namespace) -> TicketConstraints:
    return TicketConstraints(
        evens_min=args.evens_min,
        evens_max=args.evens_max,
        sum_min=args.sum_min,
        sum_max=args.sum_max,
        min_bands=args.min_bands,
        max_consecutive_run=args.max_run,
        required=_parse_number_list(args.require, option="--require"),
        excluded=_parse_number_list(args.exclude, option="--exclude"),
    )


def _parse_number_list(text: str | None, *, option: str) -> frozenset[int]:
    if not text:
        return frozenset()
    values: set[int] = set()
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        try:
            values.add(int(part))
        except ValueError as error:
            raise GenerationError(
                f"{option}: {part!r} não é um número válido",
                context={"option": option, "value": part},
            ) from error
    return frozenset(values)


def _load_frequencies(spec: LotterySpec, settings: Any) -> dict[int, int] | None:
    database = Database.from_settings(settings)
    try:
        draws = database.repository().list_draws(spec.slug, newest_first=False)
    except LotteryIntelligenceError as error:
        _LOG.warning(
            "history unavailable, falling back to uniform weights",
            extra={"context": {"lottery": spec.slug, "error": str(error)}},
        )
        return None
    finally:
        database.dispose()
    if not draws:
        return None
    table = frequency_table(draw_frame(draws), spec)
    return {int(row["number"]): int(row["count"]) for row in table.to_dict("records")}


def _handle_ml(args: argparse.Namespace) -> int:
    catalog = load_catalog(args.config_dir)
    if args.lottery not in catalog:
        raise UnknownLotteryError(args.lottery, tuple(catalog))
    spec = catalog[args.lottery]
    settings = get_settings()

    database = Database.from_settings(settings)
    try:
        draws = database.repository().list_draws(spec.slug, newest_first=False)
    finally:
        database.dispose()

    if not draws:
        print(
            f"error: nenhum sorteio de {spec.slug} no banco; rode "
            f"'lottery-intel collect --lottery {spec.slug} --sink database'",
            file=sys.stderr,
        )
        return 1

    view = HistoryView.from_frame(draw_frame(draws), spec)
    names = (
        [name.strip() for name in args.models.split(",") if name.strip()]
        if args.models
        else list(model_registry())
    )
    models = [build_model(name) for name in names]
    table, results = compare_models(
        view,
        models,
        test_draws=args.test_draws if args.test_draws is not None else DEFAULT_TEST_DRAWS,
        train_window=args.train_window,
        refit_every=args.refit_every,
        seed=args.seed,
    )

    if args.json:
        print(json.dumps([results[name].as_dict() for name in names], ensure_ascii=False, indent=2))
        return 0
    print(_render_backtest(table))
    return 0


def _failure_summary(report: CollectionReport) -> str | None:
    """First failures, short enough to fit in a database column."""
    if not report.failures:
        return None
    return "; ".join(f"{item.contest}: {item.error}" for item in report.failures[:5])


def _handle_stats(args: argparse.Namespace) -> int:
    catalog = load_catalog(args.config_dir)
    if args.lottery not in catalog:
        raise UnknownLotteryError(args.lottery, tuple(catalog))
    spec = catalog[args.lottery]
    settings = get_settings()

    database = Database.from_settings(settings)
    try:
        draws = database.repository().list_draws(spec.slug, newest_first=False)
    finally:
        database.dispose()

    if not draws:
        print(
            f"error: nenhum sorteio de {spec.slug} no banco; rode "
            f"'lottery-intel collect --lottery {spec.slug} --sink database'",
            file=sys.stderr,
        )
        return 1

    frame = draw_frame(draws)
    if args.window is not None:
        frame = last_draws(frame, args.window)
    report = report_from_frame(frame, spec)

    if args.json:
        print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
        return 0
    print(_render_report(report))
    return 0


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


def _render_report(report: LotteryReport) -> str:
    """Human-readable statistical report (the JSON version is ``report.as_dict()``)."""
    spec = report.spec
    period = (
        f"{report.first_date:%d/%m/%Y} a {report.last_date:%d/%m/%Y}"
        if report.first_date and report.last_date
        else "-"
    )
    sums = report.sums
    repeats = report.repeats
    lines = [
        f"{spec.name} - {report.draws} sorteios ({report.period_label})",
        f"Período: {period}",
        "",
        "Frequência",
        f"  mais sorteados  {_format_counts(report.top, spec)}",
        f"  menos sorteados {_format_counts(report.bottom, spec)}",
        "",
        "Atraso (sorteios desde a última aparição)",
        f"  {_format_delays(report.gaps, spec)}",
        "",
        "Pares/ímpares",
        f"  {_format_parity(report.parity)}",
        "",
        "Faixas numéricas",
        f"  {_format_bands(report.bands)}",
        "",
        "Somas",
        f"  média {sums['mean']:.1f} | desvio {sums['std']:.1f} | mediana {sums['median']:.1f} "
        f"| faixa {sums['min']:.0f}-{sums['max']:.0f}",
        "",
        "Pares e trincas consecutivas",
        f"  {_format_sequences(report.sequences)}",
        "",
        "Repetição entre concursos",
        f"  média {repeats['mean']:.2f} | máximo {repeats['max']:.0f} | "
        f"nada repetiu em {repeats['zero_percentage']:.1f}% dos casos",
        "",
        "Observado × esperado",
        f"  {report.expected.summary}",
    ]
    return "\n".join(lines)


def _format_counts(frame: Any, spec: LotterySpec) -> str:
    records = frame.to_dict("records")
    return " | ".join(
        f"{spec.numbers.format(int(record['number']))} ({int(record['count'])})"
        for record in records
    )


def _format_delays(frame: Any, spec: LotterySpec) -> str:
    records = frame.to_dict("records")
    return " | ".join(
        f"{spec.numbers.format(int(record['number']))} ({int(record['draws_since_last'])})"
        for record in records[:8]
    )


def _format_parity(frame: Any) -> str:
    records = sorted(frame.to_dict("records"), key=lambda item: item["draws"], reverse=True)[:3]
    return " | ".join(
        f"{int(record['evens'])}/{int(record['odds'])} em {float(record['percentage']):.1f}%"
        for record in records
    )


def _format_bands(frame: Any) -> str:
    return " | ".join(
        f"{record['band']}: {float(record['observed_percentage']):.1f}% "
        f"(esp. {float(record['expected_percentage']):.1f}%)"
        for record in frame.to_dict("records")
    )


def _format_sequences(frame: Any) -> str:
    records = frame.to_dict("records")
    pairs = [record for record in records if record["kind"] == "consecutive_pairs"]
    triples = [record for record in records if record["kind"] == "consecutive_triples"]

    def top(rows: list[dict[str, Any]]) -> str:
        ordered = sorted(rows, key=lambda item: item["draws"], reverse=True)[:3]
        return ", ".join(
            f"{int(item['count'])} em {float(item['percentage']):.1f}%" for item in ordered
        )

    return f"pares: {top(pairs)} | trincas: {top(triples)}"


def _render_tickets(result: GenerationResult) -> str:
    spec = result.spec
    lines = [
        f"{spec.name} — {len(result.tickets)} jogo(s) | estratégia: {result.strategy} "
        f"| semente: {result.seed}",
        "",
    ]
    for index, ticket in enumerate(result.tickets, start=1):
        stats = ticket_stats(ticket.numbers, spec)
        lines.append(
            f"{index:>3}. {ticket.as_text(spec)}   "
            f"soma {stats.total:>4} | pares {stats.evens} | ímpares {stats.odds} "
            f"| faixas {stats.distinct_bands}"
        )
    lines.extend(["", DISCLAIMER])
    return "\n".join(lines)


def _render_comparison(table: Any) -> str:
    rows = [
        (
            str(record["strategy"]),
            str(int(record["games"])),
            f"{float(record['mean_sum']):.1f}",
            f"{float(record['std_sum']):.1f}",
            f"{float(record['mean_evens']):.2f}",
            f"{float(record['mean_pairs']):.2f}",
            f"{float(record['mean_bands']):.2f}",
            f"{float(record['mean_max_run']):.2f}",
        )
        for record in table.to_dict("records")
    ]
    widths = [max(len(row[index]) for row in rows) for index in range(len(rows[0]))]
    headers = ("STRATEGY", "GAMES", "SOMA", "DESVIO", "PARES", "CONSEC", "FAIXAS", "RUN")
    left = frozenset({0})
    header = _format_row(headers, widths, left)
    lines = [header, "-" * len(header), *(_format_row(row, widths, left) for row in rows)]
    lines.extend(
        [
            "",
            "SOMA/DESVIO: soma das dezenas. PARES: quantidade de pares. CONSEC: pares "
            "consecutivos. FAIXAS: faixas distintas usadas.",
            "Linhas idênticas à 'random' significam que a estratégia não impôs restrição "
            "efetiva nesta configuração.",
            "Todas as estratégias usam o mesmo espaço amostral: a diferença é de formato, "
            "não de probabilidade.",
            DISCLAIMER,
        ]
    )
    return "\n".join(lines)


def _comparison_records(table: Any) -> list[dict[str, Any]]:
    return [
        {
            "strategy": str(record["strategy"]),
            "games": int(record["games"]),
            "unique": int(record["unique"]),
            "mean_sum": float(record["mean_sum"]),
            "std_sum": float(record["std_sum"]),
            "mean_evens": float(record["mean_evens"]),
            "mean_pairs": float(record["mean_pairs"]),
            "mean_bands": float(record["mean_bands"]),
            "mean_max_run": float(record["mean_max_run"]),
            "note": str(record["note"]),
        }
        for record in table.to_dict("records")
    ]


def _render_backtest(table: Any) -> str:
    rows = [
        (
            str(record["model"]),
            str(int(record["test_draws"])),
            f"{float(record['mean_hits']):.2f}",
            f"{float(record['expected_hits']):.2f}",
            f"{float(record['z_score']):+.2f}",
            f"{float(record['p_value']):.3f}",
            str(int(record["prize_hits"])),
            str(record["verdict"]),
        )
        for record in table.to_dict("records")
    ]
    widths = [max(len(row[index]) for row in rows) for index in range(len(rows[0]))]
    headers = ("MODEL", "TESTES", "ACERTOS", "ESPERADO", "Z", "P", "PREMIADOS", "VEREDITO")
    left = frozenset({0, 7})
    header = _format_row(headers, widths, left)
    lines = [header, "-" * len(header), *(_format_row(row, widths, left) for row in rows)]
    expected_false = len(rows) * ALPHA
    lines.extend(
        [
            "",
            "ACERTOS = média de dezenas certas por jogo · ESPERADO = média de um jogo aleatório.",
            "Walk-forward: cada previsão usa só os sorteios anteriores (teste de vazamento no CI).",
            f"Com {len(rows)} modelos e alfa={ALPHA:g}, ~{expected_false:.2f} resultado(s) "
            "'acima do esperado' apareceriam por azar.",
            "Nada aqui prevê sorteios: 'acima do esperado' é hipótese a investigar, não vantagem.",
        ]
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. Returns a process exit code."""
    # Windows consoles default to a legacy code page; reports are UTF-8.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args: Any = parser.parse_args(argv)
    settings = get_settings()
    if args.config_dir is None:
        args.config_dir = settings.config_dir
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
