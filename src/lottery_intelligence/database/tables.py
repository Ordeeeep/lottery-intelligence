"""Declarative schema for the analytical database.

Layout and rationale:

* ``draws`` -- one row per contest (or per draw, for Dupla Sena), with the
  natural key ``(lottery, contest, draw_index)`` enforced by a unique constraint.
  That constraint is what makes ingestion idempotent even under concurrency.
* ``draw_numbers`` -- one row per drawn number, with ``position`` (0-based).
  A child table instead of a delimited column keeps frequencies, gaps and
  per-column analyses as plain SQL. ``lottery`` is denormalized on purpose:
  every analytical query filters by modality, and this avoids a join on the hot
  path.
* ``draw_extras`` -- Time do Coração, Mês da Sorte, and any future extra field.
* ``sources`` -- provenance registry (official vs mirror), per ADR 0003.
* ``ingestion_runs`` -- audit trail of every collection execution.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

#: Deterministic constraint names, so migrations and tests can refer to them.
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class for every table in the analytical database."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    def as_dict(self) -> dict[str, Any]:
        """Column values as a plain dict (handy for tests and debugging)."""
        return {column.name: getattr(self, column.name) for column in self.__table__.columns}


class SourceRow(Base):
    """Where the data came from."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="official")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    draws: Mapped[list[DrawRow]] = relationship(back_populates="source")

    def __repr__(self) -> str:
        return f"SourceRow(id={self.id!r}, name={self.name!r}, kind={self.kind!r})"


class DrawRow(Base):
    """One contest result."""

    __tablename__ = "draws"
    __table_args__ = (
        UniqueConstraint("lottery", "contest", "draw_index", name="uq_draws_identity"),
        Index("ix_draws_lottery_draw_date", "lottery", "draw_date"),
        Index("ix_draws_lottery_contest", "lottery", "contest"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lottery: Mapped[str] = mapped_column(String(32), nullable=False)
    contest: Mapped[int] = mapped_column(Integer, nullable=False)
    draw_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    draw_date: Mapped[date] = mapped_column(Date, nullable=False)
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    source_url: Mapped[str | None] = mapped_column(Text)
    payload_hash: Mapped[str | None] = mapped_column(String(64))
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    source: Mapped[SourceRow] = relationship(back_populates="draws")
    numbers: Mapped[list[DrawNumberRow]] = relationship(
        back_populates="draw",
        cascade="all, delete-orphan",
        order_by="DrawNumberRow.position",
        lazy="selectin",
    )
    extras: Mapped[list[DrawExtraRow]] = relationship(
        back_populates="draw",
        cascade="all, delete-orphan",
        order_by="DrawExtraRow.key",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return (
            f"DrawRow(lottery={self.lottery!r}, contest={self.contest!r}, "
            f"draw_index={self.draw_index!r})"
        )


class DrawNumberRow(Base):
    """One drawn number, in its position within the draw."""

    __tablename__ = "draw_numbers"
    __table_args__ = (
        UniqueConstraint("draw_id", "position", name="uq_draw_numbers_position"),
        Index("ix_draw_numbers_lottery_value", "lottery", "value"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    draw_id: Mapped[int] = mapped_column(
        ForeignKey("draws.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: Denormalized from ``draws`` to keep frequency queries join-free.
    lottery: Mapped[str] = mapped_column(String(32), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    value: Mapped[int] = mapped_column(Integer, nullable=False)

    draw: Mapped[DrawRow] = relationship(back_populates="numbers")

    def __repr__(self) -> str:
        return f"DrawNumberRow(position={self.position!r}, value={self.value!r})"


class DrawExtraRow(Base):
    """A secondary field drawn alongside the numbers (team, month, ...)."""

    __tablename__ = "draw_extras"
    __table_args__ = (UniqueConstraint("draw_id", "key", name="uq_draw_extras_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    draw_id: Mapped[int] = mapped_column(
        ForeignKey("draws.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key: Mapped[str] = mapped_column(String(32), nullable=False)
    value: Mapped[str] = mapped_column(String(128), nullable=False)

    draw: Mapped[DrawRow] = relationship(back_populates="extras")

    def __repr__(self) -> str:
        return f"DrawExtraRow(key={self.key!r}, value={self.value!r})"


class GeneratedTicketRow(Base):
    """A ticket produced by the generator, kept for later comparison.

    ``numbers`` is a JSON array instead of a child table on purpose: tickets are
    always read as a whole and never aggregated by number in SQL.
    """

    __tablename__ = "generated_tickets"
    __table_args__ = (Index("ix_generated_tickets_lottery_created_at", "lottery", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lottery: Mapped[str] = mapped_column(String(32), nullable=False)
    strategy: Mapped[str] = mapped_column(String(32), nullable=False)
    seed: Mapped[int | None] = mapped_column(Integer)
    numbers: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"GeneratedTicketRow(lottery={self.lottery!r}, strategy={self.strategy!r})"


class IngestionRunRow(Base):
    """Audit record of one collection execution."""

    __tablename__ = "ingestion_runs"
    __table_args__ = (Index("ix_ingestion_runs_lottery_started_at", "lottery", "started_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lottery: Mapped[str] = mapped_column(String(32), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    written: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_summary: Mapped[str | None] = mapped_column(Text)
    app_version: Mapped[str | None] = mapped_column(String(16))

    def __repr__(self) -> str:
        return f"IngestionRunRow(lottery={self.lottery!r}, status={self.status!r})"


__all__ = [
    "NAMING_CONVENTION",
    "Base",
    "DrawExtraRow",
    "DrawNumberRow",
    "DrawRow",
    "GeneratedTicketRow",
    "IngestionRunRow",
    "SourceRow",
]
