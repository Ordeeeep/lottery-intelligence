"""Destination for collected draws.

Etapa 3 ships a file-based sink so collection is useful before the database
exists. Etapa 4 adds a ``DrawRepository`` sink with the same tiny interface, and
nothing else has to change.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable

from ..domain.draw import Draw
from ..logging import get_logger

_LOG = get_logger(__name__)


@runtime_checkable
class DrawSink(Protocol):
    """Minimal contract the collection service needs from persistence."""

    def known_contests(self, lottery: str) -> set[int]:
        """Contests already stored for a lottery."""
        ...

    def write(self, draws: Sequence[Draw]) -> int:
        """Store draws idempotently; returns how many were new."""
        ...


class JsonlDrawSink:
    """Append-only NDJSON store, one line per draw.

    Deduplication is by ``(lottery, contest, draw_index)``, which is the same
    natural key the database will use. Rewriting a line is not supported on
    purpose: a draw is immutable once published by the source.
    """

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        self._keys: dict[str, set[tuple[int, int]]] = {}

    def path_for(self, lottery: str) -> Path:
        """File that holds the draws of a lottery."""
        return self.root / f"{lottery}.ndjson"

    def known_contests(self, lottery: str) -> set[int]:
        """Contests already present in the store."""
        return {contest for contest, _ in self._load(lottery)}

    def count(self, lottery: str) -> int:
        """Number of draws stored for a lottery."""
        return len(self._load(lottery))

    def write(self, draws: Sequence[Draw]) -> int:
        """Append new draws, skipping keys that already exist."""
        pending: dict[str, list[Draw]] = {}
        for draw in draws:
            keys = self._load(draw.lottery)
            key = (draw.contest, draw.draw_index)
            if key in keys:
                continue
            keys.add(key)
            pending.setdefault(draw.lottery, []).append(draw)

        written = 0
        for lottery, items in pending.items():
            path = self.path_for(lottery)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8", newline="\n") as handle:
                for draw in items:
                    handle.write(json.dumps(draw.to_record(), ensure_ascii=False) + "\n")
                    written += 1
        if written:
            _LOG.debug(
                "draws written",
                extra={"context": {"lotteries": sorted(pending), "written": written}},
            )
        return written

    # --------------------------------------------------------------- internals

    def _load(self, lottery: str) -> set[tuple[int, int]]:
        cached = self._keys.get(lottery)
        if cached is not None:
            return cached
        keys: set[tuple[int, int]] = set()
        path = self.path_for(lottery)
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                entry = line.strip()
                if not entry:
                    continue
                try:
                    record = json.loads(entry)
                    keys.add((int(record["contest"]), int(record.get("draw_index", 0))))
                except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                    # A truncated last line (interrupted run) must not block a retry.
                    _LOG.warning(
                        "ignoring malformed line in draw store",
                        extra={"context": {"lottery": lottery, "line": entry[:120]}},
                    )
        self._keys[lottery] = keys
        return keys


__all__ = ["DrawSink", "JsonlDrawSink"]
