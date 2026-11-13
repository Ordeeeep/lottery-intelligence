"""Adapter between the collection service and the database repository.

The collection service only knows the ``DrawSink`` protocol; this class is the
bridge that makes ``DatabaseSink`` and ``JsonlDrawSink`` interchangeable. That
is why switching the storage backend never touches the collection logic.
"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.draw import Draw
from .repositories import DrawRepository


class DatabaseSink:
    """``DrawSink`` implementation backed by :class:`DrawRepository`."""

    def __init__(self, repository: DrawRepository) -> None:
        self._repository = repository

    @property
    def repository(self) -> DrawRepository:
        """The underlying repository, for run bookkeeping."""
        return self._repository

    def known_contests(self, lottery: str) -> set[int]:
        """Contests already stored for a lottery."""
        return self._repository.known_contests(lottery)

    def write(self, draws: Sequence[Draw]) -> int:
        """Persist draws idempotently; returns how many were new."""
        return self._repository.upsert(draws)


__all__ = ["DatabaseSink"]
