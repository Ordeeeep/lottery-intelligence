"""Load the bundled public results without replacing existing contests or tickets."""

import argparse
import csv
import gzip
from datetime import date
from pathlib import Path

from lottery_intelligence.database.engine import Database
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.registry import get_spec
from lottery_intelligence.settings import get_settings

HISTORY = Path(__file__).resolve().parents[1] / "config" / "history.csv.gz"
TOTALS = {"mega-sena": 3099, "lotofacil": 3856, "quina": 7188, "super-sete": 935}


def load_history() -> dict[str, list[Draw]]:
    groups: dict[str, list[Draw]] = {slug: [] for slug in TOTALS}
    specs = {slug: get_spec(slug) for slug in TOTALS}
    with gzip.open(HISTORY, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            slug = row["lottery"]
            draw = Draw(
                lottery=slug,
                contest=int(row["contest"]),
                draw_date=date.fromisoformat(row["date"]),
                numbers=tuple(map(int, row["numbers"].split())),
                source=row["source"],
            )
            draw.validate_against(specs[slug])
            group = groups[slug]
            if draw.contest != len(group) + 1 or (group and draw.draw_date < group[-1].draw_date):
                raise ValueError(f"Sequência inválida em {slug}, concurso {draw.contest}")
            group.append(draw)
    if {k: len(v) for k, v in groups.items()} != TOTALS:
        raise ValueError("Histórico incompleto")
    return groups


def seed(db: Database, lottery: str | None = None) -> None:
    repo = db.repository()
    missing = {
        k: set(range(1, n + 1)) - repo.known_contests(k)
        for k, n in TOTALS.items()
        if lottery is None or k == lottery
    }
    if not any(missing.values()):
        return
    print("Preparando o histórico local. Aguarde...", flush=True)
    for slug, draws in load_history().items():
        if slug not in missing:
            continue
        pending = [d for d in draws if d.contest in missing[slug]]
        if pending:
            print(f"{slug}: {len(pending)} concursos", flush=True)
            repo.upsert(pending)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lottery")
    args = parser.parse_args()
    database = Database.from_settings(get_settings())
    try:
        seed(database, args.lottery)
    finally:
        database.dispose()
