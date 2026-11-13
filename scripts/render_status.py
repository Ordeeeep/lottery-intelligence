"""Render ``docs/data-status.md`` from the snapshots produced by the workflow.

Each ``snapshot-<slug>.json`` holds the output of ``lottery-intel db stats --json``
for one database, so the file is a list with one entry per stored modality.

    python scripts/render_status.py --input snapshots --output docs/data-status.md
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

TABLE_HEADER: tuple[str, ...] = (
    "| Modalidade | Sorteios | Primeiro concurso | Último concurso | Primeira data | Última data |",
    "| --- | ---: | ---: | ---: | --- | --- |",
)

CLOSING = (
    "Os números descrevem o passado: nenhuma modalidade acima tem poder de prever o próximo "
    "sorteio. Ver [DATA_SOURCES.md](DATA_SOURCES.md) para origem e limitações."
)


def load_snapshots(directory: Path) -> dict[str, dict[str, Any]]:
    """Read every snapshot file, keyed by lottery slug."""
    entries: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("snapshot-*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"ignorando arquivo invalido: {path}")
            continue
        if isinstance(payload, dict):
            payload = [payload]
        for item in payload:
            slug = item.get("lottery")
            if isinstance(slug, str):
                entries[slug] = item
    return entries


def render(entries: dict[str, dict[str, Any]], *, generated_at: datetime | None = None) -> str:
    """Markdown for the current data status, one line per table row."""
    stamp = (generated_at or datetime.now(tz=UTC)).strftime("%d/%m/%Y %H:%M UTC")
    lines: list[str] = [
        "# Status dos dados",
        "",
        "> Arquivo gerado automaticamente pelo workflow `Update data`. Não edite à mão.",
        "",
        f"Última execução: **{stamp}**",
        "",
    ]
    if not entries:
        lines.extend(["Nenhuma modalidade coletada nesta execução.", ""])
        return "\n".join(lines)

    lines.extend(TABLE_HEADER)
    for slug in sorted(entries):
        item = entries[slug]
        lines.append(
            f"| {slug} | {item.get('draws', 0)} | {item.get('first_contest') or '-'} "
            f"| {item.get('last_contest') or '-'} | {item.get('first_date') or '-'} "
            f"| {item.get('last_date') or '-'} |"
        )
    lines.extend(["", CLOSING, ""])
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Render docs/data-status.md from snapshots")
    parser.add_argument("--input", type=Path, default=Path("snapshots"))
    parser.add_argument("--output", type=Path, default=Path("docs/data-status.md"))
    args = parser.parse_args(argv)

    entries = load_snapshots(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(entries), encoding="utf-8")
    print(f"{len(entries)} modalidade(s) escritas em {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
