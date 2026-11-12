"""Command line interface: ``lottery-intel`` (or ``python -m lottery_intelligence``)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import __version__
from .domain.registry import load_catalog
from .domain.spec import LotterySpec
from .exceptions import LotteryIntelligenceError
from .logging import configure_logging, get_logger
from .settings import get_settings

_LOG = get_logger(__name__)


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

    lotteries = subparsers.add_parser("lotteries", help="list the modalities in the catalog")
    lotteries.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    lotteries.set_defaults(handler=_handle_lotteries)
    return parser


def _handle_lotteries(args: argparse.Namespace) -> int:
    catalog = load_catalog(args.config_dir)
    specs = [catalog[slug] for slug in sorted(catalog)]
    if args.json:
        serialized = [spec.model_dump(mode="json") for spec in specs]
        print(json.dumps(serialized, ensure_ascii=False, indent=2))
        return 0
    print(_render_table(specs))
    return 0


_LEFT_ALIGNED_COLUMNS = frozenset({0, 1, 6})


def _format_row(cells: Sequence[str], widths: Sequence[int]) -> str:
    """Join cells with per-column alignment."""
    return "  ".join(
        f"{cell:<{width}}" if index in _LEFT_ALIGNED_COLUMNS else f"{cell:>{width}}"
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
