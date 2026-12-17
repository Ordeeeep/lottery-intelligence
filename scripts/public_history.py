"""Publish only validated, contiguous new results from the daily exports."""

import json
from pathlib import Path

from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.registry import get_spec
from scripts.seed import HISTORY, TOTALS, load_history

UPDATES = HISTORY.with_name("updates.json")


def public_history() -> dict[str, list[Draw]]:
    groups = load_history()
    for record in json.loads(UPDATES.read_text(encoding="utf8")):
        draw = Draw.model_validate(record)
        draw.validate_against(get_spec(draw.lottery))
        group = groups[draw.lottery]
        if draw.contest != len(group) + 1 or draw.draw_date < group[-1].draw_date:
            raise ValueError(f"Invalid update: {draw.key}")
        group.append(draw)
    return groups


def publish(folder: Path) -> None:
    groups = public_history()
    updates = []
    for slug, group in groups.items():
        path = folder / f"{slug}.ndjson"
        if path.exists():
            for line in path.read_text(encoding="utf8").splitlines():
                row = json.loads(line)
                if row["contest"] <= len(group):
                    continue
                if row["lottery"] != slug or row["contest"] != len(group) + 1:
                    break
                draw = Draw(
                    lottery=slug,
                    contest=row["contest"],
                    draw_date=row["draw_date"],
                    source=row["source"],
                    numbers=tuple(map(int, row["numbers"].split(","))),
                )
                draw.validate_against(get_spec(slug))
                if draw.draw_date < group[-1].draw_date:
                    raise ValueError(slug)
                group.append(draw)
        updates.extend(
            draw.model_dump(
                mode="json", include={"lottery", "contest", "draw_date", "numbers", "source"}
            )
            for draw in group[TOTALS[slug] :]
        )
    UPDATES.write_text(json.dumps(updates, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    publish(Path("snapshots"))
