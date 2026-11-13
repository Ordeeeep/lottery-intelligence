"""Persistence of draws: idempotent upserts and read queries.

The natural key ``(lottery, contest, draw_index)`` mirrors the unique constraint
in the schema, so re-collecting a contest never duplicates data. A source
republishing a result does not overwrite silently: the divergence is logged as a
warning and the stored numbers are replaced with the new publication.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from ..domain.draw import Draw
from ..exceptions import PersistenceError
from ..logging import get_logger
from .tables import (
    DrawExtraRow,
    DrawNumberRow,
    DrawRow,
    GeneratedTicketRow,
    IngestionRunRow,
    SourceRow,
)

_LOG = get_logger(__name__)

#: Classification of each known provider, used to fill ``sources.kind``.
SOURCE_KINDS: dict[str, str] = {
    "caixa": "official",
    "loteriascaixa-api": "mirror",
}


@dataclass(frozen=True)
class LotteryStats:
    """Aggregate view of one modality stored in the database."""

    lottery: str
    draws: int
    first_contest: int | None
    last_contest: int | None
    first_date: date | None
    last_date: date | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "lottery": self.lottery,
            "draws": self.draws,
            "first_contest": self.first_contest,
            "last_contest": self.last_contest,
            "first_date": self.first_date.isoformat() if self.first_date else None,
            "last_date": self.last_date.isoformat() if self.last_date else None,
        }


@dataclass(frozen=True)
class TicketRecord:
    """A generated ticket as stored in the database."""

    lottery: str
    strategy: str
    numbers: tuple[int, ...]
    seed: int | None = None
    id: int | None = None
    created_at: datetime | None = None


class DrawRepository:
    """Data access for draws, numbers, extras and ingestion runs."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    @contextmanager
    def _session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except SQLAlchemyError as error:
            session.rollback()
            raise PersistenceError(
                "database operation failed", context={"error": str(error)}
            ) from error
        finally:
            session.close()

    # ------------------------------------------------------------------ writes

    def upsert(self, draws: Sequence[Draw]) -> int:
        """Insert new draws and refresh existing ones.

        Returns:
            How many draws were newly inserted.

        Raises:
            PersistenceError: if the database rejects the operation.
        """
        inserted = 0
        with self._session() as session:
            for draw in draws:
                source_id = self._source_id(session, draw.source)
                row = self._find(session, draw)
                if row is None:
                    row = self._insert(session, draw, source_id)
                    if row is None:  # pragma: no cover - resolved by the savepoint retry
                        continue
                    inserted += 1
                else:
                    self._merge(session, row, draw, source_id)
        if inserted:
            _LOG.debug("draws inserted", extra={"context": {"count": inserted}})
        return inserted

    def _insert(self, session: Session, draw: Draw, source_id: int) -> DrawRow | None:
        row = DrawRow(
            lottery=draw.lottery,
            contest=draw.contest,
            draw_index=draw.draw_index,
            draw_date=draw.draw_date,
            source_id=source_id,
            source_url=draw.source_url,
            collected_at=draw.collected_at,
        )
        try:
            # A savepoint keeps the outer transaction alive if a concurrent
            # writer wins the race for the same natural key.
            with session.begin_nested():
                session.add(row)
                session.flush()
        except IntegrityError:
            _LOG.warning(
                "concurrent insert detected; falling back to update",
                extra={"context": {"lottery": draw.lottery, "contest": draw.contest}},
            )
            existing = self._find(session, draw)
            if existing is None:  # pragma: no cover - only if the row vanished
                return None
            self._merge(session, existing, draw, source_id)
            return None
        self._write_children(session, row, draw)
        return row

    def _merge(self, session: Session, row: DrawRow, draw: Draw, source_id: int) -> bool:
        """Refresh metadata and, if the source republished, the numbers."""
        changed = False
        row.source_id = source_id
        row.source_url = draw.source_url
        row.collected_at = draw.collected_at

        stored_numbers = tuple(number.value for number in row.numbers)
        if stored_numbers != tuple(draw.numbers):
            _LOG.warning(
                "source republished a draw; replacing stored numbers",
                extra={
                    "context": {
                        "lottery": draw.lottery,
                        "contest": draw.contest,
                        "draw_index": draw.draw_index,
                        "stored": stored_numbers,
                        "published": tuple(draw.numbers),
                    }
                },
            )
            row.numbers.clear()
            session.flush()
            for position, value in enumerate(draw.numbers):
                session.add(
                    DrawNumberRow(
                        draw_id=row.id, lottery=draw.lottery, position=position, value=value
                    )
                )
            changed = True

        stored_extras = {extra.key: extra.value for extra in row.extras}
        if stored_extras != dict(draw.extras):
            row.extras.clear()
            session.flush()
            for key, extra_value in draw.extras.items():
                session.add(DrawExtraRow(draw_id=row.id, key=key, value=extra_value))
            changed = True
        return changed

    def _write_children(self, session: Session, row: DrawRow, draw: Draw) -> None:
        for position, value in enumerate(draw.numbers):
            session.add(
                DrawNumberRow(draw_id=row.id, lottery=draw.lottery, position=position, value=value)
            )
        for key, extra_value in draw.extras.items():
            session.add(DrawExtraRow(draw_id=row.id, key=key, value=extra_value))

    def _find(self, session: Session, draw: Draw) -> DrawRow | None:
        return session.execute(
            select(DrawRow).where(
                DrawRow.lottery == draw.lottery,
                DrawRow.contest == draw.contest,
                DrawRow.draw_index == draw.draw_index,
            )
        ).scalar_one_or_none()

    def _source_id(self, session: Session, name: str) -> int:
        existing = session.execute(
            select(SourceRow).where(SourceRow.name == name)
        ).scalar_one_or_none()
        if existing is not None:
            return existing.id
        row = SourceRow(name=name, kind=SOURCE_KINDS.get(name, "other"))
        session.add(row)
        session.flush()
        return row.id

    def record_run(
        self,
        *,
        lottery: str,
        mode: str,
        status: str,
        started_at: datetime,
        finished_at: datetime | None,
        fetched: int,
        written: int,
        skipped: int,
        failed: int,
        error_summary: str | None = None,
        app_version: str | None = None,
    ) -> int:
        """Store the audit record of one collection execution."""
        with self._session() as session:
            row = IngestionRunRow(
                lottery=lottery,
                mode=mode,
                status=status,
                started_at=started_at,
                finished_at=finished_at,
                fetched=fetched,
                written=written,
                skipped=skipped,
                failed=failed,
                error_summary=error_summary,
                app_version=app_version,
            )
            session.add(row)
            session.flush()
            return row.id

    def save_tickets(self, tickets: Sequence[TicketRecord]) -> int:
        """Persist generated tickets; returns how many were stored."""
        if not tickets:
            return 0
        with self._session() as session:
            for ticket in tickets:
                session.add(
                    GeneratedTicketRow(
                        lottery=ticket.lottery,
                        strategy=ticket.strategy,
                        seed=ticket.seed,
                        numbers=json.dumps(list(ticket.numbers)),
                    )
                )
            session.flush()
            return len(tickets)

    def list_tickets(self, lottery: str, *, limit: int = 50) -> list[TicketRecord]:
        """Most recently generated tickets for a lottery."""
        with self._session() as session:
            rows = session.execute(
                select(GeneratedTicketRow)
                .where(GeneratedTicketRow.lottery == lottery)
                .order_by(GeneratedTicketRow.id.desc())
                .limit(limit)
            ).scalars()
            return [
                TicketRecord(
                    lottery=row.lottery,
                    strategy=row.strategy,
                    seed=row.seed,
                    numbers=tuple(int(value) for value in json.loads(row.numbers)),
                    id=row.id,
                    created_at=row.created_at,
                )
                for row in rows
            ]

    # ------------------------------------------------------------------- reads

    def known_contests(self, lottery: str) -> set[int]:
        """Contests already stored for a lottery."""
        with self._session() as session:
            rows = session.execute(
                select(DrawRow.contest).where(DrawRow.lottery == lottery).distinct()
            ).scalars()
            return set(rows)

    def latest_contest(self, lottery: str) -> int | None:
        """Highest contest stored for a lottery."""
        with self._session() as session:
            return session.execute(
                select(func.max(DrawRow.contest)).where(DrawRow.lottery == lottery)
            ).scalar_one()

    def count_draws(self, lottery: str | None = None) -> int:
        """Number of stored draws, globally or for one lottery."""
        with self._session() as session:
            statement = select(func.count(DrawRow.id))
            if lottery is not None:
                statement = statement.where(DrawRow.lottery == lottery)
            return int(session.execute(statement).scalar_one())

    def get(self, lottery: str, contest: int, draw_index: int = 0) -> Draw | None:
        """Fetch one draw by its natural key."""
        with self._session() as session:
            row = session.execute(
                select(DrawRow).where(
                    DrawRow.lottery == lottery,
                    DrawRow.contest == contest,
                    DrawRow.draw_index == draw_index,
                )
            ).scalar_one_or_none()
            return None if row is None else self.to_draw(row)

    def list_draws(
        self,
        lottery: str,
        *,
        limit: int | None = None,
        offset: int = 0,
        newest_first: bool = True,
    ) -> list[Draw]:
        """List draws of a lottery, ordered by contest."""
        order = DrawRow.contest.desc() if newest_first else DrawRow.contest.asc()
        statement = (
            select(DrawRow)
            .where(DrawRow.lottery == lottery)
            .order_by(order, DrawRow.draw_index.asc())
            .offset(offset)
        )
        if limit is not None:
            statement = statement.limit(limit)
        with self._session() as session:
            rows = session.execute(statement).unique().scalars().all()
            return [self.to_draw(row) for row in rows]

    def missing_contests(self, lottery: str, *, start: int = 1) -> list[int]:
        """Contests absent between ``start`` and the highest stored contest."""
        with self._session() as session:
            stored = set(
                session.execute(
                    select(DrawRow.contest).where(DrawRow.lottery == lottery).distinct()
                ).scalars()
            )
        if not stored:
            return []
        return [contest for contest in range(start, max(stored) + 1) if contest not in stored]

    def stats(self) -> list[LotteryStats]:
        """Aggregate per-lottery statistics."""
        with self._session() as session:
            rows = session.execute(
                select(
                    DrawRow.lottery,
                    func.count(DrawRow.id),
                    func.min(DrawRow.contest),
                    func.max(DrawRow.contest),
                    func.min(DrawRow.draw_date),
                    func.max(DrawRow.draw_date),
                )
                .group_by(DrawRow.lottery)
                .order_by(DrawRow.lottery)
            ).all()
        return [
            LotteryStats(
                lottery=row[0],
                draws=int(row[1]),
                first_contest=int(row[2]) if row[2] is not None else None,
                last_contest=int(row[3]) if row[3] is not None else None,
                first_date=row[4],
                last_date=row[5],
            )
            for row in rows
        ]

    # ---------------------------------------------------------------- mapping

    @staticmethod
    def to_draw(row: DrawRow) -> Draw:
        """Convert a persisted row back into the domain object."""
        return Draw(
            lottery=row.lottery,
            contest=row.contest,
            draw_index=row.draw_index,
            draw_date=row.draw_date,
            numbers=tuple(number.value for number in row.numbers),
            extras={extra.key: extra.value for extra in row.extras},
            source=row.source.name,
            source_url=row.source_url,
            collected_at=row.collected_at,
        )


__all__ = ["SOURCE_KINDS", "DrawRepository", "LotteryStats", "TicketRecord"]
