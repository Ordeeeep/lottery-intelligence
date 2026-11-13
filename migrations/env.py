"""Alembic environment.

The database URL is taken from ``LI_DATABASE_URL`` (same variable the application
uses), falling back to ``alembic.ini``. The engine comes from the project's own
factory so SQLite gets foreign keys enabled and in-memory databases work.
"""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context

from lottery_intelligence.database.engine import create_engine_for_url
from lottery_intelligence.database.tables import Base

config = context.config

if config.config_file_name is not None:
    # ``disable_existing_loggers=False`` keeps the application's loggers alive:
    # migrations are often run in-process (CLI, tests), and the default would
    # silently disable loggers that were already created.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def database_url() -> str:
    """URL for migrations: explicit override, then environment, then ini file."""
    explicit = config.attributes.get("database_url")
    if explicit:
        return str(explicit)
    return os.environ.get("LI_DATABASE_URL") or config.get_main_option("sqlalchemy.url") or ""


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of executing it."""
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply migrations against a live database."""
    engine = create_engine_for_url(database_url(), pool_size=1)
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
