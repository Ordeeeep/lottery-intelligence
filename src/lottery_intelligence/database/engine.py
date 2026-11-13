"""Engine and session management.

Production runs on PostgreSQL; SQLite is supported for local runs, tests and CI.
The differences that matter (foreign keys off by default, in-memory pooling) are
handled here, so the rest of the codebase does not care which one is in use.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from ..logging import get_logger
from ..settings import Settings
from .tables import Base

if TYPE_CHECKING:
    from .repositories import DrawRepository

_LOG = get_logger(__name__)


def _sqlite_enable_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """SQLite ignores foreign keys unless asked nicely."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def create_engine_for_url(url: str, *, echo: bool = False, pool_size: int = 5) -> Engine:
    """Build an :class:`~sqlalchemy.Engine` with the right dialect settings."""
    kwargs: dict[str, Any] = {"echo": echo, "pool_pre_ping": True, "future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            # Every connection to ":memory:" is a different database; one shared
            # connection is what makes tests see their own schema.
            kwargs["poolclass"] = StaticPool
    else:
        kwargs["pool_size"] = pool_size
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        event.listen(engine, "connect", _sqlite_enable_foreign_keys)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Session factory that keeps objects usable after commit."""
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


def create_schema(engine: Engine) -> None:
    """Create every table that does not exist yet (idempotent)."""
    Base.metadata.create_all(engine)
    _LOG.info(
        "database schema ready",
        extra={"context": {"tables": sorted(Base.metadata.tables), "dialect": engine.dialect.name}},
    )


@dataclass
class Database:
    """Small facade bundling engine, session factory and repository."""

    engine: Engine
    session_factory: sessionmaker[Session]

    @classmethod
    def from_settings(cls, settings: Settings) -> Database:
        """Connect using the application settings."""
        engine = create_engine_for_url(
            settings.database_url,
            echo=settings.database_echo,
            pool_size=settings.database_pool_size,
        )
        return cls(engine=engine, session_factory=create_session_factory(engine))

    @classmethod
    def from_url(cls, url: str, *, echo: bool = False) -> Database:
        """Connect to an explicit URL (tests, scripts, notebooks)."""
        engine = create_engine_for_url(url, echo=echo)
        return cls(engine=engine, session_factory=create_session_factory(engine))

    def create_schema(self) -> None:
        """Create the schema if it is missing."""
        create_schema(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a session and always close it."""
        session = self.session_factory()
        try:
            yield session
        finally:
            session.close()

    def repository(self) -> DrawRepository:
        """Build a :class:`~lottery_intelligence.database.repositories.DrawRepository`."""
        from .repositories import DrawRepository

        return DrawRepository(self.session_factory)

    def dispose(self) -> None:
        """Release pooled connections."""
        self.engine.dispose()


__all__ = [
    "Database",
    "create_engine_for_url",
    "create_schema",
    "create_session_factory",
]
