"""Export the draws stored in the database to NDJSON.

Used by the ``Update data`` workflow to publish a snapshot of each modality, and
useful locally to move data between SQLite and PostgreSQL.

    python scripts/export_draws.py --all
    python scripts/export_draws.py --lottery mega-sena
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from lottery_intelligence.collectors.sinks import JsonlDrawSink
from lottery_intelligence.database import Database
from lottery_intelligence.domain.registry import list_specs
from lottery_intelligence.settings import get_settings


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Export stored draws to data/processed/*.ndjson")
    parser.add_argument(
        "--lottery", action="append", dest="lotteries", metavar="SLUG", help="slug (repeatable)"
    )
    parser.add_argument("--all", action="store_true", help="every lottery in the catalog")
    args = parser.parse_args(argv)

    settings = get_settings()
    slugs = (
        [spec.slug for spec in list_specs()]
        if args.all or not args.lotteries
        else list(args.lotteries)
    )

    database = Database.from_settings(settings)
    sink = JsonlDrawSink(settings.processed_dir)
    try:
        repository = database.repository()
        for slug in slugs:
            draws = repository.list_draws(slug, newest_first=False)
            written = sink.write(draws)
            print(f"{slug}: {len(draws)} sorteios exportados ({written} novos no arquivo)")
    finally:
        database.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
